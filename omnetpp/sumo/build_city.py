#!/usr/bin/env python3
"""
Level-1 SUMO integration: build a real city and export per-vehicle mobility.

What this does (SUMO does all the physics - we only carry the numbers out):
  1. netgenerate  -> a grid city network (streets, junctions, speeds)
  2. randomTrips  -> random origin/destination trips for the vehicles
  3. duarouter    -> shortest routes for every trip
  4. sumo         -> headless simulation (Krauss car-following model) with
                     FCD output: the real, per-vehicle speed & position.
  5. parse        -> omnetpp/vanet/sumo_trace.csv   (position + speed, 0.1 s)
                     omnetpp/vanet/sumo_streets.csv (street segments to draw)

The trace is *pre-fed*: OMNeT++ reads it, SUMO does not run inside the
network simulation.  The radio, the cost model and every measurement in
Table 4 are untouched - this only gives the OBUs genuine velocities.

Run:  python omnetpp/sumo/build_city.py
"""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
SUMO_HOME = r"C:\Program Files (x86)\sumo"
BIN = os.path.join(SUMO_HOME, "bin")

WORK = os.path.join(HERE, "work")
NET = os.path.join(WORK, "city.net.xml")
TRIPS = os.path.join(WORK, "city.trips.xml")
ROUTES = os.path.join(WORK, "city.rou.xml")
FCD = os.path.join(WORK, "city.fcd.xml")

# output for OMNeT++ (same folder as the .ned files -> build script copies it)
VANET_DIR = os.path.join(HERE, "..", "vanet")
TRACE_CSV = os.path.join(VANET_DIR, "sumo_trace.csv")
STREETS_CSV = os.path.join(VANET_DIR, "sumo_streets.csv")

# city grid: 6x6 junctions, 250 m streets -> a 1250 x 1250 m town.
# The canvas is scaled separately, so the physical size need not match 900x700.
GRID_X, GRID_Y = 6, 6
STREET_LEN = 250.0        # m
EDGE_SPEED = 13.9         # m/s ~ 50 km/h (typical urban limit)

NUM_VEHICLES = 55         # trips to generate (we keep the best 46 for the OBUs)
KEEP_OBUS = 46            # paper: 46 OBU devices
SIM_END = 60.0            # s (matches sim-time-limit)
STEP = 0.1                # s (matches the OBU move tick / msgInterval)
DEPART_END = 4.0          # s - all vehicles start within the first seconds
MIN_DISTANCE = 500        # m - long routes so cars keep moving the whole run

# canvas (must match network.ned: bgb=900,700)
CANVAS_W, CANVAS_H = 900.0, 700.0
MARGIN = 40.0             # px kept free at the border


def run(cmd, **kw):
    """Run a SUMO tool, echoing the command."""
    print("  $", " ".join(cmd))
    env = dict(os.environ)
    env["SUMO_HOME"] = SUMO_HOME
    env["PATH"] = BIN + os.pathsep + env.get("PATH", "")
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        sys.exit(f"FAILED: {cmd[0]} (exit {r.returncode})")
    return r


def make_network():
    print("[1/5] netgenerate: grid city")
    run([
        os.path.join(BIN, "netgenerate.exe"),
        "--grid",
        f"--grid.x-number={GRID_X}",
        f"--grid.y-number={GRID_Y}",
        f"--grid.x-length={STREET_LEN}",
        f"--grid.y-length={STREET_LEN}",
        f"--default.speed={EDGE_SPEED}",
        "--no-turnarounds=true",       # keep junctions simple
        "-o", NET,
    ])


def make_routes():
    print("[2/5] randomTrips: origin/destination trips")
    run([
        sys.executable,
        os.path.join(SUMO_HOME, "tools", "randomTrips.py"),
        "-n", NET,
        "-r", ROUTES,
        "-o", TRIPS,
        "--seed", "42",                # deterministic -> reproducible numbers
        "-b", "0",
        "-e", str(DEPART_END),
        "-p", f"{DEPART_END / NUM_VEHICLES:.4f}",
        "--min-distance", str(MIN_DISTANCE),
        "--route-file", ROUTES,        # randomTrips calls duarouter itself
        "--validate",
    ])


def run_sumo():
    print("[3/5] sumo: headless simulation with FCD output")
    run([
        os.path.join(BIN, "sumo.exe"),
        "-n", NET,
        "-r", ROUTES,
        "--begin", "0",
        "--end", str(SIM_END),
        "--step-length", str(STEP),
        "--seed", "42",
        "--time-to-teleport", "-1",    # no teleporting: positions stay physical
        "--fcd-output", FCD,
        "--no-warnings", "true",
        "--duration-log.statistics",
    ])


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
def load_junctions(net_file):
    """junction id -> (x, y) in SUMO metres."""
    root = ET.parse(net_file).getroot()
    junc = {}
    for j in root.iter("junction"):
        jid = j.get("id")
        if jid and not jid.startswith(":"):      # skip internal junctions
            junc[jid] = (float(j.get("x")), float(j.get("y")))
    return junc


