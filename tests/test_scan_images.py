"""Run the scan step of actions/scan-images in Actions' shell."""

import json
import os

import pytest

from steps import action_step, install, run_step

SCAN = action_step("scan-images", "Scan images")

COMPOSE = {
    "services": {
        "api": {"image": "ghcr.io/taradix/x-api:sha", "build": {"context": "api"}},
        "worker": {"image": "ghcr.io/taradix/x-api:sha", "build": {"context": "api"}},
        "web": {"image": "ghcr.io/taradix/x-web:sha", "build": {"context": "web"}},
        "db": {"image": "postgres:18"},
    }
}

# Answers compose config from $FAKE/compose.json, failing without it, finds
# the images listed in $FAKE/local in the runner's Docker, and logs each run's
# arguments to $FAKE/runs, failing for the images listed in $FAKE/vulnerable.
FAKE_DOCKER = """import json, os, sys
from pathlib import Path

fake = Path(os.environ["FAKE"])
args = sys.argv[1:]
def listed(name):
    path = fake / name
    return path.read_text().split() if path.exists() else []
if args[:2] == ["compose", "config"]:
    path = fake / "compose.json"
    if not path.exists():
        sys.exit("no compose.yml")
    print(path.read_text())
elif args[:2] == ["image", "inspect"]:
    sys.exit(0 if args[2] in listed("local") else 1)
elif args[:2] == ["buildx", "imagetools"]:
    print((fake / "index.json").read_text())
elif args[0] == "run":
    with open(fake / "runs", "a") as runs:
        runs.write(json.dumps(args[1:]) + "\\n")
    sys.exit(1 if args[-1] in listed("vulnerable") else 0)
"""


@pytest.fixture
def fake(tmp_path):
    install(tmp_path, "docker", FAKE_DOCKER)
    (tmp_path / "compose.json").write_text(json.dumps(COMPOSE))
    (tmp_path / "local").write_text("ghcr.io/taradix/x-api:sha ghcr.io/taradix/x-web:sha")
    return tmp_path


def scan(directory):
    return run_step(
        SCAN,
        directory,
        PATH=f"{directory / 'bin'}:{os.environ['PATH']}",
        FAKE=str(directory),
        IMAGE_TAG="sha",
        RUNNER_TEMP=str(directory),
    )


def runs(directory):
    path = directory / "runs"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def test_scans_each_built_image_once(fake):
    scan(fake)
    assert [args[-1] for args in runs(fake)] == ["ghcr.io/taradix/x-api:sha", "ghcr.io/taradix/x-web:sha"]


def test_passes_without_findings(fake):
    result = scan(fake)
    assert result.returncode == 0, result.stderr


def test_fails_on_a_finding(fake):
    (fake / "vulnerable").write_text("ghcr.io/taradix/x-api:sha")
    assert scan(fake).returncode != 0


def test_scans_the_other_images_after_a_finding(fake):
    (fake / "vulnerable").write_text("ghcr.io/taradix/x-api:sha")
    scan(fake)
    assert len(runs(fake)) == 2


def test_fails_when_the_images_cannot_be_listed(fake):
    (fake / "compose.json").unlink()
    assert scan(fake).returncode != 0


@pytest.mark.parametrize(
    "exceptions, expected",
    [
        pytest.param(True, ["--ignorefile", "/repo/.trivyignore.yaml"], id="exceptions"),
        pytest.param(False, [], id="no exceptions"),
    ],
)
def test_passes_the_repository_exceptions(fake, exceptions, expected):
    if exceptions:
        (fake / ".trivyignore.yaml").write_text("vulnerabilities: []\n")
    scan(fake)
    args = runs(fake)[0]
    assert args[args.index("/ignore.rego") + 1 : args.index("--ignore-unfixed")] == expected


def platform(manifest):
    return {"platform": {"os": manifest.split("/")[0], "architecture": manifest.split("/")[1]}}


@pytest.mark.parametrize(
    "index, expected",
    [
        pytest.param({"manifests": [platform("linux/arm64"), platform("unknown/unknown")]}, ["--platform", "linux/arm64"], id="arm64 only"),
        pytest.param({"manifests": [platform("linux/arm64"), platform("linux/amd64")]}, [], id="amd64 too"),
    ],
)
def test_scans_a_platform_a_pushed_image_has(fake, index, expected):
    (fake / "local").write_text("")
    (fake / "index.json").write_text(json.dumps(index))
    scan(fake)
    args = runs(fake)[0]
    assert args[args.index("HIGH,CRITICAL") + 1 : -1] == expected
