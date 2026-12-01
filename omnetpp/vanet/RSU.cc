//
// RSU module: Algorithm 3 - aggregation at the RSU.
//
// Collects signed messages from all OBUs inside the aggregation window
// and forwards a single compact aggregate signature |S_agg> to the CSP
// and the TA (Algorithm 4 verification).  The aggregate carries the
// per-signer IDs and the messages, as in the paper's tuple
// {m_1..m_k}, |S_agg>, {ID_1..ID_k}.
//

#include <omnetpp.h>
#include <vector>
#include <fstream>
#include <sstream>
#include <string>
#include <cmath>
#include <algorithm>
#include <utility>

using namespace omnetpp;

class RSU : public cSimpleModule
{
  protected:
    virtual void initialize() override;
    virtual void handleMessage(cMessage *msg) override;
    virtual void finish() override;

    double aggWindow = 0.1;
    long sigBytes = 778;
    double verifyTimePerSigner = 0.026e-3;   // 2tq + 2tq + tcmp = 0.026 ms
    bool hardened = false;                   // forward auth registers too
    long authBitsPerSigner = 16;             // 8-qubit register: 2 bits/qubit

    std::vector<cMessage *> queue;           // arrivals in current window
    cMessage *aggTimer = nullptr;
    long receivedCount = 0;
    long aggregateCount = 0;
};

Define_Module(RSU);

