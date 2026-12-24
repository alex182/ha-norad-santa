# NORAD Tracks Santa for Home Assistant

A custom integration that tracks Santa's Christmas Eve flight live, using the
same route feed the official map at www.noradsanta.org uses.

<p align="center"><img src="https://raw.githubusercontent.com/alex182/ha-norad-santa/main/docs/card-tracker.png" alt="Santa tracker card showing the sleigh over a snowy town, presents delivered, last and next stop" width="380"></p>

## Install

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=alex182&repository=ha-norad-santa&category=integration)

Home Assistant 2026.11 or later: click the badge above. It opens this repository in
your **Marketplace** and offers to add it as a custom repository of type
**integration**. The Marketplace needs a GitHub connection for custom repositories.
Restart, then go to **Settings → Devices & services → Add integration →
NORAD Tracks Santa**.

Do not add it under **Settings → Apps → Repositories**. That store is for apps
(formerly add-ons) and rejects integrations with "is not a valid app repository".

Manual install: copy `custom_components/norad_santa` into `config/custom_components/`
and restart.

No options are needed. Distances and arrival estimates use your HA home location.

## Dashboard cards

The integration ships three cards and loads them for you, so there's nothing to add
under dashboard resources. After installing, reload the browser once. Then pick them
from **Add card** (search "Santa"), or add them in YAML as shown under "Using them".

### Santa tracker: `custom:norad-santa-card`

<img src="https://raw.githubusercontent.com/alex182/ha-norad-santa/main/docs/card-tracker.png" alt="Santa tracker card" width="380">

Night-sky scene: the sleigh flies across while Santa is delivering and sits parked
before and after. Below it: the live presents counter, last → next stop, a countdown
to the next stop (or to takeoff), distance from you, speed and stops progress. Tap
the scene for the map.

### Presents counter: `custom:norad-santa-gifts-card`

<img src="https://raw.githubusercontent.com/alex182/ha-norad-santa/main/docs/card-gifts.png" alt="Presents counter card" width="380">

Ticks up every 100 ms, with the current rate.

### Arrival near you: `custom:norad-santa-eta-card`

<img src="https://raw.githubusercontent.com/alex182/ha-norad-santa/main/docs/card-eta.png" alt="Arrival countdown card with a snowy house" width="380">

Countdown to Santa reaching the stop on his route nearest your home.

### Every state, light and dark theme

In flight, preparing for takeoff, and back at the North Pole:

![All cards in each state, light theme](https://raw.githubusercontent.com/alex182/ha-norad-santa/main/docs/cards.png)
![All cards in each state, dark theme](https://raw.githubusercontent.com/alex182/ha-norad-santa/main/docs/cards-dark.png)

### Using them

```yaml
type: custom:norad-santa-card
title: Santa Tracker        # optional
```

The cards find the integration's entities by themselves. If you renamed entities and
want to point a card at different ones, override any of them:

```yaml
type: custom:norad-santa-eta-card
entities:
  eta: sensor.my_santa_eta
  status: sensor.my_santa_status
```

Keys: `status`, `presents`, `last`, `next`, `nextArrival`, `visited`, `distance`,
`speed`, `eta`, `prep`, `flying`, `tracker`.

A full example dashboard with the three cards and a map is in
[`dashboards/santa.yaml`](dashboards/santa.yaml). Animations stop if your device is
set to reduce motion.

## Entities (device "Santa")

| Entity | What it shows |
|---|---|
| `device_tracker.santa` | Live lat/lon (appears on the HA map), plus speed and heading attributes |
| `binary_sensor.santa_in_flight` | On while Santa is delivering |
| `sensor.santa_status` | `notstarted` / `preparing` / `flying` / `stopped` |
| `sensor.santa_presents_delivered` | Running gift counter |
| `sensor.santa_last_stop`, `sensor.santa_next_stop` | City names |
| `sensor.santa_time_to_next_stop`, `sensor.santa_next_stop_arrival` | Countdown and timestamp |
| `sensor.santa_stops_visited` | Gift stops visited (total in the attributes) |
| `sensor.santa_distance_from_home` | km from your HA home |
| `sensor.santa_speed` | km/h |
| `sensor.santa_estimated_arrival_near_home` | Scheduled time at the route stop nearest you |
| `sensor.santa_north_pole_update` | Pre-flight messages |
| `sensor.santa_heading` | Disabled by default |

## How the feed works (reverse engineered)

The site's `/map` page loads `/assets/map/embed.html`, an AGI/Cesium tracker
whose `TrackSantaStartup.js` (module `TrackSanta/TrackSantaData`) reads the feed:

1. `https://route.noradsanta.org/Santa.js` is JSONP `addRootCZMLData([...])`.
   It maps 15-minute UTC intervals to slice files, e.g. `jpdjn3.js`.
   It is served with `Cache-Control: max-age=900`.
2. Each slice, `https://route.noradsanta.org/<name>.js`, is JSONP `addCZMLData([...])`
   holding CZML packets:
   - `Santa.position.cartesianVelocity`: `[t, x, y, z, vx, vy, vz, ...]` in
     ECEF metres from `epoch`, Hermite-interpolated
   - `route`: `status`, `presents` (linearly interpolated), `previous`, `next`,
     `remainingTime` and `preparations`, each a list of timed values
   - numbered stops, each with a name, an ECEF position, an icon
     (`gift.png`, `play.png` for a video, or `npole.png`) and a
     `billboard.show` interval whose start is the arrival time
3. The final, open-ended slice holds every stop of the night. It is used for the
   home arrival estimate.

The site syncs its clock with `https://functions.noradsanta.org/api/timer`
(`MM/DD/YYYY HH:MM:SS` UTC). The integration uses HA's own clock instead.

The integration fetches the root index every 15 minutes. It fetches each slice
once, since slice names change when their content does. Every 30 seconds it
computes Santa's position locally, so it makes very few requests.

## Tests

```
pip install pytest-homeassistant-custom-component
pytest
```

Unofficial; not affiliated with NORAD. The feed format can change from year to year.
