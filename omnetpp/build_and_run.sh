#!/usr/bin/env bash
# =============================================================================
# Build OMNeT++ (if needed), then the VANET project, then run a config.
# Usage (from the OMNeT++ MSYS2 shell):
#     bash build_and_run.sh [ConfigName]      # default: Small
# =============================================================================
set -e

OMNET="/c/Users/tonda/omnetpp-6.0.3/omnetpp-6.0.3"
SRC="/d/Projects/DefaultProject/omnetpp/vanet"
BUILD="/c/Users/tonda/vanet-sim"      # space-free build dir (OMNeT++ dislikes spaces)
CONFIG="${1:-Small}"

echo "=== [1/3] OMNeT++ toolchain ==="
cd "$OMNET"
source setenv
# configure.user defaults are used; only configure once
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

echo "=== [3/3] Running config: $CONFIG ==="
{ ./vanet-sim -u Cmdenv -n . -c "$CONFIG" > "run_${CONFIG}.log" 2>&1; } || \
    { ./vanet-sim.exe -u Cmdenv -n . -c "$CONFIG" >> "run_${CONFIG}.log" 2>&1; } || true
echo "--- tail of run_${CONFIG}.log ---"
tail -n 40 "run_${CONFIG}.log"
echo "=== DONE: results in $BUILD/results/ ==="
