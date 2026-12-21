#!/usr/bin/env python3
"""Copy the linker from this repo into a MUIOGO checkout's oglink/ folder (a release).

The linker is developed here and shipped in MUIOGO as oglink/ (AGENTS.md: "A sync into MUIOGO is a
release"). This makes MUIOGO's copy of every shared file identical to this repo's at a commit,
leaves out the research-only parts MUIOGO does not ship, and records which commit it came from.

    python scripts/sync_to_muiogo.py ~/Projects/MUIOGO              # copy this repo's HEAD
    python scripts/sync_to_muiogo.py ~/Projects/MUIOGO --check      # only report differences
    python scripts/sync_to_muiogo.py ~/Projects/MUIOGO --commit X   # another commit

Every file is read from the commit itself (git), never from the working folder, so what ships is
exactly what SYNCED_FROM names: uncommitted edits and stray files are never included, and line
endings are the committed ones on every platform.

Shared (this repo -> MUIOGO/oglink/):
  oglink/                     the package, without the research-only modules below
  tests/                      without the tests of research-only code
  IHME-GBD_2023_DATA/, DATA.md, oglink_countries.example.json
Research-only, never copied: oglink/viz/, oglink/env_accounts.py, oglink/clews_driver.py, and
the tail of oglink/report.py and oglink/muiogo_run.py from their "# --- research-only" line.
MUIOGO's own files in oglink/ (README.md, REVIEW_FIXES.md, pytest.ini, .gitignore) are left alone.

A shared file MUIOGO's git tracks but this commit no longer ships is removed (git keeps it in
history). Files MUIOGO's git does not track are never touched, only listed. The copy is refused
while MUIOGO's oglink/ has uncommitted changes, so nothing of anyone's is overwritten.

Standard library only; needs git.
"""
import argparse
import subprocess
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parent.parent
RESEARCH_MODULES = {"viz", "env_accounts.py", "clews_driver.py"}
RESEARCH_TESTS = {"test_viz.py", "test_env_accounts.py", "test_clews_driver.py", "test_coupled_deck.py"}
TRIMMED = {"oglink/report.py", "oglink/muiogo_run.py"}     # shipped without their research-only tail
MARKER = b"\n# --- research-only"
TREES = ["oglink", "tests", "IHME-GBD_2023_DATA"]
FILES = ["DATA.md", "oglink_countries.example.json"]
RECORD = "SYNCED_FROM"


def git(repo, *args, text=True):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=text)
    if r.returncode != 0:
        err = r.stderr if text else r.stderr.decode(errors="replace")
        sys.exit(f"git {' '.join(args)} failed in {repo}: {err.strip()}")
    return r.stdout


def shipped(path: str) -> bool:
    """Is this committed file (a repo-relative posix path) part of what MUIOGO ships?"""
    parts = PurePosixPath(path).parts
    if parts[0] == "oglink" and len(parts) > 1 and parts[1] in RESEARCH_MODULES:
        return False
    if parts[0] == "tests" and parts[-1] in RESEARCH_TESTS:
        return False
    return True


def planned(commit):
    """{path relative to MUIOGO/oglink: (bytes, executable)} for everything this commit ships."""
    listing = git(REPO, "ls-tree", "-r", "--full-tree", commit, "--", *TREES, *FILES)
    out = {}
    for line in listing.splitlines():
        meta, path = line.split("\t", 1)
        mode, kind, _sha = meta.split()
        if kind != "blob" or not shipped(path):
            continue
        data = git(REPO, "show", f"{commit}:{path}", text=False)
        if path in TRIMMED:
            cut = data.find(MARKER)
            if cut == -1:
                sys.exit(f"{path} has no '# --- research-only' line at {commit[:8]}: refusing to ship "
                         "it whole. Restore the marker above its research-only part, then sync again.")
            data = data[:cut].rstrip(b"\n") + b"\n"
        out[PurePosixPath(path)] = (data, mode == "100755")
    for name in FILES:
        if PurePosixPath(name) not in out:
            sys.exit(f"{name} is not in commit {commit[:8]}")
    return out


