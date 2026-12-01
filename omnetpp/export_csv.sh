#!/usr/bin/env bash
# =============================================================================
# Export the scalar results of every config that has been run to CSV
# (openable in Excel or VS Code).
#
# Usage (from the OMNeT++ MSYS2 shell):
#     bash export_csv.sh
# =============================================================================
set -e

OMNET="/c/Users/tonda/omnetpp-6.0.3/omnetpp-6.0.3"
RESULTS="/c/Users/tonda/vanet-sim/results"

cd "$OMNET"
source setenv
export PATH="$OMNET/bin:$PATH"
cd "$RESULTS"

for f in Small General Stress; do
    set -- ${f}*.sca
    if [ -e "$1" ]; then
        out="$(echo "$f" | tr '[:upper:]' '[:lower:]')_export.csv"
        opp_scavetool export -F CSV-R -o "$out" "$f"*.sca
        echo "-> $RESULTS/$out"
    else
        echo "(skipped $f: not run yet)"
    fi
done
echo "=== done: CSV files ready in $RESULTS ==="
