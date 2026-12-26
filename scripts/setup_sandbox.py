#!/usr/bin/env python3
"""Create a local 'server' (origin.git) and a developer clone with protection installed."""
import os, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="Practice Intern", GIT_AUTHOR_EMAIL="intern@example.invalid",
           GIT_COMMITTER_NAME="Practice Intern", GIT_COMMITTER_EMAIL="intern@example.invalid")

def git(cwd, *args, check=True):
    p = subprocess.run(["git", *args], cwd=cwd, env=ENV, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if check and p.returncode:
        raise SystemExit(f"git {' '.join(args)} failed:\n{p.stdout}")
    return p

def setup(target):
    target = Path(target).resolve()
    if target.exists():
        raise SystemExit(f"{target} already exists; choose a new folder")
    target.mkdir(parents=True)
    origin, work = target / "origin.git", target / "work"
    git(target, "init", "--bare", "-b", "main", str(origin))
    git(target, "clone", str(origin), str(work))
    git(work, "symbolic-ref", "HEAD", "refs/heads/main")
    (work / "data").mkdir()
    shutil.copyfile(ROOT / "input" / "practice-data.csv", work / "data" / "pipeline-runs.csv")
    (work / ".gitattributes").write_text("*.csv -text\n")
    git(work, "add", ".")
    git(work, "commit", "-m", "chore: initial baseline")
    git(work, "push", "origin", "main")          # one-time bootstrap, before protection
    git(work, "switch", "-c", "develop")
    git(work, "push", "-u", "origin", "develop")
    hooks = origin / "hooks"
    shutil.copy(ROOT / "hooks" / "policy.py", hooks / "policy.py")
    shutil.copy(ROOT / "scripts" / "validate.py", hooks / "validate.py")
    wrapper = hooks / "pre-receive"
    py = Path(sys.executable).as_posix()
    wrapper.write_text(f'#!/bin/sh\nexec "{py}" "$(dirname "$0")/policy.py"\n', newline="\n")
    wrapper.chmod(0o755)
    return origin, work

if __name__ == "__main__":
    origin, work = setup(sys.argv[1] if len(sys.argv) > 1 else "sandbox")
    print(f"Protected server: {origin}\nDeveloper clone:  {work}")
