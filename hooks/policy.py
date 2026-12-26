"""Server-side pre-receive policy. Runs inside the bare 'origin' repository."""
import os, re, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validate import validate  # server's own copy, so a pushed branch cannot weaken it

DATA = "data/pipeline-runs.csv"

def git(*args):
    return subprocess.run(["git", *args], capture_output=True)

def out(*args):
    return git(*args).stdout.decode().strip()

def check(old, new, ref):
    create, delete = set(old) == {"0"}, set(new) == {"0"}
    if ref.startswith("refs/tags/v"):
        if not create:
            return "release tags cannot be moved or deleted"
        if git("merge-base", "--is-ancestor", new + "^{commit}", "refs/heads/main").returncode:
            return "release tags must point to a commit already on main"
        return None
    if ref not in ("refs/heads/main", "refs/heads/develop"):
        return None
    if delete:
        return "protected branch cannot be deleted"
    if create:
        return None if ref == "refs/heads/develop" else "main cannot be re-created"
    if git("merge-base", "--is-ancestor", old, new).returncode:
        return "force push (history rewrite) is not allowed"
    if ref == "refs/heads/develop":
        return None
    parents = out("rev-list", "--parents", "-n", "1", new).split()[1:]
    if len(parents) != 2 or parents[0] != old:
        return "direct push to main is blocked; merge a release/* or hotfix/* branch with --no-ff"
    source = out("for-each-ref", "--points-at", parents[1], "--format=%(refname)", "refs/heads/")
    if not re.search(r"^refs/heads/(release|hotfix)/\d+\.\d+\.\d+$", source, re.M):
        return "merged commit is not the tip of a pushed release/X.Y.Z or hotfix/X.Y.Z branch"
    if git("merge-base", "--is-ancestor", old, parents[1]).returncode:
        return "release branch is behind main; update it first"
    if out("rev-parse", new + "^{tree}") != out("rev-parse", parents[1] + "^{tree}"):
        return "merge commit contains changes that are not on the release branch"
    blob = git("show", f"{new}:{DATA}")
    if blob.returncode:
        return f"required input {DATA} is missing"
    try:
        _, errors = validate(blob.stdout.decode("utf-8"))
    except UnicodeDecodeError:
        errors = ["input is not valid UTF-8"]
    if errors:
        return "data validation failed: " + "; ".join(errors[:5])
    return None

failed = False
for line in sys.stdin:
    old, new, ref = line.split()
    reason = check(old, new, ref)
    if reason:
        print(f"POLICY REJECTED {ref}: {reason}", file=sys.stderr)
        failed = True
sys.exit(1 if failed else 0)
