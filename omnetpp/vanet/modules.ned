//
// On-Board Unit: collects vehicular data, signs it (Algorithm 2) and
// transmits the signed messages to the RSU over the DSRC channel.
//
simple VanetNode
{
    parameters:
        int nodeIndex = default(-1);        // OBU id
        double msgInterval @unit(s) = default(0.1s);        // beacon period (s)
        double signTime @unit(s) = default(0.027ms);        // 5*tu + 2*tq + tqh
        int payloadBytes = default(128);    // vehicular data (speed/loc)
        int signatureBytes = default(778);  // quantum signature comm cost
        bool hasKeys = default(false);      // set when Alg. 1 completed
        bool hardened = default(false);     // attach the 8-qubit auth register
        int authBits = default(16);         // teleported: 2 classical bits/qubit
        double mobSpeed = default(40);      // visual car speed (display px/s)
        // --- Level-1 SUMO mobility (pre-fed trace; display/data only) ---
        // When sumoTraceFile is set, this OBU reads its own vehicle's real
        // SUMO speed + position from the trace (Krauss car-following model)
        // instead of driving a synthetic straight line. Radio and cost model
        // are untouched, so Table 4 measurements do not change.
        string sumoTraceFile = default("");  // path to sumo_trace.csv ("" = off)
        volatile double msgCount = default(0);
        @display("p=0,0");
    gates:
        input keyIn;
        output ackOut;
        output signOut;
}

//
// Roadside Unit: collects signed messages from OBUs, verifies their
// structure and aggregates them (Algorithm 3).
//
simple RSU
{
    parameters:
        double aggWindow @unit(s) = default(0.1s);          // aggregation period
        int sigBytes = default(778);
        double verifyTimePerSigner @unit(s) = default(0.026ms); // 2tq+2tu+tcmp
        bool hardened = default(false);     // forward auth registers too
        int authBitsPerSigner = default(16); // 8-qubit register: 2 bits/qubit
        // Level-1 SUMO city: draw the real street map from this CSV
        // ("" = the default synthetic 4-street grid)
        string sumoStreetsFile = default("");
        @display("p=0,0");
    gates:
        input taKeyIn;
        input portIn[];          // one per OBU
        output cspOut;           // aggregate -> CSP
        output taAggOut;         // aggregate -> TA (verification)
}

//
// Trusted Authority: generates key pairs, distributes entanglement
// (Algorithm 1) and performs final aggregate verification (Algorithm 4).
//
simple TA
{
    parameters:
        double keyDistDelay @unit(s) = default(5ms);
        double verifyTimePerSigner @unit(s) = default(0.026ms);
        bool hardened = default(false);         // entanglement check on/off
        double hardenedCheckTime @unit(s) = default(0.020ms);  // extra t_cmp
        @display("p=0,0");
    gates:
        output keyOut[];         // one per OBU
        input ackIn[];           // one per OBU
        output rsuKeyOut;
        input verifyIn;          // aggregate from RSU
}

//
// Cloud Service Provider: stores the aggregated signatures and logs,
// batch-verifies them and reports statistics.
//
simple CSP
{
    parameters:
        double verifyTimePerSigner @unit(s) = default(0.026ms);
        bool hardened = default(false);         // entanglement check on/off
        double hardenedCheckTime @unit(s) = default(0.020ms);  // extra t_cmp
        @display("p=0,0");
    gates:
        input portIn;            // aggregate from RSU
}
