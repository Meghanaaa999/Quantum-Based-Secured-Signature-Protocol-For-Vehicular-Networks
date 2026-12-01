//
// TA module: Algorithm 1 (setup and key distribution) and
// Algorithm 4 (verification of the aggregate signature).
//

#include <omnetpp.h>

using namespace omnetpp;

class TA : public cSimpleModule
{
  protected:
    virtual void initialize() override;
    virtual void handleMessage(cMessage *msg) override;
    virtual void finish() override;

    double keyDistDelay = 5e-3;
    double verifyTimePerSigner = 0.026e-3;   // 2tq + 2tu + tcmp
    bool hardened = false;                   // entanglement check on/off
    double hardenedCheckTime = 0.020e-3;     // extra t_cmp = 0.020 ms
    long verifiedAggregates = 0;
    long totalSigners = 0;
};

Define_Module(TA);

void TA::initialize()
{
    keyDistDelay = par("keyDistDelay");
    hardened = par("hardened");
    hardenedCheckTime = par("hardenedCheckTime");

    // --- Algorithm 1: generate key pairs + entangle, distribute to OBUs ---
    int n = hasGate("keyOut") ? gateSize("keyOut") : 0;
    for (int i = 0; i < n; i++) {
        cPacket *key = new cPacket("keyDist");
        key->setBitLength(1024);              // key material per OBU
        sendDelayed(key, keyDistDelay + i * 1e-4, "keyOut", i);
    }
    // and to the RSU (entanglement OBU<->RSU links)
    sendDelayed(new cPacket("keyDist"), keyDistDelay, "rsuKeyOut");
    EV << "TA distributed keys to " << n << " OBUs and the RSU\n";
}

void TA::handleMessage(cMessage *msg)
{
    if (strcmp(msg->getName(), "aggregate") == 0) {
        // --- Algorithm 4: batch verification of |S_agg> ---
        int k = msg->getKind();
        // hardened: +t_cmp per signer (fidelity check on auth registers)
        double perSigner = verifyTimePerSigner +
                           (hardened ? hardenedCheckTime : 0);
        double verifyTime = k * perSigner;   // seconds
        recordScalar("taVerifyTime_ms", verifyTime * 1e3);
        if (hardened)
            recordScalar("taHardenedCheck_ms", k * hardenedCheckTime * 1e3);
        recordScalar("taSignersVerified", k);
        verifiedAggregates++;
        totalSigners += k;
        EV << "TA verified aggregate of " << k << " signatures in "
           << verifyTime * 1e3 << " ms"
           << (hardened ? " (incl. entanglement check)" : "") << "\n";
    }
    delete msg;   // acks and verdicts
}

void TA::finish()
{
    recordScalar("hardened", hardened ? 1 : 0);
    recordScalar("taAggregatesVerified", verifiedAggregates);
    recordScalar("taTotalSigners", totalSigners);
}
