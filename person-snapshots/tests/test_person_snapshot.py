"""Tests for the "Person snapshot" blueprint and the package it relies on."""

from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

from pytest_homeassistant_custom_component.ignore_uncaught_exceptions import (
    IGNORE_UNCAUGHT_EXCEPTIONS,
)

from conftest import settle, wait_for

# Alerting a phone that is gone fails on purpose in these tests.
IGNORE_UNCAUGHT_EXCEPTIONS += [
    (__name__, "test_removed_phone_does_not_stop_the_others"),
    (__name__, "test_deleted_phone_does_not_stop_the_others"),
]

SENSOR = "binary_sensor.front_person"
ALARM = "alarm_control_panel.alarmo"


async def add_camera(home, name="Front Door", placement="outdoor", **extra):
    first = name.split()[0]
    sensor = f"binary_sensor.{first.lower()}_person"
    home.hass.states.async_set(sensor, "off")
    await home.automation(
        "person_snapshot.yaml",
        first.lower(),
        {
            "person_sensor": sensor,
            "camera_entity": f"camera.{first.lower()}",
            "camera_name": name,
            "placement": placement,
            "alarm": ALARM,
            "phones": list(home.phones.values()),
            **extra,
        },
    )


async def person(home, sensor=SENSOR):
    home.hass.states.async_set(sensor, "off")
    await settle(0.05)
    home.hass.states.async_set(sensor, "on")


async def alerts(home, count=1, phone="Phone Two"):
    await wait_for(lambda: len(home.calls[phone]) >= count)
    return home.calls[phone]


async def test_person_saves_picture_and_alerts_every_phone(home):
    await add_camera(home)
    await person(home)
    call = (await alerts(home))[0]
    (picture,) = home.pictures("front_door")
    assert picture.read_bytes() == b"picture"
    assert home.latest("front_door").read_bytes() == b"picture"
    assert len(home.calls["Phone One"]) == 1
    assert "Front Door" in call.data["title"]
    assert dt_util.now().strftime("%H:") in call.data["message"]
    data = call.data["data"]
    assert data["image"] == f"/media/local/person_snapshots/front_door/{picture.name}"
    assert data["url"] == data["clickAction"] == "/person-snapshots/cameras"


async def test_picture_link_uses_the_chosen_media_folder(home):
    """A custom media_dirs setting replaces the default folder name, "local"."""
    await add_camera(home, media_folder="media")
    await person(home)
    call = (await alerts(home))[0]
    (picture,) = home.pictures("front_door")
    image = call.data["data"]["image"]
    assert image == f"/media/media/person_snapshots/front_door/{picture.name}"


async def test_one_picture_per_minute(home):
    await add_camera(home)
    await person(home)
    await alerts(home)
    await settle()
    async_fire_time_changed(home.hass, dt_util.utcnow() + timedelta(seconds=55))
    await person(home)
    await settle()
    assert len(home.calls["Phone Two"]) == 1
    async_fire_time_changed(home.hass, dt_util.utcnow() + timedelta(seconds=61))
    await settle()
    await person(home)
    assert len(await alerts(home, 2)) == 2


@pytest.mark.parametrize(
    ("state", "arm_mode", "expected"),
    [
        ("armed_away", "armed_away", True),
        ("pending", "armed_away", True),
        ("triggered", "armed_away", True),
        ("disarmed", None, False),
        ("arming", "armed_away", False),
        ("armed_home", "armed_home", False),
        ("armed_night", "armed_night", False),
        ("triggered", "armed_night", False),
        ("pending", "armed_home", False),
        ("unavailable", None, False),
    ],
)
async def test_indoor_camera_only_while_armed_away(home, state, arm_mode, expected):
    home.hass.states.async_set(ALARM, state, {"arm_mode": arm_mode})
    await add_camera(home, placement="indoor")
    await person(home)
    if expected:
        await alerts(home)
    else:
        await settle()
        assert not home.pictures("front_door")
        assert not home.calls["Phone Two"]


async def test_outdoor_camera_ignores_alarm(home):
    home.hass.states.async_set(ALARM, "disarmed")
    await add_camera(home)
    await person(home)
    await alerts(home)


async def test_camera_reconnecting_is_not_a_person(home):
    await add_camera(home)
    home.hass.states.async_set(SENSOR, "unavailable")
    await settle()
    home.hass.states.async_set(SENSOR, "on")
    await settle()
    assert not home.calls["Phone Two"]


async def test_first_person_after_restart_is_not_missed(home):
    """Tapo person sensors stay "unknown" after a restart until they first see someone."""
    await add_camera(home)
    home.hass.states.async_set(SENSOR, "unavailable")
    await settle(0.05)
    home.hass.states.async_set(SENSOR, "unknown")
    await settle(0.05)
    home.hass.states.async_set(SENSOR, "on")
    await alerts(home)


@pytest.mark.parametrize("result", [None, HomeAssistantError("offline"), TimeoutError()])
async def test_failed_picture_still_sends_text_alert(home, result):
    await add_camera(home)
    home.latest("front_door").parent.mkdir(parents=True)
    home.latest("front_door").write_bytes(b"old")
    home.cameras["Front"].picture = result
    await person(home)
    call = (await alerts(home))[0]
    assert "Front Door" in call.data["title"]
    assert "picture" in call.data["message"].lower()
    assert "image" not in call.data["data"]
    assert call.data["data"]["url"] == "/person-snapshots/cameras"
    assert home.latest("front_door").read_bytes() == b"old"
    assert not home.saved


async def test_one_unreachable_phone_does_not_stop_the_others(home):
    async_mock_service(
        home.hass, "notify", "mobile_app_phone_one", raise_exception=HomeAssistantError("gone")
    )
    await add_camera(home)
    await person(home)
    await alerts(home)


async def test_removed_phone_does_not_stop_the_others(home):
    home.hass.services.async_remove("notify", "mobile_app_phone_one")
    await add_camera(home)
    await person(home)
    await alerts(home)


async def test_deleted_phone_does_not_stop_the_others(home):
    dr.async_get(home.hass).async_remove_device(home.phones["Phone One"])
    await add_camera(home)
    await person(home)
    await alerts(home)


async def test_run_by_hand(home):
    await add_camera(home, placement="indoor")
    await home.hass.services.async_call(
        "automation", "trigger", {"entity_id": "automation.front", "skip_condition": True}
    )
    await alerts(home)
    assert home.latest("front_door").exists()


async def test_last_seen_time_is_kept_for_each_camera(home):
    await add_camera(home)
    await add_camera(home, "Drive Way")
    await person(home)
    await alerts(home, 1)
    await person(home, "binary_sensor.drive_person")
    await alerts(home, 2)
    await settle()
    times = home.hass.states.get("sensor.person_snapshots_last_picture").attributes["times"]
    assert set(times) == {"front_door", "drive_way"}
    assert all(dt_util.parse_datetime(value).tzinfo for value in times.values())


async def test_storage_sensor(home):
    state = home.hass.states.get("sensor.person_snapshots_storage_used")
    assert 0 <= int(state.state) <= 100
    assert state.attributes["unit_of_measurement"] == "%"
