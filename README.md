# Set up repository workflow (practice project, synthetic data)

## Status of the evidence
All 8 cases passed with real `git push` against the server-side hook
(Windows, Git 2.54.0, Python 3.13.14). See `output/validation-results.csv` and `evidence/`.
To reproduce: `python scripts/run_tests.py`

## Workflow
![Branch workflow](docs/workflow.png)

| Branch | From | Merges into | Rule |
|---|---|---|---|
| `feature/*` | develop | develop | free to change |
| `develop` | main | release/* | no force push or deletion |
| `release/X.Y.Z` | develop | main | only route for planned releases |
| `hotfix/X.Y.Z` | main | main | urgent fixes |
| `main` | - | - | protected |

After every release or hotfix, merge `main` back into `develop`; otherwise the next release is
rejected as "behind main".

## Protected release path
A server-side `pre-receive` hook accepts an update to `main` only if:
1. it is a two-parent (`--no-ff`) merge on top of the current `main`;
2. the merged commit is the tip of a pushed `release/X.Y.Z` or `hotfix/X.Y.Z` branch;
3. that branch already contains `main`, and the merge adds no extra changes;
4. `data/pipeline-runs.csv` in the result passes validation.

`main` cannot be deleted or force pushed. `v*` tags must point to commits on `main` and cannot be
moved or deleted. The hook uses the server's copy of the validator.

## Original to output
![Data flow](docs/data-flow.png)

The working copy `data/pipeline-runs.csv` is byte-identical to the original: **no values changed**.
`input/mock-input.json` holds the same 24 records as the CSV (compared during the build) and is not
otherwise used. Bad data for tests is synthetic, created only in a temporary sandbox.

## Input assumptions
The data dictionary gives names and examples, not full rules. These rules are **my assumptions**:

| Field | Rule |
|---|---|
| run_id | `RUN-` plus 4 digits, unique |
| stage | received, processing, shipped, complete |
| status | open, pending, closed |
| duration_seconds | whole number of seconds, 0 or more |
| version | `Version N` (a data value, unrelated to release tags) |

Header order is fixed, at least one record is required, and missing values are rejected, never filled.

## Setup and reproduction
Needs Git 2.28+ and Python 3.8+. No packages. Built on Linux (Git 2.43, Python 3.12);
Windows with Git Bash has not been tested. Run from the project folder.

    python scripts/validate.py              # check the working data
    python scripts/run_tests.py             # all cases, real pushes
    python scripts/setup_sandbox.py sandbox # sandbox to try by hand

Manual release, inside `sandbox/work`:

    git switch -c release/1.0.0 develop
    git commit --allow-empty -m "release 1.0.0"
    git push origin release/1.0.0
    git switch main
    git merge --no-ff release/1.0.0
    git push origin main
    git tag -a v1.0.0 -m "release 1.0.0"
    git push origin v1.0.0
    git switch develop
    git merge --ff-only main
    git push origin develop

## Files
`input/` originals, `data/` working copy, `hooks/` and `scripts/` code, `docs/` diagrams,
`output/` results table, validation report and a history bundle
(`git clone output/sandbox-history.bundle history`), `evidence/` one log per test.

## Decisions and limitations
- A local bare repository follows the brief's sandbox rule; no real accounts are used.
- No pull requests, reviewer approval or user roles: one person can author and release.
- Anyone with file access to `origin.git` can remove the hook.
- `feature/*` and `hotfix/*` paths are documented but have no separate test case.
- On GitHub, branch protection or rulesets would replace the hook; that was not set up or tested.
