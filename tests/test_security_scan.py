"""Run the discovery and cleanup steps of security-scan.yml in Actions' shell."""

import json
import os
import shutil
import subprocess

import pytest

from steps import find, install, run_step, step

DISCOVER = step("security-scan.yml", "images", "List the images")
CLEANUP = step("security-scan.yml", "cleanup", "Delete the analyses of removed images")
SCAN = step("security-scan.yml", "trivy", "Scan the image")
UPLOAD_CATEGORY = find("security-scan.yml", "trivy", "Upload the findings")["with"]["category"]

VALID = 'services: {web: {image: "nginx:1.29"}}'
BUILT = 'services: {app: {image: "ghcr.io/taradix/x:main", build: .}, web: {image: "nginx:1.29"}}'
OVERRIDE = 'services: {db: {image: "postgres:18"}}'
INVALID = 'services: {web: {image: "nginx:1.29"}, ['

API = "https://api.github.com/repos/taradix/x/code-scanning/analyses"
FIRST_DELETE = "repos/taradix/x/code-scanning/analyses/2?confirm_delete=true"
NGINX = [{"name": "nginx", "ref": "nginx:1.29"}]

# Answers from $FAKE/state.json, logs the deleted paths to $FAKE/deleted,
# and applies --jq like gh does. Lists the analyses not deleted, unless
# sticky, and an analysis as deletable once the one it's after is deleted.
FAKE_GH = """import json, os, subprocess, sys
from pathlib import Path

fake = Path(os.environ["FAKE"])
state = json.loads((fake / "state.json").read_text())
args = sys.argv[1:]
jq = args[args.index("--jq") + 1] if "--jq" in args else "."
path = next(arg for arg in args if arg.startswith("repos/"))
deleted_ids = {int(line.split("?")[0].rsplit("/", 1)[1]) for line in (fake / "deleted").read_text().splitlines()}
if "DELETE" in args:
    with open(fake / "deleted", "a") as deleted:
        deleted.write(path + "\\n")
    response = {"confirm_delete_url": state["confirm"].get(path)}
elif "/git/ref/" in path:
    response = {"object": {"sha": state["head"]}}
else:
    response = [[
        {**a, "deletable": a["deletable"] or a.get("after") in deleted_ids}
        for a in state["analyses"] if state["sticky"] or a["id"] not in deleted_ids
    ]]
subprocess.run(["jq", "-r", jq], input=json.dumps(response), text=True, check=True)
"""

# Answers imagetools inspect with $FAKE/index.json, and logs the arguments of
# docker run to $FAKE/run.
FAKE_DOCKER = """import os, sys
from pathlib import Path

fake = Path(os.environ["FAKE"])
if sys.argv[1:3] == ["buildx", "imagetools"]:
    print((fake / "index.json").read_text())
elif sys.argv[1] == "run":
    (fake / "run").write_text("\\n".join(sys.argv[2:]))
"""

# Finds every image with imagetools inspect, and runs the real docker otherwise.
FAKE_INSPECT = """import os, sys

if sys.argv[1:3] != ["buildx", "imagetools"]:
    os.execv(os.environ["DOCKER"], ["docker", *sys.argv[1:]])
"""


def discover(directory, files, key="images", **env):
    """Run discovery over the files, and return its status and key outputs."""
    for name, content in files.items():
        (directory / name).write_text(content)
    output = directory / "output"
    output.touch()
    result = run_step(DISCOVER, directory, GITHUB_OUTPUT=str(output), OVERRIDES="compose.*.yml", **env)
    images = [
        json.loads(line.removeprefix(f"{key}="))
        for line in output.read_text().splitlines()
        if line.startswith(f"{key}=")
    ]
    return result.returncode, images


def analysis(number, category, ref="refs/heads/main", tool="Trivy", deletable=True, after=None):
    return {"id": number, "category": category, "ref": ref, "tool": {"name": tool}, "deletable": deletable, "after": after}


ANALYSES = [
    analysis(1, "security-scan/trivy/nginx"),
    analysis(2, "security-scan/trivy/redis/"),
    analysis(3, "trivy-redis"),
    analysis(4, "security-scan/trivy/redis", ref="refs/heads/other"),
    analysis(5, "security-scan/trivy/redis", tool="CodeQL"),
    analysis(6, "security-scan/trivy/old", deletable=False),
]


def needs(images, discovery="success", trivy="success", scan=None):
    scan = images if scan is None else scan
    return {
        "images": {"result": discovery, "outputs": {"images": json.dumps(images), "scan": json.dumps(scan)}},
        "trivy": {"result": trivy},
    }


@pytest.fixture
def fake(tmp_path):
    install(tmp_path, "gh", FAKE_GH)
    return tmp_path


def cleanup(fake, needs, head="sha", confirm=None, analyses=ANALYSES, sticky=False):
    """Run the cleanup, and return its status and the deleted analysis ids."""
    state = {"head": head, "analyses": analyses, "confirm": confirm or {}, "sticky": sticky}
    (fake / "state.json").write_text(json.dumps(state))
    deleted = fake / "deleted"
    deleted.write_text("")
    result = run_step(
        CLEANUP,
        fake,
        PATH=f"{fake / 'bin'}:{os.environ['PATH']}",
        FAKE=str(fake),
        GITHUB_REPOSITORY="taradix/x",
        GITHUB_REF="refs/heads/main",
        GITHUB_SHA="sha",
        NEEDS=json.dumps(needs),
    )
    ids = [int(line.split("?")[0].rsplit("/", 1)[1]) for line in deleted.read_text().splitlines()]
    return result.returncode, ids


