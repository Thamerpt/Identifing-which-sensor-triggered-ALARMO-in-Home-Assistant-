# Person Snapshots Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Save, show and safely expire a picture whenever a camera sees a person.

**Architecture:** One automation blueprint per camera calls `camera.snapshot`, then a shell
script that verifies the file and publishes it as the latest picture. A second blueprint
runs clean-up and the storage warning. A package wires the script into Home Assistant.

**Tech Stack:** Home Assistant YAML, POSIX `sh` (BusyBox), pytest with
`pytest-homeassistant-custom-component`.

**Spec:** `docs/superpowers/specs/2026-12-31-person-snapshots-design.md`

## Global Constraints

- Pictures live under `/media/person_snapshots`, never `/config/www`.
- Defaults: 60 seconds between pictures, 7 days kept, warning at 90% used.
- No entity names assumed, except the default `alarm_control_panel.alarmo`.
- Installable files live in `person-snapshots/config/`, mirroring `/config`.

## Review Focus

- Camera returns no image: text alert is sent, latest picture is unchanged. (Task 2)
- Break-in moves Alarmo to `pending`/`triggered`: indoor cameras still work. (Task 2)
- One phone is unreachable: the other phones still get the alert. (Task 2)
- Clean-up gets a bad day count (empty, 0, text): nothing is deleted. (Task 1)
- Clean-up fails: the homeowner is told. (Task 3)

---

### Task 1: Script

**Files:** Create `person-snapshots/config/person_snapshots/person_snapshots.sh`,
`no_recent_picture.jpg` beside it. Test `person-snapshots/tests/test_script.py`.

**Interfaces, produces:**
- `publish <camera_slug> <file_name>`: exit 0 and update
  `latest/<camera_slug>_last_person.jpg` if `<camera_slug>/<file_name>` is not empty, else exit 1.
- `cleanup <days>`: delete `<camera>/*.jpg` older than `<days>`; replace expired latest
  pictures with `no_recent_picture.jpg`. Exit 2 and delete nothing unless `<days>` is 1-365.
- `usage`: print the used percentage of the disk as a whole number.
- `PERSON_SNAPSHOTS_DIR` overrides `/media/person_snapshots` for tests.

- [x] Write tests: publish copies; publish of missing or empty file exits 1 and keeps the old
  latest; names containing `/` or `..` exit 2; cleanup removes an 8-day-old picture, keeps a
  6-day-old one and a non-jpg file; expired latest becomes the placeholder; each of
  `"" 0 -1 abc 366` exits 2 and deletes nothing; cleanup before the first picture exits 0;
  usage prints 0-100.
- [x] Run `pytest person-snapshots/tests/test_script.py`, expect failures; implement; expect pass
  under both `sh` and BusyBox. Commit.

### Task 2: Package and camera blueprint

**Files:** Create `config/packages/person_snapshots.yaml`,
`config/blueprints/automation/person_snapshots/person_snapshot.yaml`.
Test `tests/test_person_snapshot.py`.

**Interfaces, produces:**
- Actions `shell_command.person_snapshots_publish` (`camera`, `file`) and
  `shell_command.person_snapshots_cleanup` (`days`), both returning `returncode`.
- `sensor.person_snapshots_storage_used` (percent).
- Event `person_snapshot_saved` (`camera`, `name`, `file`), and
  `sensor.person_snapshots_last_picture` with attribute `times: {<camera>: <ISO time>}`.
- Blueprint inputs: `person_sensor`, `camera_entity`, `camera_name`, `placement`
  (`outdoor`/`indoor`, no default), `alarm`, `phones`, `cooldown`, `dashboard_path`.

- [x] Write tests: picture saved and alert sent with `/media/local/...` image; second
  detection inside 60 s ignored, after 60 s accepted; indoor table over alarm states;
  unavailable-to-on ignored; no image and camera error both give a text alert; one failing
  phone does not stop the other; manual run works; times kept for two cameras.
- [x] Expect failures; implement; expect pass. Commit.

### Task 3: Housekeeping blueprint

**Files:** Create `config/blueprints/automation/person_snapshots/housekeeping.yaml`.
Test `tests/test_housekeeping.py`.

**Interfaces, consumes:** the actions and storage sensor from Task 2.
Inputs: `phones`, `days_to_keep` (7), `warn_at` (90), `cleanup_time` (03:30:00).

- [x] Write tests: runs daily with the chosen days; warns above 90%, silent below; crossing
  90% cleans up first, then warns only if still above; failed clean-up sends an alert.
- [x] Expect failures; implement; expect pass. Commit.

### Task 4: Dashboard, guide and full run

**Files:** Create `person-snapshots/dashboard.yaml`, `person-snapshots/README.md`; add a link
in the root `README.md`.

- [x] Start a real Home Assistant 2026.12 with the installed files and test cameras. Follow
  the guide literally: create both automations, run one, add Local File, paste the dashboard.
- [x] Check in a browser: picture shows, time shows, browse button opens the camera folder,
  and the saved picture is refused without a login.
- [x] Write the guide from what was actually done. Commit and push.
