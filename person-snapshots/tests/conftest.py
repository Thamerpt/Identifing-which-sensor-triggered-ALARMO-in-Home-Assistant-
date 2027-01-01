"""Runs the real blueprints, package and script inside a test Home Assistant."""

import asyncio
import json
import shutil
from pathlib import Path

import pytest
from homeassistant.components.camera import Camera
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

CONFIG = Path(__file__).parents[1] / "config"
BLUEPRINTS = "blueprints/automation/person_snapshots"


class FakeCamera(Camera):
    """A camera whose picture, or failure, each test chooses."""

    def __init__(self, name):
        super().__init__()
        self._attr_name = name
        self.picture = b"picture"

    async def async_camera_image(self, width=None, height=None):
        if isinstance(self.picture, Exception):
            raise self.picture
        return self.picture


async def wait_for(condition, seconds=5):
    """The script runs as a real process, so wait for its result."""
    async with asyncio.timeout(seconds):
        while not condition():
            await asyncio.sleep(0.01)


async def settle(seconds=0.3):
    """Let everything that is going to happen, happen.

    Waiting for Home Assistant to be idle would hang: after a picture, the
    automation deliberately keeps running until the next one is allowed.
    """
    await asyncio.sleep(seconds)


class Home:
    def __init__(self, hass, media):
        self.hass = hass
        self.media = media
        self.cameras = {}
        self.phones = {}
        self.calls = {}
        self.saved = []
        self.configs = []

    def pictures(self, camera):
        return sorted((self.media / camera).glob("*.jpg"))

    def latest(self, camera):
        return self.media / "latest" / f"{camera}_last_person.jpg"

    async def automation(self, blueprint, alias, inputs):
        config = {
            "alias": alias,
            "use_blueprint": {"path": f"person_snapshots/{blueprint}", "input": inputs},
        }
        self.configs.append(config)
        path = Path(self.hass.config.path("configuration.yaml"))
        path.write_text(json.dumps({"automation": self.configs}))
        await self.hass.services.async_call("automation", "reload", blocking=True)
        await settle(0.05)
        state = self.hass.states.get(f"automation.{alias}")
        assert state and state.state == "on", "Home Assistant rejected the blueprint"

@pytest.fixture
async def home(hass, tmp_path, monkeypatch):
    media = tmp_path / "media" / "person_snapshots"
    config = tmp_path / "config"
    shutil.copytree(CONFIG, config)

    # Move the two fixed folders of a real installation into the temporary one.
    for path in [config / "packages/person_snapshots.yaml", *config.glob(f"{BLUEPRINTS}/*.yaml")]:
        text = path.read_text()
        path.write_text(
            text.replace("/config/", f"{config}/").replace(
                "/media/person_snapshots", str(media)
            )
        )
    monkeypatch.setenv("PERSON_SNAPSHOTS_DIR", str(media))
    hass.config.config_dir = str(config)
    hass.config.media_dirs = {"local": str(tmp_path / "media")}
    hass.config.allowlist_external_dirs = {str(tmp_path / "media")}
    media.parent.mkdir()

    package = load_yaml(str(config / "packages/person_snapshots.yaml"))
    for domain in package:
        assert await async_setup_component(hass, domain, package)

    home = Home(hass, media)

    for domain in ("homeassistant", "persistent_notification", "automation"):
        assert await async_setup_component(hass, domain, {})
    assert await async_setup_component(hass, "camera", {})
    for name in ("Front", "Drive"):
        home.cameras[name] = FakeCamera(name)
    await hass.data["camera"].async_add_entities(home.cameras.values())

    entry = MockConfigEntry(domain="mobile_app")
    entry.add_to_hass(hass)
    for name in ("Phone One", "Phone Two"):
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={("mobile_app", name)},
            name=name,
        )
        # Renaming a phone in Home Assistant must not break its alerts.
        dr.async_get(hass).async_update_device(device.id, name_by_user=f"My {name}")
        home.phones[name] = device.id
        service = f"mobile_app_{name.lower().replace(' ', '_')}"
        home.calls[name] = async_mock_service(hass, "notify", service)

    hass.bus.async_listen("person_snapshot_saved", lambda event: home.saved.append(event.data))
    await hass.async_block_till_done()
    yield home
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all", "stop_actions": True}, blocking=True
    )