def test_no_compose_file_finds_no_image(tmp_path):
    assert discover(tmp_path, {}) == (0, [[]])


def test_overrides_add_their_images(tmp_path):
    status, [images] = discover(tmp_path, {"compose.yml": VALID, "compose.host.yml": OVERRIDE})
    assert status == 0
    assert [image["ref"] for image in images] == ["nginx:1.29", "postgres:18"]


@pytest.mark.parametrize(
    "event, expected",
    [
        pytest.param("push", ["ghcr.io/taradix/x"], id="push"),
        pytest.param("schedule", ["ghcr.io/taradix/x", "nginx"], id="schedule"),
    ],
)
def test_pushes_scan_only_the_built_images(tmp_path, event, expected):
    install(tmp_path, "docker", FAKE_INSPECT)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "c"],
        cwd=tmp_path,
        check=True,
    )
    path = f"{tmp_path / 'bin'}:{os.environ['PATH']}"
    status, [scan] = discover(
        tmp_path, {"compose.yml": BUILT}, key="scan", PATH=path, DOCKER=shutil.which("docker"), GITHUB_EVENT_NAME=event
    )
    assert status == 0
    assert [image["name"] for image in scan] == expected


@pytest.mark.parametrize(
    "files",
    [
        pytest.param({"compose.yml": INVALID}, id="compose.yml"),
        pytest.param({"compose.yml": VALID, "compose.a.yml": OVERRIDE, "compose.b.yml": INVALID}, id="override"),
    ],
)
def test_invalid_compose_file_fails_without_images(tmp_path, files):
    status, images = discover(tmp_path, files)
    assert status != 0
    assert images == []


def test_deletes_only_its_obsolete_analyses_on_the_ref(fake):
    assert cleanup(fake, needs(NGINX)) == (0, [2])


UPLOADED = [analysis(1, UPLOAD_CATEGORY.replace("${{ matrix.image.name }}", "nginx"))]


def test_keeps_the_analysis_the_scan_uploads(fake):
    assert cleanup(fake, needs(NGINX), analyses=UPLOADED) == (0, [])


def test_deletes_the_analysis_the_scan_uploaded_once_its_image_is_gone(fake):
    assert cleanup(fake, needs([], trivy="skipped"), analyses=UPLOADED) == (0, [1])


def test_keeps_the_analyses_of_the_images_a_push_skipped(fake):
    assert cleanup(fake, needs(NGINX, trivy="skipped", scan=[])) == (0, [2])


def test_follows_the_confirmations(fake):
    confirm = {FIRST_DELETE: f"{API}/20?confirm_delete=true"}
    assert cleanup(fake, needs(NGINX), confirm=confirm) == (0, [2, 20])


def test_deletes_the_sets_left_after_a_set(fake):
    analyses = [analysis(2, "security-scan/trivy/redis"), analysis(7, "security-scan/trivy/redis", deletable=False, after=2)]
    assert cleanup(fake, needs(NGINX), analyses=analyses) == (0, [2, 7])


def test_fails_on_an_analysis_still_listed_after_its_deletion(fake):
    status, ids = cleanup(fake, needs(NGINX), sticky=True)
    assert status != 0
    assert ids == [2]


def test_deletes_all_its_analyses_once_no_image_is_left(fake):
    assert cleanup(fake, needs([], trivy="skipped")) == (0, [1, 2])


@pytest.mark.parametrize(
    "discovery, trivy",
    [
        pytest.param("failure", "skipped", id="discovery failure"),
        pytest.param("success", "failure", id="scan or upload failure"),
        pytest.param("success", "cancelled", id="cancellation"),
        pytest.param("success", "skipped", id="skipped scans of images"),
    ],
)
def test_keeps_the_analyses_unless_every_scan_succeeded(fake, discovery, trivy):
    assert cleanup(fake, needs(NGINX, discovery, trivy)) == (0, [])


def test_keeps_the_analyses_once_the_branch_moved_on(fake):
    assert cleanup(fake, needs(NGINX), head="newer") == (0, [])


def test_fails_on_a_confirmation_outside_the_analyses(fake):
    confirm = {FIRST_DELETE: "https://example.com/repos/taradix/x/code-scanning/analyses/20"}
    status, ids = cleanup(fake, needs(NGINX), confirm=confirm)
    assert status != 0
    assert ids == [2]


def platform(manifest):
    return {"platform": {"os": manifest.split("/")[0], "architecture": manifest.split("/")[1]}}


@pytest.mark.parametrize(
    "index, expected",
    [
        pytest.param({"manifests": [platform("linux/arm64"), platform("unknown/unknown")]}, ["--platform", "linux/arm64"], id="arm64 only"),
        pytest.param({"manifests": [platform("linux/arm64"), platform("linux/amd64")]}, [], id="amd64 too"),
        pytest.param({"layers": []}, [], id="single manifest"),
    ],
)
def test_scans_a_platform_the_image_has(tmp_path, index, expected):
    install(tmp_path, "docker", FAKE_DOCKER)
    (tmp_path / "index.json").write_text(json.dumps(index))
    result = run_step(SCAN, tmp_path, PATH=f"{tmp_path / 'bin'}:{os.environ['PATH']}", FAKE=str(tmp_path), REF="ghcr.io/taradix/x:sha")
    assert result.returncode == 0, result.stderr
    args = (tmp_path / "run").read_text().splitlines()
    assert args[args.index("HIGH,CRITICAL") + 1 : -1] == expected
