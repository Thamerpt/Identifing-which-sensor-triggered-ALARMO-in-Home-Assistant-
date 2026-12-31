"""Tests for the "Person snapshots housekeeping" blueprint."""

import os
import time
from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from conftest import settle, wait_for

STORAGE = "sensor.person_snapshots_storage_used"


@pytest.fixture
def tools(tmp_path, monkeypatch):
    """Put stand-ins for system tools first in the search path."""
    folder = tmp_path / "bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", f"{folder}:{os.environ['PATH']}")

    def add(name, body):
        (folder / name).write_text(f"#!/bin/sh\n{body}\n")
        (folder / name).chmod(0o755)

    return add


def disk(tools, percent):
    tools("df", f"echo header; echo '/dev/sda1 100 1 1 {percent}% /media'")


async def add_housekeeping(home, **extra):
    await home.automation(
        "housekeeping.yaml", "housekeeping", {"phones": list(home.phones.values()), **extra}
    )


def old_picture(home, age_days):
    path = home.media / "front_door" / f"{age_days}.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"old")
    stamp = time.time() - age_days * 86400
    os.utime(path, (stamp, stamp))
    return path


async def reach_half_past_three(home):
    at = dt_util.now().replace(hour=3, minute=30, second=0, microsecond=0) + timedelta(days=1)
    async_fire_time_changed(home.hass, at + timedelta(seconds=1))


async def test_daily_cleanup_uses_seven_days_and_stays_quiet(home, tools):
    disk(tools, 50)
    await add_housekeeping(home)
    expired, kept = old_picture(home, 8), old_picture(home, 6)
    await reach_half_past_three(home)
    await wait_for(lambda: not expired.exists())
    await settle()
    assert kept.exists()
    assert not home.calls["Phone One"]


async def test_days_to_keep_can_be_changed(home, tools):
    disk(tools, 50)
    await add_housekeeping(home, days_to_keep=3)
    expired = old_picture(home, 4)
    await reach_half_past_three(home)
    await wait_for(lambda: not expired.exists())


async def test_filling_up_cleans_first_then_warns(home, tools):
    disk(tools, 95)
    await add_housekeeping(home)
    expired = old_picture(home, 8)
    home.hass.states.async_set(STORAGE, "50")
    await settle(0.05)
    home.hass.states.async_set(STORAGE, "95")
    await wait_for(lambda: home.calls["Phone Two"])
    assert not expired.exists()
    assert len(home.calls["Phone One"]) == 1
    assert "95%" in home.calls["Phone One"][0].data["message"]


async def test_no_warning_when_cleanup_freed_enough(home, tools):
    disk(tools, 80)
    await add_housekeeping(home)
    expired = old_picture(home, 8)
    home.hass.states.async_set(STORAGE, "50")
    await settle(0.05)
    home.hass.states.async_set(STORAGE, "95")
    await wait_for(lambda: not expired.exists())
    await settle()
    assert home.hass.states.get(STORAGE).state == "80"
    assert not home.calls["Phone One"]


async def test_failed_cleanup_is_reported(home, tools):
    disk(tools, 50)
    await add_housekeeping(home)
    old_picture(home, 8)
    tools("find", "exit 1")
    await reach_half_past_three(home)
    await wait_for(lambda: home.calls["Phone Two"])
    message = home.calls["Phone Two"][0].data["message"]
    assert "not deleted" in message
    assert "%" not in message