def street_segments(net_file):
    """List of ((x1,y1),(x2,y2)) in SUMO metres - one per normal street."""
    root = ET.parse(net_file).getroot()
    junc = load_junctions(net_file)
    segs = []
    seen = set()
    for e in root.iter("edge"):
        if e.get("function") == "internal":
            continue
        a, b = e.get("from"), e.get("to")
        if a in junc and b in junc:
            key = tuple(sorted([a, b]))
            if key in seen:
                continue
            seen.add(key)
            segs.append((junc[a], junc[b]))
    return segs


def read_fcd(fcd_file):
    """veh id -> list of (step, x, y, speed, angle), sorted by step."""
    veh = {}
    for _, elem in ET.iterparse(fcd_file):
        if elem.tag == "timestep":
            t = float(elem.get("time"))
            step = int(round(t / STEP))
            for v in elem.findall("vehicle"):
                vid = v.get("id")
                veh.setdefault(vid, []).append((
                    step,
                    float(v.get("x")),
                    float(v.get("y")),
                    float(v.get("speed")),      # m/s - the real SUMO velocity
                    float(v.get("angle")),
                ))
            elem.clear()
    for vid in veh:
        veh[vid].sort(key=lambda r: r[0])
    return veh


def pick_obu_vehicles(veh):
    """Choose KEEP_OBUS vehicles that stay on the road the longest."""
    ranked = sorted(
        veh.items(),
        key=lambda kv: (-len(kv[1]), kv[0]),     # most steps first, then by id
    )
    chosen = [vid for vid, _ in ranked[:KEEP_OBUS]]
    if len(chosen) < KEEP_OBUS:
        sys.exit(f"Only {len(chosen)} vehicles in the SUMO run - need {KEEP_OBUS}.")
    return chosen


def make_mapper(segs):
    """SUMO metres -> canvas pixels (fit the city, keep aspect, add margin)."""
    xs = [p[0] for s in segs for p in s]
    ys = [p[1] for s in segs for p in s]
    minx, maxx = min(xs), max(xs)
    miny, maxy = min(ys), max(ys)
    w = max(maxx - minx, 1.0)
    h = max(maxy - miny, 1.0)
    scale = min((CANVAS_W - 2 * MARGIN) / w, (CANVAS_H - 2 * MARGIN) / h)
    # centre the city on the canvas
    ox = (CANVAS_W - w * scale) / 2.0
    oy = (CANVAS_H - h * scale) / 2.0

    def to_px(x, y):
        return (ox + (x - minx) * scale, oy + (y - miny) * scale)

    return to_px


def write_outputs():
    print("[4/5] parsing FCD output")
    segs = street_segments(NET)
    veh = read_fcd(FCD)
    chosen = pick_obu_vehicles(veh)
    to_px = make_mapper(segs)

    print(f"      {len(veh)} vehicles simulated, keeping {len(chosen)} for the OBUs")

    # --- street map (canvas px, 1 decimal) ---
    with open(STREETS_CSV, "w", encoding="utf-8") as f:
        f.write("# street segments in canvas pixels (generated by build_city.py)\n")
        f.write("x1,y1,x2,y2\n")
        for (x1, y1), (x2, y2) in segs:
            px1, py1 = to_px(x1, y1)
            px2, py2 = to_px(x2, y2)
            f.write(f"{px1:.1f},{py1:.1f},{px2:.1f},{py2:.1f}\n")

    # --- mobility trace ---
    # row: obu,step,x_px,y_px,speed_mps,angle
    total_rows = 0
    with open(TRACE_CSV, "w", encoding="utf-8") as f:
        f.write("# SUMO mobility trace (canvas px, speed m/s) "
                "generated by build_city.py\n")
        f.write("obu,step,x,y,speed,angle\n")
        for obu, vid in enumerate(chosen):
            for step, x, y, speed, angle in veh[vid]:
                px, py = to_px(x, y)
                f.write(f"{obu},{step},{px:.2f},{py:.2f},{speed:.3f},{angle:.1f}\n")
                total_rows += 1

    # --- summary ---
    print("[5/5] wrote:")
    print(f"      {STREETS_CSV}   ({len(segs)} street segments)")
    print(f"      {TRACE_CSV}    ({total_rows} rows, "
          f"{len(chosen)} OBUs x {int(SIM_END / STEP)} steps)")

    all_speeds = [r[3] for vid in chosen for r in veh[vid]]
    moving = [s for s in all_speeds if s > 0.05]
    if all_speeds:
        print(f"      speed: mean {sum(all_speeds)/len(all_speeds)*3.6:5.1f} km/h, "
              f"max {max(all_speeds)*3.6:5.1f} km/h, "
              f"moving {100.0*len(moving)/len(all_speeds):.0f}% of the time")
    # how many OBUs are still moving at the very end?
    alive = sum(1 for vid in chosen if veh[vid] and veh[vid][-1][3] > 0.05)
    print(f"      {alive}/{len(chosen)} OBUs still moving at t={SIM_END:.0f}s")


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(VANET_DIR, exist_ok=True)
    if not os.path.isdir(BIN):
        sys.exit(f"SUMO not found at {SUMO_HOME}. Install SUMO first.")
    make_network()
    make_routes()
    run_sumo()
    write_outputs()
    print("\nDone. Now run the OMNeT++ 'Sumo' config to use this mobility.")


if __name__ == "__main__":
    main()
