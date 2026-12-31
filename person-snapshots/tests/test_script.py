"""Tests for person_snapshots.sh, run under every shell available."""

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT_DIR = Path(__file__).parents[1] / "config" / "person_snapshots"
SCRIPT = SCRIPT_DIR / "person_snapshots.sh"
PLACEHOLDER = SCRIPT_DIR / "no_recent_picture.jpg"
DAY = 86400

# Home Assistant OS runs the script with BusyBox.
SHELLS = [["sh"]] + ([["busybox", "sh"]] if shutil.which("busybox") else [])


@pytest.fixture(params=SHELLS, ids=" ".join)
def run(request, tmp_path):
    root = tmp_path / "person_snapshots"

    def _run(*args):
        return subprocess.run(
            [*request.param, str(SCRIPT), *args],
            env={**os.environ, "PERSON_SNAPSHOTS_DIR": str(root)},
            capture_output=True,
            text=True,
            check=False,
        )

    _run.root = root
    return _run


def picture(path: Path, content: bytes = b"new", age_days: float = 0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    stamp = time.time() - age_days * DAY
    os.utime(path, (stamp, stamp))
    return path


def latest(run, camera="front_door") -> Path:
    return run.root / "latest" / f"{camera}_last_person.jpg"


def test_publish_copies_picture_to_latest(run):
    picture(run.root / "front_door" / "a.jpg", b"new")
    assert run("publish", "front_door", "a.jpg").returncode == 0
    assert latest(run).read_bytes() == b"new"
    assert [p.name for p in latest(run).parent.iterdir()] == [latest(run).name]


@pytest.mark.parametrize("content", [None, b""], ids=["missing", "empty"])
def test_publish_without_picture_fails_and_keeps_old_latest(run, content):
    picture(latest(run), b"old")
    if content is not None:
        picture(run.root / "front_door" / "a.jpg", content)
    assert run("publish", "front_door", "a.jpg").returncode == 1
    assert latest(run).read_bytes() == b"old"


@pytest.mark.parametrize(
    "args",
    [("../x", "a.jpg"), ("front_door", "../a.jpg"), ("a/b", "a.jpg"), ("", "a.jpg"), ("latest", "a.jpg")],
)
def test_publish_rejects_unsafe_names(run, args):
    assert run("publish", *args).returncode == 2


def test_cleanup_deletes_only_expired_pictures(run):
    old = picture(run.root / "front_door" / "old.jpg", age_days=8)
    recent = picture(run.root / "front_door" / "recent.jpg", age_days=6)
    other = picture(run.root / "front_door" / "notes.txt", age_days=30)
    outside = picture(run.root.parent / "holiday" / "old.jpg", age_days=400)
    assert run("cleanup", "7").returncode == 0
    assert not old.exists()
    assert recent.exists() and other.exists() and outside.exists()


def test_cleanup_does_not_follow_links_out_of_the_folder(run):
    outside = picture(run.root.parent / "holiday" / "old.jpg", age_days=400)
    run.root.mkdir(parents=True, exist_ok=True)
    (run.root / "link").symlink_to(outside.parent)
    assert run("cleanup", "7").returncode == 0
    assert outside.exists()


def test_cleanup_replaces_expired_latest_with_placeholder(run):
    picture(latest(run), b"old", age_days=8)
    picture(latest(run, "driveway"), b"fresh", age_days=1)
    assert run("cleanup", "7").returncode == 0
    assert latest(run).read_bytes() == PLACEHOLDER.read_bytes()
    assert latest(run, "driveway").read_bytes() == b"fresh"


@pytest.mark.parametrize("days", ["", "0", "-1", "abc", "366", "7 7", "007x"])
def test_cleanup_with_bad_days_deletes_nothing(run, days):
    old = picture(run.root / "front_door" / "old.jpg", age_days=400)
    assert run("cleanup", days).returncode == 2
    assert old.exists()


def test_cleanup_before_first_picture_is_fine(run):
    assert run("cleanup", "7").returncode == 0


def test_usage_prints_whole_percentage(run):
    result = run("usage")
    assert result.returncode == 0
    assert 0 <= int(result.stdout) <= 100


def test_unknown_command_fails(run):
    assert run("format").returncode == 2
