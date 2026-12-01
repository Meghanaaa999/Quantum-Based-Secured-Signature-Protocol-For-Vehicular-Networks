//
// VanetNode (OBU) module: Algorithm 2 - message signing by OBUs.
//
// On receiving the TA's key material (Algorithm 1) the OBU starts
// emitting signed vehicular beacons (speed/location) every msgInterval.
// The signing cost follows the paper's model: 5*tu + 2*tq + tqh = 0.027 ms.
// Hardened mode additionally attaches the 8-qubit auth register (16
// teleported bits, 2 per qubit); its sign cost is set in omnetpp.ini to
// our formula 41*tu + 16*tq + tqh = 0.088 ms.
//

#include <omnetpp.h>
#include <algorithm>
#include <random>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <map>
#include <cmath>

using namespace omnetpp;

class VanetNode : public cSimpleModule
{
  protected:
    virtual void initialize() override;
    virtual void handleMessage(cMessage *msg) override;
    virtual void finish() override;

    bool hasKeys = false;
    double msgInterval = 0.1;
    double signTime = 0.027e-3;   // seconds (0.027 ms)
    long payloadBytes = 128;
    long signatureBytes = 778;    // communication cost, Table 3
    bool hardened = false;        // hardened: attach the 8-qubit auth register
    long authBits = 16;           // teleported register: 2 classical bits/qubit
    long sentCount = 0;
    std::mt19937 rng;

    // visual mobility (display only - does not affect measurements):
    // city grid of 4 one-way streets: 0 east, 1 west, 2 south, 3 north;
    // 0.1 s tick at 40 px/s -> cars visibly drive in the Qtenv GUI
    double mobSpeed = 40;         // px/s (1 px = 1 m at this canvas scale)
    double posX = 0, posY = 0;
    double dirX = 1, dirY = 0;
    cMessage *moveTimer = nullptr;

    // --- Level-1 SUMO mobility (pre-fed trace; display/data only) ---
    struct SumoRow { double x, y, speed, angle; };
    std::vector<SumoRow> trace;   // this OBU's vehicle, indexed by step
    bool useSumo = false;         // true when a trace row was found
    double curSpeed = 0;          // real SUMO speed (m/s) at the current step
    long speedSamples = 0;        // how many SUMO speed samples we recorded
    double speedSum = 0;          // running sum -> average speed scalar

    void updatePosition()
    {
        char buf[32];
        snprintf(buf, sizeof(buf), "%.1f", posX);
        getDisplayString().setTagArg("p", 0, buf);
        snprintf(buf, sizeof(buf), "%.1f", posY);
        getDisplayString().setTagArg("p", 1, buf);
    }

    // --- Level-1 SUMO: load this OBU's own vehicle rows from the trace ---
    // Trace columns: obu,step,x,y,speed,angle  (x/y in canvas px, speed m/s).
    // Returns true when at least one row was found for this OBU.
    bool loadSumoTrace(const std::string &file, int myObu)
    {
        std::ifstream in(file);
        if (!in.is_open())
            return false;
        std::string line;
        int maxStep = -1;
        while (std::getline(in, line)) {
            if (line.empty() || line[0] == '#')
                continue;                       // comment / header
            if (line.rfind("obu,", 0) == 0)
                continue;                       // CSV header
            std::stringstream ss(line);
            std::string cell;
            int obu, step;
            double x, y, speed, angle;
            if (!std::getline(ss, cell, ',')) continue; obu = std::stoi(cell);
            if (!std::getline(ss, cell, ',')) continue; step = std::stoi(cell);
            if (!std::getline(ss, cell, ',')) continue; x = std::stod(cell);
            if (!std::getline(ss, cell, ',')) continue; y = std::stod(cell);
            if (!std::getline(ss, cell, ',')) continue; speed = std::stod(cell);
            if (!std::getline(ss, cell, ',')) continue; angle = std::stod(cell);
            if (obu != myObu)
                continue;                       // only this vehicle
            if (step < 0)
                continue;
            if (step > maxStep) {
                trace.resize(step + 1);
                maxStep = step;
            }
            trace[step] = {x, y, speed, angle};
        }
        return !trace.empty();
    }
};

Define_Module(VanetNode);

void VanetNode::initialize()
{
    msgInterval = par("msgInterval");
    signTime = par("signTime");
    payloadBytes = par("payloadBytes");
    signatureBytes = par("signatureBytes");
    hardened = par("hardened");
    authBits = par("authBits");
    hasKeys = par("hasKeys");
    mobSpeed = par("mobSpeed");
    rng.seed(getIndex() + 42);

    // --- Level-1 SUMO mobility: use the real trace when configured ---
    // Trace-driven OBUs are placed by the trace; the synthetic street
    // placement below stays as the fallback so nothing else changes.
    const char *traceFile = par("sumoTraceFile");
    if (traceFile && traceFile[0] != '\0' && loadSumoTrace(traceFile, getIndex())) {
        useSumo = true;
        curSpeed = trace[0].speed;
        posX = trace[0].x;
        posY = trace[0].y;
        getDisplayString().setTagArg("i", 0, "car");   // display only
        updatePosition();
        EV << "OBU-" << getIndex() << " loaded SUMO trace (" << trace.size()
           << " steps, v0=" << trace[0].speed << " m/s)\n";
    }
    else {
    // --- place the car on its street (visual mobility, city grid) ---
    // streets: 0 y=250 east, 1 y=450 west, 2 x=250 south, 3 x=650 north
    int street = getIndex() % 4;
    int numObus = getParentModule()->par("numObus");
    int perStreet = std::max(1, (numObus + 3) / 4);
    int slot = getIndex() / 4;
    const char *icon;
    if (street < 2) {   // horizontal street
        posX = 20 + slot * (860.0 / perStreet);
        posY = (street == 0) ? 250 : 450;
        dirX = (street == 0) ? 1 : -1;
        dirY = 0;
        icon = dirX > 0 ? "car" : "carw";   // images: east / west
    }
    else {              // vertical street
        posX = (street == 2) ? 250 : 650;
        posY = 20 + slot * (660.0 / perStreet);
        dirY = (street == 2) ? 1 : -1;
        dirX = 0;
        icon = dirY > 0 ? "cars" : "carn";  // images: south / north
    }
    getDisplayString().setTagArg("i", 0, icon);   // display only
    updatePosition();
    }   // end of synthetic-placement fallback

    moveTimer = new cMessage("move");
    scheduleAt(simTime() + 0.1, moveTimer);

    if (hasKeys) {
        // start beaconing immediately
        scheduleAt(simTime() + uniform(0, msgInterval), new cMessage("beacon"));
    }
    // else: wait for the TA's key distribution message (Algorithm 1)
}