def tracked(muiogo: Path):
    """Shared files MUIOGO's git tracks under oglink/, relative to MUIOGO/oglink."""
    paths = git(muiogo, "ls-files", "--", *[f"oglink/{t}" for t in TREES], *[f"oglink/{f}" for f in FILES])
    return {PurePosixPath(p).relative_to("oglink") for p in paths.splitlines() if p}


def untracked(muiogo: Path):
    paths = git(muiogo, "ls-files", "--others", "--exclude-standard", "--", *[f"oglink/{t}" for t in TREES])
    return [p for p in paths.splitlines() if p]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("muiogo", help="a MUIOGO checkout (the folder that holds oglink/)")
    ap.add_argument("--check", action="store_true", help="only report what differs; change nothing")
    ap.add_argument("--commit", default="HEAD", help="the ogclews-link commit to release (default: HEAD)")
    args = ap.parse_args()
    muiogo = Path(args.muiogo).expanduser().resolve()
    target = muiogo / "oglink"
    if not (target / "oglink" / "__init__.py").is_file():
        sys.exit(f"{target} is not MUIOGO's linker folder (no oglink/oglink/__init__.py)")
    commit = git(REPO, "rev-parse", "--verify", f"{args.commit}^{{commit}}").strip()
    if git(REPO, "status", "--porcelain", "--untracked-files=no").strip() and args.commit == "HEAD":
        print(f"note: this repo has uncommitted changes; they are not included (releasing {commit[:8]}).")

    want = planned(commit)
    have = tracked(muiogo)
    on_disk = {p for p in want if (target / p).is_file()}
    added = sorted(p for p in want if p not in on_disk)
    changed = sorted(p for p in want if p in on_disk and (target / p).read_bytes() != want[p][0])
    removed = sorted(p for p in have if p not in want)
    record_text = ("The linker in this folder is released from https://github.com/marcelolafleur/ogclews-link\n"
                   f"commit {commit}\n"
                   "Change it there, then copy it here with that repo's scripts/sync_to_muiogo.py.\n")
    record_stale = not (target / RECORD).is_file() or (target / RECORD).read_text(encoding="utf-8") != record_text

    for label, paths in (("new in MUIOGO", added), ("changed", changed), ("removed (no longer shared)", removed)):
        if paths:
            print(f"{label} ({len(paths)}):")
            for p in paths:
                print(f"  {p}")
    strays = untracked(muiogo)
    if strays:
        print(f"not tracked by MUIOGO's git, left as they are ({len(strays)}):")
        for p in strays:
            print(f"  {p}")
    if not (added or changed or removed or record_stale):
        print(f"MUIOGO's oglink/ already matches ogclews-link {commit[:8]}.")
        return 0
    if args.check:
        if not (added or changed or removed):
            print(f"Files match ogclews-link {commit[:8]}, but {RECORD} names another commit.")
        return 1

    dirty = git(muiogo, "status", "--porcelain", "--untracked-files=no", "--", "oglink").strip()
    if dirty:
        sys.exit("MUIOGO's oglink/ has uncommitted changes; commit or stash them first:\n" + dirty)
    for p in added + changed:
        dest = target / p
        dest.parent.mkdir(parents=True, exist_ok=True)
        data, executable = want[p]
        dest.write_bytes(data)
        if executable:
            dest.chmod(dest.stat().st_mode | 0o111)
    for p in removed:
        (target / p).unlink()
    (target / RECORD).write_bytes(record_text.encode("utf-8"))   # "\n" on every platform
    leftover = [str(p) for p, (data, _x) in want.items() if (target / p).read_bytes() != data]
    if leftover:
        sys.exit(f"copy did not take for: {', '.join(leftover)}")
    print(f"\nSynced: MUIOGO's oglink/ now matches ogclews-link {commit[:8]} (recorded in oglink/{RECORD}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
