//
// CSP module: stores aggregated signatures and message logs, performs
// batch verification (Algorithm 4) and records communication statistics.
//

#include <omnetpp.h>

using namespace omnetpp;

class CSP : public cSimpleModule
{
  protected:
    virtual void initialize() override;
    virtual void handleMessage(cMessage *msg) override;
    virtual void finish() override;

    double verifyTimePerSigner = 0.026e-3;
    bool hardened = false;                   // entanglement check on/off
    double hardenedCheckTime = 0.020e-3;     // extra t_cmp = 0.020 ms
    long storedAggregates = 0;
    long storedSigners = 0;
    long storedBytes = 0;
};

Define_Module(CSP);

void CSP::initialize()
{
    verifyTimePerSigner = par("verifyTimePerSigner");
    hardened = par("hardened");
    hardenedCheckTime = par("hardenedCheckTime");
}

void CSP::handleMessage(cMessage *msg)
{
    int k = msg->getKind();
    auto *pkt = check_and_cast<cPacket *>(msg);
    long bytes = pkt->getByteLength();

    // batch verification: k * (2tq + 2tu + tcmp) = k * 0.026 ms;
    // hardened adds t_cmp per signer for the entanglement check
    double perSigner = verifyTimePerSigner +
                       (hardened ? hardenedCheckTime : 0);
    double verifyTime = k * perSigner;
    recordScalar("cspVerifyTime_ms", verifyTime * 1e3);
    if (hardened)
        recordScalar("cspHardenedCheck_ms", k * hardenedCheckTime * 1e3);
    recordScalar("cspAggregateBytes", bytes);

    storedAggregates++;
    storedSigners += k;
    storedBytes += bytes;

    EV << "CSP stored+verified aggregate: " << k << " signers, " << bytes
       << " bytes, verify " << verifyTime * 1e3 << " ms\n";
    delete msg;
}

void CSP::finish()
{
    recordScalar("hardened", hardened ? 1 : 0);
    recordScalar("cspAggregates", storedAggregates);
    recordScalar("cspSigners", storedSigners);
    recordScalar("cspBytesLogged", storedBytes);
}
