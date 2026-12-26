#!/usr/bin/env python3
"""Run all validation cases in a fresh temporary sandbox and write the evidence."""
import csv, subprocess, sys, tempfile
from pathlib import Path
sys.dont_write_bytecode = True
from setup_sandbox import ENV, ROOT, git, setup

# Default: real 'git push' against the installed hook.
# --direct: for environments where Git does not run hooks. The policy script is called
# directly with the proposed ref update; this does NOT prove that pushes are blocked.
DIRECT = "--direct" in sys.argv

def direct_push(tid, ref, args):
    spec = args[-1]
    source = "" if spec.startswith(":") else ("refs/tags/" + spec if spec.startswith("v") else spec)
    old = head(ref) or "0" * 40
    new = "0" * 40
    if source:
        new = git(work, "rev-parse", source).stdout.strip()
        git(work, "push", "--force", "origin", f"{source}:refs/staging/{tid}")  # transfer objects only
    p = subprocess.run([sys.executable, str(origin / "hooks" / "policy.py")], cwd=origin, env=ENV,
                       input=f"{old} {new} {ref}\n", text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode == 0:
        git(origin, "update-ref", ref, new) if source else git(origin, "update-ref", "-d", ref)
    if source:
        git(origin, "update-ref", "-d", f"refs/staging/{tid}")
    return p

tmp = Path(tempfile.mkdtemp())
origin, work = setup(tmp / "sandbox")
data = work / "data" / "pipeline-runs.csv"
original = (ROOT / "input" / "practice-data.csv").read_bytes()
results = []

def head(ref):
    return git(origin, "rev-parse", "--verify", "-q", ref, check=False).stdout.strip()

def release(version, content):
    """Branch from develop, set the data file, push the branch, merge it into local main."""
    git(work, "fetch", "origin")
    git(work, "switch", "-C", f"release/{version}", "origin/develop")
    data.write_bytes(content)
    git(work, "commit", "--allow-empty", "-am", f"release: {version}")
    git(work, "push", "origin", f"release/{version}")
    git(work, "switch", "-C", "main", "origin/main")
    git(work, "merge", "--no-ff", "-m", f"merge release {version}", f"release/{version}")

def case(tid, name, expected, ref, args, accept, message=""):
    before = head(ref)
    p = direct_push(tid, ref, args) if DIRECT else git(work, *args, check=False)
    after = head(ref)
    ok = (p.returncode == 0) == accept and message in p.stdout and (before != after) == accept
    observed = ("[direct policy run] " if DIRECT else "[git push] ") + ("Accepted" if p.returncode == 0 else "Rejected") + "; server ref " + \
               ("changed" if before != after else "unchanged")
    reason = [l for l in p.stdout.splitlines() if "POLICY REJECTED" in l]
    if reason:
        observed += "; " + reason[0].split("POLICY REJECTED ")[1].strip()
    log = (f"{tid} {name}\nExpected: {expected}\nMode: {'policy.py run directly' if DIRECT else 'real git push'}\nOperation: git {' '.join(args)}\n"
           f"Exit code: {p.returncode}\n{ref} before: {before or '(none)'}\n"
           f"{ref} after:  {after or '(none)'}\n\n--- output ---\n{p.stdout}")
    path = f"evidence/{tid}.log"
    (ROOT / path).write_text(log.replace(str(tmp), "<sandbox>"), encoding="utf-8")
    results.append([tid, name, expected, observed, "PASS" if ok else "FAIL", path])

push_main = ["push", "origin", "main"]
MAIN = "refs/heads/main"

release("1.0.0", original)
case("T01", "Normal input", "Release of 24 valid records is accepted into main", MAIN, push_main, True)
git(work, "tag", "-a", "v1.0.0", "-m", "release 1.0.0")
git(work, "push", "origin", "v1.0.0")
git(work, "switch", "develop")                # back-merge main after every release
git(work, "merge", "--ff-only", "main")
git(work, "push", "origin", "develop")

release("1.0.1", b"")
case("T02", "Missing or empty input", "Empty data file is rejected", MAIN, push_main, False, "input is empty")

release("1.0.2", original.replace(b"pending,41,Version 1", b"pending,,Version 1", 1))
case("T02b", "Missing value (synthetic)", "Blank duration_seconds is rejected, not filled in",
     MAIN, push_main, False, "missing value for duration_seconds")

release("1.0.3", original.replace(b"pending,41,Version 1", b"pending,-5,Version 1", 1))
case("T03", "Constraint violation", "duration_seconds = -5 is rejected",
     MAIN, push_main, False, "whole number of seconds")

git(work, "switch", "-C", "main", "origin/main")
git(work, "commit", "--allow-empty", "-m", "direct change")
case("T04", "Direct push to main", "Commit that skips the release branch is rejected",
     MAIN, push_main, False, "direct push to main is blocked")
git(work, "switch", "-C", "main", "origin/main~1")
case("T05", "Force push to main", "History rewrite is rejected",
     MAIN, ["push", "--force", "origin", "main"], False, "force push")
case("T06", "Delete main", "Deletion is rejected",
     MAIN, ["push", "origin", ":main"], False, "cannot be deleted")
git(work, "tag", "-f", "-a", "v1.0.0", "-m", "moved", "origin/develop")
case("T07", "Move release tag", "Existing tag v1.0.0 cannot be moved",
     "refs/tags/v1.0.0", ["push", "--force", "origin", "v1.0.0"], False, "cannot be moved")

with open(ROOT / "output" / "validation-results.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
    w.writerows(results)
graph = git(origin, "log", "--graph", "--oneline", "--decorate", "--all").stdout
(ROOT / "evidence" / "branch-history.txt").write_text(graph, encoding="utf-8")
git(origin, "bundle", "create", str(ROOT / "output" / "sandbox-history.bundle"), "--all")
for r in results:
    print(r[0], r[4], r[3])
sys.exit(0 if all(r[4] == "PASS" for r in results) else 1)
