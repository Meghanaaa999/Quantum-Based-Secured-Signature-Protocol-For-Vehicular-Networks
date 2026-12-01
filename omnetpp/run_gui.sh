#!/usr/bin/env bash
# =============================================================================
# Build the VANET project (if needed), then open the Qtenv GUI animation:
# cars driving on the two-lane road past the RSU, packets flying along
# the links, aggregates flowing to TA/CSP.
#
# Usage (from the OMNeT++ MSYS2 shell):
#     bash run_gui.sh [ConfigName]       # default: Small
# =============================================================================
set -e

OMNET="/c/Users/tonda/omnetpp-6.0.3/omnetpp-6.0.3"
SRC="/d/Projects/DefaultProject/omnetpp/vanet"
BUILD="/c/Users/tonda/vanet-sim"      # space-free build dir (OMNeT++ dislikes spaces)
CONFIG="${1:-Small}"

echo "=== [1/3] OMNeT++ toolchain ==="
cd "$OMNET"
source setenv
if [ ! -f Makefile.inc ]; then
    ./configure
fi
if [ ! -x bin/opp_makemake ] && [ ! -f bin/opp_makemake ]; then
    make -j4
fi
export PATH="$OMNET/bin:$PATH"

echo "=== [2/3] VANET project ==="
mkdir -p "$BUILD"
cp -f "$SRC"/*.ned "$SRC"/*.cc "$SRC"/omnetpp.ini "$BUILD/"
mkdir -p "$BUILD/images"
cp -f "$SRC"/images/*.png "$BUILD/images/" 2>/dev/null || true
cd "$BUILD"
rm -f Makefile
opp_makemake -f
make -j4

echo "=== [3/3] Launching Qtenv GUI: $CONFIG ==="
echo "    Watch the cars drive and the packets animate along the links."
echo "    Close the GUI window to end the session."
./vanet-sim.exe -u Qtenv -n . -c "$CONFIG"
echo "=== GUI session finished ==="