void RSU::initialize()
{
    aggWindow = par("aggWindow");
    sigBytes = par("sigBytes");
    verifyTimePerSigner = par("verifyTimePerSigner");
    hardened = par("hardened");
    authBitsPerSigner = par("authBitsPerSigner");
    aggTimer = new cMessage("aggregate");

    // --- visualization only: city street grid (canvas figures) ---
    // Negative zIndex draws the figures *below* the module layer, so the
    // moving cars and the links always stay on top.
    //
    // Two modes (display only - neither creates a single simulation event,
    // so every benchmark number stays bit-for-bit identical):
    //   Sumo  : the real SUMO city - 6x6 junction grid with junction
    //           patches and lane dividers, buildings moved onto the block
    //           centres, thin colour-coded links (Algo 1 / 2 / 3).
    //   other : the original synthetic 4-street grid (paper-parity look).
    cCanvas *canvas = getParentModule()->getCanvas();
    const char *streetsFile = par("sumoStreetsFile");
    bool sumoMode = streetsFile && streetsFile[0] != '\0';

    // TA position, used to centre the plaza; default = NED position (450,60)
    double taX = 450, taY = 60;

    auto addStreet = [canvas](const char *name, double pos, bool horizontal) {
        auto *road = new cRectangleFigure(name);
        road->setBounds(horizontal ? cFigure::Rectangle(0, pos, 900, 14)
                                   : cFigure::Rectangle(pos, 0, 14, 700));
        road->setFillColor(cFigure::Color("#3a3a3a"));
        road->setFilled(true);
        road->setOutlined(false);
        road->setFillOpacity(0.35);
        road->setZIndex(-100);
        canvas->addFigure(road);
        auto *dashes = new cRectangleFigure(name);
        dashes->setBounds(horizontal ? cFigure::Rectangle(0, pos + 6.5, 900, 1)
                                     : cFigure::Rectangle(pos + 6.5, 0, 1, 700));
        dashes->setFillColor(cFigure::Color("white"));
        dashes->setFilled(true);
        dashes->setOutlined(false);
        dashes->setFillOpacity(0.6);
        dashes->setZIndex(-99);
        canvas->addFigure(dashes);
    };

    if (!sumoMode) {
        // paper-parity synthetic grid: two east-west streets (y = 250, 450)
        // and two north-south streets (x = 250, 650); the RSU tower sits on
        // the central block at (450, 350), off-road.
        addStreet("roadH", 243, true);    // centre y = 250 (eastbound)
        addStreet("roadH", 443, true);    // centre y = 450 (westbound)
        addStreet("roadV", 243, false);   // centre x = 250 (southbound)
        addStreet("roadV", 643, false);   // centre x = 650 (northbound)
    }
    else {
        // ---- Level-1 SUMO city: the real street map from the trace ----
        struct Seg { double x1, y1, x2, y2; };
        std::vector<Seg> segs;
        std::ifstream in(streetsFile);
        if (in.is_open()) {
            std::string line;
            while (std::getline(in, line)) {
                if (line.empty() || line[0] == '#')
                    continue;
                if (line.rfind("x1,", 0) == 0)
                    continue;                       // CSV header
                std::stringstream ss(line);
                std::string cell;
                double x1, y1, x2, y2;
                if (!std::getline(ss, cell, ',')) continue; x1 = std::stod(cell);
                if (!std::getline(ss, cell, ',')) continue; y1 = std::stod(cell);
                if (!std::getline(ss, cell, ',')) continue; x2 = std::stod(cell);
                if (!std::getline(ss, cell, ',')) continue; y2 = std::stod(cell);
                segs.push_back({x1, y1, x2, y2});
            }
        }

        // 1) road segments (asphalt)
        for (const Seg &s : segs) {
            double len = std::sqrt((s.x2 - s.x1) * (s.x2 - s.x1) + (s.y2 - s.y1) * (s.y2 - s.y1));
            if (len < 1)
                continue;
            double cx = (s.x1 + s.x2) / 2.0, cy = (s.y1 + s.y2) / 2.0;
            bool horiz = std::fabs(s.x2 - s.x1) > std::fabs(s.y2 - s.y1);
            auto *road = new cRectangleFigure("sumoRoad");
            road->setBounds(horiz ? cRectangleFigure::Rectangle(cx - len / 2, cy - 7, len, 14)
                                  : cRectangleFigure::Rectangle(cx - 7, cy - len / 2, 14, len));
            road->setFillColor(cFigure::Color("#3a3a3a"));
            road->setFilled(true);
            road->setOutlined(false);
            road->setFillOpacity(0.35);
            road->setZIndex(-100);
            canvas->addFigure(road);
        }

        // 2) junction patch at every crossing: darker square + kerb line,
        //    so the 36 intersections of the city grid are clearly visible
        auto addPoint = [](std::vector<std::pair<double, double>> &v, double x, double y) {
            for (const auto &p : v)
                if (std::fabs(p.first - x) < 0.5 && std::fabs(p.second - y) < 0.5)
                    return;
            v.push_back(std::make_pair(x, y));
        };
        std::vector<std::pair<double, double>> junc;
        for (const Seg &s : segs) {
            addPoint(junc, s.x1, s.y1);
            addPoint(junc, s.x2, s.y2);
        }
        for (const auto &j : junc) {
            auto *jt = new cRectangleFigure("sumoJunction");
            jt->setBounds(cRectangleFigure::Rectangle(j.first - 8, j.second - 8, 16, 16));
            jt->setFillColor(cFigure::Color("#2f2f2f"));
            jt->setFilled(true);
            jt->setOutlined(true);
            jt->setLineColor(cFigure::Color("#8a8a8a"));
            jt->setLineWidth(1);
            jt->setFillOpacity(0.45);
            jt->setZIndex(-98);
            canvas->addFigure(jt);
        }

        // 3) dashed white lane divider along every street
        for (const Seg &s : segs) {
            bool horiz = std::fabs(s.x2 - s.x1) > std::fabs(s.y2 - s.y1);
            double len = std::sqrt((s.x2 - s.x1) * (s.x2 - s.x1) + (s.y2 - s.y1) * (s.y2 - s.y1));
            if (len < 30)
                continue;
            double sx = std::min(s.x1, s.x2), sy = std::min(s.y1, s.y2);
            for (double t = 10; t + 6 <= len - 10; t += 12) {
                auto *d = new cRectangleFigure("sumoLane");
                if (horiz)
                    d->setBounds(cRectangleFigure::Rectangle(sx + t, s.y1 - 1, 6, 2));
                else
                    d->setBounds(cRectangleFigure::Rectangle(s.x1 - 1, sy + t, 2, 6));
                d->setFillColor(cFigure::Color("white"));
                d->setFilled(true);
                d->setOutlined(false);
                d->setFillOpacity(0.55);
                d->setZIndex(-99);
                canvas->addFigure(d);
            }
        }

        // 4) block grid: move TA, CSP and the decorative buildings onto the
        //    block centres so that nothing sits on a road.  (Display strings
        //    only - module positions never take part in any measurement.)
        std::vector<double> xs, ys;
        for (const auto &j : junc) {
            bool fx = false, fy = false;
            for (double x : xs) if (std::fabs(x - j.first) < 0.5) { fx = true; break; }
            for (double y : ys) if (std::fabs(y - j.second) < 0.5) { fy = true; break; }
            if (!fx) xs.push_back(j.first);
            if (!fy) ys.push_back(j.second);
        }
        std::sort(xs.begin(), xs.end());
        std::sort(ys.begin(), ys.end());

        if (xs.size() >= 2 && ys.size() >= 2) {
            int Lx = (int)xs.size() - 2;              // last block index
            int Ly = (int)ys.size() - 2;
            int Mx = Lx / 2, My = Ly / 2;             // centre block column/row
            auto bx = [&](int i) { return (xs[i] + xs[i + 1]) / 2; };
            auto by = [&](int j) { return (ys[j] + ys[j + 1]) / 2; };
            auto moveMod = [this](const char *name, double x, double y) {
                if (cModule *m = getParentModule()->getSubmodule(name)) {
                    m->getDisplayString().setTagArg("p", 0, std::to_string(x).c_str());
                    m->getDisplayString().setTagArg("p", 1, std::to_string(y).c_str());
                }
            };

            taX = bx(Mx);
            taY = by(0);
            moveMod("ta", taX, taY);                   // TA  - top centre block
            moveMod("csp", bx(Mx), by(Ly));            // CSP - bottom centre block
            moveMod("b1", bx(0),  by(0));              // buildings on the
            moveMod("b2", bx(Lx), by(0));              // outer blocks and the
            moveMod("b3", bx(0),  by(My));             // free centre-column
            moveMod("b4", bx(Lx), by(My));             // blocks (RSU keeps its
            moveMod("b5", bx(0),  by(Ly));             // NED spot: it is the
            moveMod("b6", bx(Lx), by(Ly));             // exact centre block)
            moveMod("b7", bx(Mx), by(std::min(1, Ly)));
            moveMod("b8", bx(Mx), by(std::max(0, Ly - 1)));
        }

        // 5) thin, colour-coded links (runtime `ls` display tag only):
        //      Algo 1 keys/acks  light grey, dashed
        //      Algo 2 data       blue, solid
        //      Algo 3 aggregate  orange, solid, slightly thicker
        cModule *net = getParentModule();
        for (cModule::SubmoduleIterator nit(net); !nit.end(); ++nit) {
            cModule *m = *nit;
            for (cModule::GateIterator git(m); !git.end(); ++git) {
                cGate *g = *git;
                if (g->getType() != cGate::OUTPUT || !g->getChannel())
                    continue;
                const char *owner = m->getName();
                const char *gn = g->getName();
                const char *color = nullptr;
                const char *width = "1";
                const char *style = "s";               // solid
                if (!strcmp(owner, "obu") && !strcmp(gn, "signOut"))
                    color = "#3d7ab5";                 // Algo 2: signed msgs
                else if (!strcmp(owner, "rsu") &&
                         (!strcmp(gn, "cspOut") || !strcmp(gn, "taAggOut"))) {
                    color = "#c2661f";                 // Algo 3: aggregate
                    width = "1.5";
                }
                else if ((!strcmp(owner, "ta") &&
                          (!strcmp(gn, "keyOut") || !strcmp(gn, "rsuKeyOut"))) ||
                         (!strcmp(owner, "obu") && !strcmp(gn, "ackOut"))) {
                    color = "#a9bccd";                 // Algo 1: keys / acks
                    width = "0.8";
                    style = "da";                      // dashed
                }
                if (!color)
                    continue;
                cDisplayString &ds = g->getChannel()->getDisplayString();
                ds.setTagArg("ls", 0, color);
                ds.setTagArg("ls", 1, width);
                ds.setTagArg("ls", 2, style);
            }
        }

        EV << "RSU drew " << segs.size() << " SUMO street segments, "
           << junc.size() << " junctions\n";
    }

    // plaza under the TA so the trusted authority stands out among the
    // decorative buildings (submodule labels are hidden for a clean view)
    auto *plaza = new cRectangleFigure("taPlaza");
    plaza->setBounds(cFigure::Rectangle(taX - 45, taY - 35, 90, 70));
    plaza->setFillColor(cFigure::Color("#cfe8ff"));
    plaza->setFilled(true);
    plaza->setOutlined(true);
    plaza->setLineColor(cFigure::Color("#7fb3e0"));
    plaza->setFillOpacity(0.6);
    plaza->setZIndex(-98);
    canvas->addFigure(plaza);
}

