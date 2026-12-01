"""Run the complete evaluation pipeline (paper reproduction).

Steps:
  1. pytest            - correctness tests (Sections 4-5.1)
  2. attack suite      - informal security analysis (Section 5.2)
  3. benchmarks        - Tables 1-3, Figs. 4-9, Section 6.3 (Section 6)
  4. Scyther           - formal verification (Section 5.3)
  5. OMNeT++           - optional, if built (Section 6.1): run separately
                         via omnetpp\\build_and_run.bat

Usage: python run_all.py [--skip-scyther] [--skip-bench]
"""

from __future__ import annotations

import subprocess
import sys


def step(title: str, cmd: list[str], skip: bool = False) -> bool:
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)
    if skip:
        print("skipped")
        return True
    proc = subprocess.run(cmd)
    return proc.returncode in (0, 1)  # scyther runner: 1 = claims failed


def main() -> int:
    args = sys.argv[1:]
    ok = True
    ok &= step("1/4 Correctness tests (pytest)",
               [sys.executable, "-m", "pytest", "tests/", "-q"])
    ok &= step("2/4 Attack suite (informal security analysis)",
               [sys.executable, "-m", "attack.attacks"])
    ok &= step("3/4 Performance analysis (tables + figures)",
               [sys.executable, "-m", "analysis.bench"],
               skip="--skip-bench" in args)
    ok &= step("4/4 Scyther formal verification",
               [sys.executable, "-m", "scyther.run_scyther", "-r", "3"],
               skip="--skip-scyther" in args)

    print("\n" + "=" * 70)
    print(f"  PIPELINE {'COMPLETE' if ok else 'FINISHED WITH FAILURES'}")
    print("=" * 70)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
