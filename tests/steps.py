"""Load the shell steps of the workflows, and run them like GitHub Actions."""

import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]

# Actions runs bash without pipefail, unless the step or workflow sets shell: bash.
SHELLS = {
    None: ["bash", "-e", "-c"],
    "bash": ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c"],
}


def load(workflow):
    return yaml.safe_load((ROOT / ".github" / "workflows" / workflow).read_text())


def find(workflow, job, name):
    """Return the named step."""
    return next(step for step in load(workflow)["jobs"][job]["steps"] if step.get("name") == name)


def step(workflow, job, name):
    """Return the script and shell of the named step."""
    default = load(workflow).get("defaults", {}).get("run", {}).get("shell")
    found = find(workflow, job, name)
    return found["run"], found.get("shell", default)


def action_step(action, name):
    """Return the script and shell of the named step of a composite action."""
    found = next(step for step in yaml.safe_load((ROOT / "actions" / action / "action.yml").read_text())["runs"]["steps"] if step.get("name") == name)
    return found["run"], found.get("shell")


def run_step(step, cwd, **env):
    script, shell = step
    return subprocess.run(
        [*SHELLS[shell], script],
        cwd=cwd,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
    )


def install(directory, name, source):
    """Write an executable Python script to directory/bin, and return that bin."""
    path = directory / "bin" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"#!{sys.executable}\n{source}")
    path.chmod(0o755)
    return path.parent
