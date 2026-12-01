//
// VANET network model for the quantum aggregate signature scheme
// (paper Section 6.1: benchmark with 46 OBUs, radial topology)
//
// Entities: TA, RSU, CSP and numObus on-board units, connected over
// classical DSRC-style channels (IEEE 802.11p) that carry the signed
// messages and the aggregate signature.
//
// Flow modeled:
//   Algorithm 1  TA -> OBUs / RSU      key + entanglement distribution
//   Algorithm 2  OBU -> RSU            signed vehicular messages
//   Algorithm 3  RSU -> CSP + TA       aggregate signature forwarding
//   Algorithm 4  TA/CSP                aggregate verification
//
// NOTE: submodule vector size is written BEFORE the colon: obu[n]: Type;
// connection loops use for i=0..n-1 { ... }.
//
network VanetNetwork
{
    parameters:
        int numObus = default(46);              // OBU devices (paper: 46)
        double msgInterval @unit(s) = default(0.1s);      // s between beacons
        double aggWindow @unit(s) = default(0.1s);        // RSU aggregation (s)
        double speedOfLight = default(3e8);           // m/s (unitless: NED cannot divide m by mps)
        double radioRange = default(300);             // OBU <-> RSU distance (m)
        // hardened flag lives on the modules that use it (obu/rsu/ta/csp)
        // light green-gray city ground; streets + buildings are drawn as
        // canvas figures / decorative modules (display only)
        @display("bgb=900,700,#edf2ec");

    submodules:
        ta: TA {
            @display("p=450,60;i=misc/building");
            gates:
                keyOut[parent.numObus];
                ackIn[parent.numObus];
        }
        rsu: RSU {
            @display("p=450,350;i=device/antennatower");
            gates:
                portIn[parent.numObus];
        }
        csp: CSP {
            @display("p=450,640;i=misc/cloud");
        }
        // decorative city blocks (no code, no events: cannot affect
        // any measurement) - they give the canvas a city-map look
        b1: Building { @display("p=115,115;i=misc/building"); }
        b2: Building { @display("p=450,165;i=misc/building"); }
        b3: Building { @display("p=785,115;i=misc/building"); }
        b4: Building { @display("p=115,350;i=misc/building"); }
        b5: Building { @display("p=785,350;i=misc/building"); }
        b6: Building { @display("p=115,590;i=misc/building"); }
        b7: Building { @display("p=450,545;i=misc/building"); }
        b8: Building { @display("p=785,590;i=misc/building"); }
        obu[numObus]: VanetNode {
            @display("p=${10+19*index},${180+2*index};i=car");
        }

    connections allowunconnected:
        // Algorithm 1: TA -> OBU key distribution
        for i=0..numObus-1 {
            ta.keyOut[i] --> {datarate=100Mbps;
                               delay=1ms + (100/parent.speedOfLight)*1s;} --> obu[i].keyIn;
            obu[i].ackOut --> {datarate=100Mbps; delay=1ms;} --> ta.ackIn[i];
        }

        // Algorithm 1: TA -> RSU key distribution
        ta.rsuKeyOut --> {datarate=1Gbps; delay=2ms;} --> rsu.taKeyIn;

        // Algorithm 2: OBU -> RSU signed messages (DSRC 802.11p)
        for i=0..numObus-1 {
            obu[i].signOut --> {datarate=27Mbps;
                                delay=(parent.radioRange/parent.speedOfLight)*1s;} --> rsu.portIn[i];
        }

        // Algorithm 3: RSU -> CSP aggregate + RSU -> TA verification copy
        rsu.cspOut --> {datarate=1Gbps; delay=2ms;} --> csp.portIn;
        rsu.taAggOut --> {datarate=1Gbps; delay=2ms;} --> ta.verifyIn;
}
