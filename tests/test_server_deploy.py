"""Run the commit steps of server-deploy.yml, and scripts/deploy, against a git repository."""

import json
import os
import subprocess
from types import SimpleNamespace

import pytest

from steps import ROOT, install, run_step, step

CHECK = step("server-deploy.yml", "deploy", "Check the commit")
MOVE_FORWARD = step("server-deploy.yml", "deploy", "Move forward to main's newest cleared commit")

# Keeps the developer's git config, like signing or template hooks, out.
GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

# Answers each commit's runs and jobs from $FAKE/jobs.json, one run per
# commit with the commit as its id, and fails for the commits in "broken".
FAKE_GH = """import json, os, re, subprocess, sys
from pathlib import Path

state = json.loads((Path(os.environ["FAKE"]) / "jobs.json").read_text())
args = sys.argv[1:]
jq = args[args.index("--jq") + 1]
path = next(arg for arg in args if arg.startswith("repos/"))
commit = re.search(r"head_sha=(\\w+)|runs/(\\w+)/jobs", path)
commit = commit[1] or commit[2]
if commit in state["broken"]:
    sys.exit(1)
if "head_sha=" in path:
    response = {"workflow_runs": [{"id": commit}] if commit in state["jobs"] else []}
else:
    response = {"jobs": [{"name": name, "conclusion": conclusion} for name, conclusion in state["jobs"][commit]]}
subprocess.run(["jq", "-rc", jq], input=json.dumps(response), text=True, check=True)
"""

# Runs its arguments after the lock file, like flock does.
FAKE_FLOCK = """import os, sys
os.execvp(sys.argv[2], sys.argv[2:])
"""

# Logs its arguments to $FAKE/make.
FAKE_MAKE = """import os, sys
from pathlib import Path
with open(Path(os.environ["FAKE"]) / "make", "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\\n")
"""


def git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, env={**os.environ, **GIT_ENV}, check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(repo, message):
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path):
    """A repository whose main has commits c0 to c3, and a side commit off main."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "test")
    commits = {f"c{i}": commit(repo, f"c{i}") for i in range(4)}
    git(repo, "update-ref", "refs/remotes/origin/main", "main")
    git(repo, "checkout", "-q", "-b", "side", commits["c0"])
    commits["side"] = commit(repo, "side")
    git(repo, "checkout", "-q", "main")
    return SimpleNamespace(path=repo, commits=commits)


def sha_env(repo):
    """Return the last SHA the step set in $GITHUB_ENV."""
    lines = (repo.path.parent / "env").read_text().splitlines()
    return next((line.removeprefix("SHA=") for line in reversed(lines) if line.startswith("SHA=")), None)


def check(repo, given):
    env = repo.path.parent / "env"
    env.write_text("")
    result = run_step(CHECK, repo.path, GIVEN=given, GITHUB_ENV=str(env), **GIT_ENV)
    return result.returncode, sha_env(repo)


def test_check_resolves_a_commit_on_main(repo):
    assert check(repo, repo.commits["c1"][:12]) == (0, repo.commits["c1"])


@pytest.mark.parametrize(
    "given",
    [
        pytest.param("HEAD", id="ref"),
        pytest.param("deadbeef", id="not a commit"),
        pytest.param("side", id="not on main"),
    ],
)
def test_check_rejects(repo, given):
    status, sha = check(repo, repo.commits.get(given, given))
    assert status != 0
    assert sha is None


def move_forward(repo, run, jobs, broken=()):
    """Run the step from the run's commit, with each commit's deploy jobs."""
    fake = repo.path.parent
    install(fake, "gh", FAKE_GH)
    state = {
        "jobs": {repo.commits[name]: commit_jobs for name, commit_jobs in jobs.items()},
        "broken": [repo.commits[name] for name in broken],
    }
    (fake / "jobs.json").write_text(json.dumps(state))
    (fake / "env").write_text("")
    result = run_step(
        MOVE_FORWARD,
        repo.path,
        PATH=f"{fake / 'bin'}:{os.environ['PATH']}",
        FAKE=str(fake),
        GITHUB_ENV=str(fake / "env"),
        GITHUB_SHA=repo.commits[run],
        GITHUB_REPOSITORY="taradix/x",
        HOST="bender",
        **GIT_ENV,
    )
    assert result.returncode == 0, result.stderr
    names = {sha: name for name, sha in repo.commits.items()}
    return names[sha_env(repo)]


BENDER = "server-deploy (bender) / deploy"
MORBO = "server-deploy (morbo) / deploy"


def test_deploys_the_run_on_mains_newest_commit(repo):
    assert move_forward(repo, "c3", {}) == "c3"


@pytest.mark.parametrize("conclusion", ["success", None, "cancelled"])
def test_moves_forward_to_a_newer_commit_whose_deploy_job_exists(repo, conclusion):
    assert move_forward(repo, "c1", {"c3": [(BENDER, conclusion), (MORBO, "success")]}) == "c3"


def test_moves_forward_to_a_single_host_deploy(repo):
    assert move_forward(repo, "c1", {"c3": [("server-deploy / deploy", "success")]}) == "c3"


def test_moves_forward_to_the_newest_cleared_commit(repo):
    cleared = [(BENDER, "success")]
    assert move_forward(repo, "c1", {"c2": cleared, "c3": cleared}) == "c3"


@pytest.mark.parametrize(
    "jobs",
    [
        pytest.param([], id="no deploy job yet"),
        pytest.param([("test / pytest", "success")], id="no deploy job"),
        pytest.param([(BENDER, "skipped")], id="skipped"),
        pytest.param([(BENDER, "success"), (MORBO, "failure")], id="failed on another host"),
        pytest.param([("server-deploy (bender-2) / deploy", "success")], id="only a host named alike"),
    ],
)
def test_skips_a_newer_commit_not_cleared_for_the_host(repo, jobs):
    cleared = [(BENDER, "success")]
    assert move_forward(repo, "c1", {"c2": cleared, "c3": jobs}) == "c2"


def test_deploys_the_runs_commit_when_jobs_cant_be_listed(repo):
    assert move_forward(repo, "c1", {"c2": [(BENDER, "success")]}, broken=["c3"]) == "c1"


def deploy(repo, tmp_path, command):
    """Run scripts/deploy in a clone of the repo, and return its status, HEAD and make calls."""
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(repo.path), str(clone))
    install(tmp_path, "flock", FAKE_FLOCK)
    install(tmp_path, "make", FAKE_MAKE)
    (tmp_path / "make").write_text("")
    result = subprocess.run(
        [ROOT / "scripts" / "deploy", clone],
        env={
            **os.environ,
            **GIT_ENV,
            "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
            "FAKE": str(tmp_path),
            "SSH_ORIGINAL_COMMAND": command,
        },
        capture_output=True,
        text=True,
    )
    return result.returncode, git(clone, "rev-parse", "HEAD"), (tmp_path / "make").read_text().splitlines()


def test_deploy_checks_out_the_commit_and_runs_make_deploy(repo, tmp_path):
    sha = repo.commits["c1"]
    assert deploy(repo, tmp_path, f" {sha}\n") == (0, sha, ["deploy"])


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("", id="empty"),
        pytest.param("{c1:.12}", id="abbreviated"),
        pytest.param("{c1}0", id="long"),
        pytest.param("A" * 40, id="uppercase"),
        pytest.param("main" + "~0" * 18, id="revision"),
        pytest.param("a" * 39 + ";", id="metacharacter"),
    ],
)
def test_deploy_rejects(repo, tmp_path, command):
    status, _, make = deploy(repo, tmp_path, command.format(**repo.commits))
    assert status != 0
    assert make == []
