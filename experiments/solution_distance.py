#!/usr/bin/env python3
"""Compare two CBC/CLP solution files (-solu / -solution output) column by column.

Purpose: experiment 6.1 — measure whether two solves of (nearly) the same LP land
on the same optimum. Degenerate LPs can return different activity vectors at the
same objective; the coupling loop reads activities, so this distance is the noise
injected into the exchanged vector.

Usage: python3 solution_distance.py A.txt B.txt [--top 20]

Parses lines of the form: <idx> <name> <value> <reduced-cost/dual>. Compares the
intersection of names (report set differences too — a name mismatch is itself a
finding for basis transfer).
"""
import math, sys


def parse(path):
    vals = {}
    status = None
    with open(path) as f:
        for line in f:
            if status is None:
                status = line.strip()
                continue
            parts = line.split()
            if len(parts) >= 3 and parts[0].lstrip("-").isdigit():
                name = parts[1]
                try:
                    vals[name] = float(parts[2])
                except ValueError:
                    continue
    return status, vals


def main(a_path, b_path, top=20):
    sa, a = parse(a_path)
    sb, b = parse(b_path)
    print(f"A: {a_path}\n   status: {sa}\n   entries: {len(a)}")
    print(f"B: {b_path}\n   status: {sb}\n   entries: {len(b)}")
    only_a, only_b = set(a) - set(b), set(b) - set(a)
    if only_a or only_b:
        print(f"NAME MISMATCH: {len(only_a)} only in A, {len(only_b)} only in B "
              f"(examples: {sorted(only_a)[:3]} / {sorted(only_b)[:3]})")
    common = sorted(set(a) & set(b))
    diffs = [(abs(a[n] - b[n]), n) for n in common]
    l2 = math.sqrt(sum(d * d for d, _ in diffs))
    linf, linf_name = max(diffs) if diffs else (0.0, "")
    changed = sum(1 for d, _ in diffs if d > 1e-9)
    scale = math.sqrt(sum(a[n] * a[n] for n in common)) or 1.0
    print(f"common entries: {len(common)}")
    print(f"changed (>1e-9): {changed} ({100.0 * changed / max(1, len(common)):.2f}%)")
    print(f"L2: {l2:.6g}   relative L2: {l2 / scale:.3e}")
    print(f"Linf: {linf:.6g} at {linf_name}")
    print(f"top {top} moves:")
    for d, n in sorted(diffs, reverse=True)[:top]:
        print(f"  {d:14.6g}  {n}  ({a[n]:.6g} -> {b[n]:.6g})")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    top = int(sys.argv[sys.argv.index("--top") + 1]) if "--top" in sys.argv else 20
    main(sys.argv[1], sys.argv[2], top)
