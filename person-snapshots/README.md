# Person snapshots

When a camera sees a person, Home Assistant saves a picture, sends it to your phone, and
shows it on a dashboard. Pictures can only be opened after logging in, and are deleted
after 7 days.

| | |
|---|---|
| Outdoor cameras | Always take pictures |
| Indoor cameras | Only while Alarmo is armed away. If you never arm it, they never take pictures |
| How often | At most one picture per camera per minute |
| If the picture fails | You still get a text alert |
| If clean-up fails, or storage passes 90% | You get an alert |

## Before you start

- Update Home Assistant to **2026.12.2 or later**. It
  [fixes critical security holes](https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/).
  These files were tested on 2026.12.4.
- Each camera needs a person sensor in Home Assistant.
- Each phone needs the Home Assistant app, with notifications allowed.

## Install

### 1. Copy the files

Copy everything inside [`config`](config) into your Home Assistant configuration folder,
keeping the folders as they are. The folder is `/config`, shown as `/homeassistant` in
the SSH add-on. You should end up with:

```
/config/packages/person_snapshots.yaml
/config/person_snapshots/person_snapshots.sh
/config/person_snapshots/no_recent_picture.jpg
/config/blueprints/automation/person_snapshots/person_snapshot.yaml
/config/blueprints/automation/person_snapshots/housekeeping.yaml
```

### 2. Turn on packages

Open `configuration.yaml`. If it has no `packages:` line, add this. If it already has a
`homeassistant:` section, add only the second line to that section.

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Then restart Home Assistant.

### 3. Add an automation for each camera

1. Go to **Settings > Automations & scenes > Blueprints** and choose **Person snapshot**.
2. Fill in the form and save. The camera name you type here is used again in steps 4 and 5.
   If you have several Alarmo areas, choose the one you arm when you go out.
   If your `configuration.yaml` has a `media_dirs:` section, set **Media folder name** to
   the name it gives to `/media`. Otherwise alerts arrive without a picture.
3. Open the automation's **⋮** menu and choose **Run actions**.

You should get an alert with a picture. If you do, saving and alerts both work.

### 4. Add the latest picture of each camera

Do this after step 3, because the picture has to exist first.

1. Go to **Settings > Devices & services > Add integration** and choose **Local File**.
2. Enter this path, with your camera name in lower case and `_` for spaces:

```
/media/person_snapshots/latest/front_door_last_person.jpg
```

### 5. Add the dashboard

1. Go to **Settings > Dashboards > Add dashboard > New dashboard from scratch**.
2. Use the title **Person snapshots** and check that the URL is `person-snapshots`. Alerts
   open this address.
3. Open the dashboard, choose the pencil, then **⋮ > Raw configuration editor**.
4. Replace everything with the contents of [`dashboard.yaml`](dashboard.yaml).
5. Keep one block per camera, and change `front_door` and `driveway` to your camera names.
   If you changed the media folder name in step 3, also change `local` in the links.

### 6. Turn on the clean-up

Create **one** automation from the **Person snapshots housekeeping** blueprint. Without
it, nothing is ever deleted.

## Check that it works

- Walk in front of an outdoor camera. You should get an alert within a few seconds.
- With the alarm off, walk in front of an indoor camera. Nothing should happen.
- Arm away, then walk in front of the indoor camera. You should get an alert.
- Open the link below in a private browser window. It should refuse to show anything.
  Use your own address and the name of a saved picture.

```
http://homeassistant.local:8123/media/local/person_snapshots/front_door/2026-12-31_14-32-05.jpg
```

## Good to know about privacy

- **Coming home:** the alarm still counts as armed away during the entry delay, so an
  indoor camera may photograph you before you disarm it. This is deliberate. An intruder
  goes through the same delay.
- **Household members:** anyone with a Home Assistant login can open the pictures.
- **Lock screen:** alerts can show the picture on a locked phone. You can turn off
  notification previews in the phone's settings.
- **Backups:** if your backups include the media folder, pictures stay in them for longer
  than 7 days.

## Changing it later

| To change | Where |
|---|---|
| Time between pictures, phones, indoor or outdoor | That camera's automation |
| Days to keep pictures, storage warning level | The housekeeping automation |

Older pictures are listed by date and time, without previews. That is how Home
Assistant's media page shows pictures. Choose one to open it.

## If something is wrong

| Problem | Likely cause |
|---|---|
| "The picture could not be saved" | The camera is offline, or has no still picture. Open the camera in Home Assistant. |
| No alert at all | Check that the person sensor changes when you walk past the camera. Then use **Run actions** to test the rest. |
| No alert from one camera | Look at the history of its person sensor. If it never changes, check person detection in the camera's own app. |
| No alert from an indoor camera | The alarm area chosen in its automation was not armed away. |
| Alert arrives without a picture | The **Media folder name** in the camera's automation is wrong (see step 3), or the phone could not reach Home Assistant. Check that the app works on mobile data. |
| Local File says the path is not readable | Do step 3 first, then check the camera name in the path. |

## Tests

Needs Python 3.14.

```
pip install -r tests/requirements.txt
pytest tests
```