void VanetNode::handleMessage(cMessage *msg)
{
    if (msg == moveTimer) {
        if (useSumo) {
            // Level-1 SUMO: position + velocity come from the real trace.
            // Same 0.1 s tick as before -> identical event count, no change
            // to any Table 4 measurement (mobility is display/data only).
            int step = (int)std::llround(simTime().dbl() / 0.1);
            if (step >= 0 && step < (int)trace.size()) {
                const SumoRow &r = trace[step];
                posX = r.x;
                posY = r.y;
                curSpeed = r.speed;
                // pick the icon that matches the current heading (display)
                double dx = (step > 0) ? trace[step].x - trace[step-1].x : 0;
                double dy = (step > 0) ? trace[step].y - trace[step-1].y : 0;
                const char *icon = "car";
                if (std::fabs(dx) >= std::fabs(dy))
                    icon = (dx >= 0) ? "car" : "carw";
                else
                    icon = (dy >= 0) ? "cars" : "carn";
                getDisplayString().setTagArg("i", 0, icon);
                updatePosition();
                // record the genuine SUMO velocity (mean is written in finish())
                recordScalar("speed_ms", curSpeed);
                speedSum += curSpeed;
                speedSamples++;
            }
            // beyond the trace: the car simply stops (already recorded)
            scheduleAt(simTime() + 0.1, moveTimer);
            return;
        }
        // visual mobility only: drive along the street, wrap around.
        // tick every 0.1 s at mobSpeed px/s -> clearly visible driving
        posX += dirX * mobSpeed * 0.1;
        posY += dirY * mobSpeed * 0.1;
        if (posX > 900)
            posX -= 900;
        if (posX < 0)
            posX += 900;
        if (posY > 700)
            posY -= 700;
        if (posY < 0)
            posY += 700;
        updatePosition();
        scheduleAt(simTime() + 0.1, moveTimer);
    }
    else if (msg->isSelfMessage() && strcmp(msg->getName(), "beacon") == 0) {
        // --- Algorithm 2: sign the vehicular message ---
        // cost model: 5*tu + 2*tq + tqh = 0.027 ms (0.088 ms hardened)
        cPacket *pkt = new cPacket("signedMsg");
        long bitLen = (payloadBytes + signatureBytes) * 8;
        if (hardened)
            bitLen += authBits;   // 8-qubit auth register rides with the sig
        pkt->setBitLength(bitLen);
        pkt->setTimestamp(simTime());                 // arrival timestamp
        pkt->setKind(1);                              // 1 = signed message
        send(pkt, "signOut");
        sentCount++;
        EV << "OBU-" << getIndex() << " signed message #" << sentCount
           << " (sign cost " << signTime * 1e3 << " ms"
           << (hardened ? ", auth register attached" : "")
           << (useSumo ? ", v=" + std::to_string(curSpeed).substr(0, 5) + " m/s" : "")
           << ")\n";
        recordScalar("signTime_ms", signTime * 1e3);
        scheduleAt(simTime() + msgInterval, new cMessage("beacon"));
        delete msg;
    }
    else if (strcmp(msg->getName(), "keyDist") == 0) {
        // Algorithm 1: key + entanglement received from the TA
        hasKeys = true;
        cPacket *ack = new cPacket("ack");
        ack->setBitLength(64);
        send(ack, "ackOut");
        scheduleAt(simTime() + uniform(0, msgInterval), new cMessage("beacon"));
        delete msg;
    }
    else {
        delete msg;   // acks etc.
    }
}

void VanetNode::finish()
{
    recordScalar("messagesSent", sentCount);
    recordScalar("hardened", hardened ? 1 : 0);
    if (hardened)
        recordScalar("authBitsPerMsg", authBits);
    // proof of visual mobility: where this car ended up on the street
    recordScalar("posX_final", posX);
    recordScalar("posY_final", posY);
    // Level-1 SUMO: the genuine velocity this car carried (proof the trace
    // was used, and the "give velocity to the OBUs" deliverable)
    if (useSumo) {
        recordScalar("sumoUsed", 1);
        recordScalar("speedAvg_ms", speedSamples ? speedSum / speedSamples : 0.0);
    }
    if (moveTimer) {
        cancelEvent(moveTimer);
        delete moveTimer;
        moveTimer = nullptr;
    }
}