void RSU::handleMessage(cMessage *msg)
{
    if (msg == aggTimer) {
        // --- Algorithm 3: build |S_agg> = tensor_i |S_i> ---
        int k = (int)queue.size();
        if (k > 0) {
            // compact aggregate: single signature + k IDs + k messages;
            // hardened also carries the k auth registers (2 bits/qubit)
            long aggBytes = sigBytes + 20 * k + 32 * k;
            long authBitsTotal = hardened ? authBitsPerSigner * k : 0;
            long aggBytesOut = (aggBytes * 8 + authBitsTotal + 7) / 8;
            cPacket *agg = new cPacket("aggregate");
            agg->setBitLength(aggBytes * 8 + authBitsTotal);
            agg->setKind(k);                      // number of signers
            agg->setTimestamp(simTime());
            send(agg->dup(), "cspOut");           // -> CSP (logging + verify)
            send(agg, "taAggOut");                // -> TA  (Algorithm 4)

            recordScalar("aggregateSize_bytes", aggBytesOut);
            recordScalar("signersPerAggregate", k);
            if (hardened)
                recordScalar("aggregateAuthBits", authBitsTotal);
            EV << "RSU aggregated " << k << " signatures into "
               << aggBytesOut << " bytes"
               << (hardened ? " (incl. auth registers)" : "") << "\n";
            aggregateCount++;
            for (cMessage *m : queue)
                delete m;
            queue.clear();
        }
        if (!aggTimer->isScheduled())
            scheduleAt(simTime() + aggWindow, aggTimer);
    }
    else if (strcmp(msg->getName(), "signedMsg") == 0) {
        // signed message from an OBU (Algorithm 2)
        queue.push_back(msg->dup());
        receivedCount++;
        delete msg;
        if (!aggTimer->isScheduled())
            scheduleAt(simTime() + aggWindow, aggTimer);
    }
    else {
        delete msg;   // TA key distribution, acks, ...
    }
}

void RSU::finish()
{
    recordScalar("hardened", hardened ? 1 : 0);
    recordScalar("messagesReceived", receivedCount);
    recordScalar("aggregatesCreated", aggregateCount);
    if (aggTimer && aggTimer->isScheduled())
        cancelEvent(aggTimer);
    delete aggTimer;
    for (cMessage *m : queue)
        delete m;
    queue.clear();
}
