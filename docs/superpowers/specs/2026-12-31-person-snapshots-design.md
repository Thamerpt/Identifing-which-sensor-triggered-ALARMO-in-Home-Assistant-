# Person snapshots: design

Status: approved in conversation (2026-12-31). Items marked *(builder's call)* were
chosen by the builder and not discussed.

## Intent

When a camera sees a person, save a picture and show it to the homeowner, on their
phone and on a dashboard. The saved pictures must stay private, must not fill the
storage, and must be reliably viewable.

## What was agreed

- **Trigger:** a person detection, not general motion. All cameras already have a
  person sensor in Home Assistant. At most one picture per camera per minute.
- **Family privacy:** indoor cameras take pictures only while Alarmo is armed away.
  Outdoor cameras always do.
- **Phone alert:** picture, camera name and time. Tapping it opens the camera page. If
  the picture fails, a text alert is still sent.
- **Dashboard page:** latest picture per camera, plus a way to browse older ones.
- **Storage:** login-protected media folder, deleted after 7 days, warning when storage
  runs low.
- **Delivery:** files in this repo with install and test steps.

## Non-goals

- Recognising people. The cameras already do it.
- Recording video, or copying pictures to a cloud service.

## Anti-goals

- A picture reachable without logging in (so never `/config/www`).
- Photographing the family at home on indoor cameras.
- Silence when something breaks: a failed picture or a failed clean-up must be reported.

## Constraints

- The builder cannot reach the live system, so no entity names are known. Nothing may
  depend on guessed names.
- `camera.snapshot` succeeds without writing a file when the camera returns no image.
  Success has to be judged by the file.
- Alarmo leaves `armed_away` for `pending` and then `triggered` during a break-in.
  "Armed away" therefore includes those two states when `arm_mode` is `armed_away`.
  Side effect: coming home during the entry delay can also take an indoor picture.
- Tapo person sensors stay `unknown` after a restart until their first detection, so a
  change from `unknown` to `on` counts as a person. `unavailable` to `on` does not.
- A home can have several Alarmo areas, so the alarm is always chosen by hand.
- A Local File camera is named after its file, so files end in `_last_person` to avoid
  colliding with the real camera.

## Approaches

1. **Blueprints plus a small package (chosen, builder's call).** One form per camera,
   filled from dropdowns. No YAML editing for cameras or phones. Costs a few more clicks
   per camera.
2. **One YAML file listing every camera.** Fewer steps, but every entity name is typed by
   hand, and one typo breaks all cameras.
3. **Frigate or a community gallery card.** Nicer gallery, but another system to run and
   keep updated, and person detection already exists.

## Parts

| Part | Job |
|---|---|
| Blueprint "Person snapshot" | One automation per camera: detect, save, alert, wait |
| Blueprint "Person snapshots housekeeping" | One automation: daily clean-up and storage warning |
| Package `person_snapshots.yaml` | Connects the script to Home Assistant, sends one alert per phone, storage sensor, last-seen times |
| Script `person_snapshots.sh` | Checks and publishes a picture, deletes old ones, reports storage |
| Dashboard `person_snapshots.yaml` | Page to paste in, one block per camera |

Pictures: `/media/person_snapshots/<camera>/<date>_<time>.jpg`.
Latest: `/media/person_snapshots/latest/<camera>_last_person.jpg`. The latest picture obeys
the same 7-day limit and is then replaced by a "No recent picture" image.

## Left to the builder

Card styling, wording, file layout, and the storage warning level (90% used, adjustable).
