#!/usr/bin/env python3
"""Copy the linker from this repo into a MUIOGO checkout's oglink/ folder (a release).

The linker is developed here and shipped in MUIOGO as oglink/ (AGENTS.md: "A sync into MUIOGO is a
release"). This makes MUIOGO's copy of every shared file identical to this repo's, leaves out the
research-only parts MUIOGO does not ship, and records which commit it came from.

    python scripts/sync_to_muiogo.py ~/Projects/MUIOGO            # copy
    python scripts/sync_to_muiogo.py ~/Projects/MUIOGO --check    # only report differences

Shared (this repo -> MUIOGO/oglink/):
  oglink/                     the package, without the research-only modules below
  tests/                      without the tests of research-only code
  IHME-GBD_2023_DATA/, DATA.md, oglink_countries.example.json
Research-only, never copied: oglink/viz/, oglink/env_accounts.py, oglink/clews_driver.py, and
the tail of oglink/report.py and oglink/muiogo_run.py from their "# --- research-only" line.
MUIOGO's own files in oglink/ (README.md, REVIEW_FIXES.md, pytest.ini, .gitignore) are left alone.
A shared file present in MUIOGO but no longer here is removed (git keeps its history).

Standard library only. Run it from a clean checkout of this repo, on the commit to release.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RESEARCH_MODULES = {"viz", "env_accounts.py", "clews_driver.py"}
RESEARCH_TESTS = {"test_viz.py", "test_env_accounts.py", "test_clews_driver.py", "test_coupled_deck.py"}
TRIMMED = {"report.py", "muiogo_run.py"}           # shipped without their research-only tail
MARKER = "# --- research-only"
TREES = [("oglink", "oglink"), ("tests", "tests"), ("IHME-GBD_2023_DATA", "IHME-GBD_2023_DATA")]
FILES = ["DATA.md", "oglink_countries.example.json"]
SKIP_NAMES = {"__pycache__", ".pytest_cache", ".DS_Store"}
RECORD = "SYNCED_FROM"


def shipped(rel: Path) -> bool:
    """Is this file (relative to the repo) part of what MUIOGO ships?"""
    if any(part in SKIP_NAMES or part.endswith(".pyc") for part in rel.parts):
        return False
    if rel.parts[0] == "oglink" and len(rel.parts) > 1 and rel.parts[1] in RESEARCH_MODULES:
        return False
    if rel.parts[0] == "tests" and rel.name in RESEARCH_TESTS:
        return False
    return True


def content(rel: Path) -> bytes:
    """The bytes MUIOGO gets for a shipped file: the research-only tail cut where there is one."""
    data = (REPO / rel).read_bytes()
    if rel.parts[0] == "oglink" and len(rel.parts) == 2 and rel.name in TRIMMED:
        text = data.decode("utf-8")
        cut = text.find("\n" + MARKER)
        if cut != -1:
            data = (text[:cut].rstrip("\n") + "\n").encode("utf-8")
    return data


def planned():
    """{path relative to MUIOGO/oglink: bytes} for everything this repo ships."""
    out = {}
    for src, dst in TREES:
        for f in sorted((REPO / src).rglob("*")):
            rel = f.relative_to(REPO)
            if f.is_file() and shipped(rel):
                out[Path(dst) / f.relative_to(REPO / src)] = content(rel)
    for name in FILES:
        out[Path(name)] = content(Path(name))
    return out


def existing(target: Path):
    """Shared files already in MUIOGO/oglink (inside the shared trees, or the shared top files)."""
    found = set()
    for _src, dst in TREES:
        root = target / dst
        if root.is_dir():
            for f in root.rglob("*"):
                rel = f.relative_to(target)
                if f.is_file() and not any(p in SKIP_NAMES or p.endswith(".pyc") for p in rel.parts):
                    found.add(rel)
    found.update(Path(n) for n in FILES if (target / n).is_file())
    return found


def commit_here():
    def git(*a):
        return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True).stdout.strip()
    return git("rev-parse", "HEAD"), git("status", "--porcelain", "--untracked-files=no")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("muiogo", help="a MUIOGO checkout (the folder that holds oglink/)")
    ap.add_argument("--check", action="store_true", help="only report what differs; change nothing")
    args = ap.parse_args()
    target = Path(args.muiogo).expanduser().resolve() / "oglink"
    if not (target / "oglink" / "__init__.py").is_file():
        sys.exit(f"{target} is not MUIOGO's linker folder (no oglink/oglink/__init__.py)")
    commit, dirty = commit_here()
    if dirty and not args.check:
        sys.exit("this repo has uncommitted changes; a release is made from a commit. Commit or stash first.")

    want = planned()
    have = existing(target)
    added = [p for p in want if p not in have]
    changed = [p for p in want if p in have and (target / p).read_bytes() != want[p]]
    removed = sorted(p for p in have if p not in want)

    def show(label, paths):
        if paths:
            print(f"{label} ({len(paths)}):")
            for p in sorted(paths):
                print(f"  {p}")
    show("new in MUIOGO", added)
    show("changed", changed)
    show("removed (no longer shared)", removed)
    if not (added or changed or removed):
        print(f"MUIOGO's oglink/ already matches this repo ({commit[:8]}).")
        return 0
    if args.check:
        return 1

    for p in added + changed:
        dest = target / p
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(want[p])
        shutil.copymode(REPO / p, dest)       # the shared trees and files keep their names
    for p in removed:
        (target / p).unlink()
    (target / RECORD).write_text(
        "The linker in this folder is released from https://github.com/marcelolafleur/ogclews-link\n"
        f"commit {commit}\n"
        "Change it there, then copy it here with that repo's scripts/sync_to_muiogo.py.\n",
        encoding="utf-8")
    # what was written must now match exactly
    leftover = [p for p, data in want.items() if (target / p).read_bytes() != data]
    if leftover:
        sys.exit(f"copy did not take for: {', '.join(map(str, leftover))}")
    print(f"\nSynced: MUIOGO's oglink/ now matches ogclews-link {commit[:8]} (recorded in oglink/{RECORD}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
