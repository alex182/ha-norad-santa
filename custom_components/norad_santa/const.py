"""Constants for the NORAD Tracks Santa integration."""

from datetime import timedelta

DOMAIN = "norad_santa"
ATTRIBUTION = "Data provided by NORAD Tracks Santa (noradsanta.org)"

ROUTE_BASE_URL = "https://route.noradsanta.org/"
ROOT_URL = ROUTE_BASE_URL + "Santa.js"

# The root index is served with Cache-Control: max-age=900.
ROOT_REFRESH = timedelta(minutes=15)
# Santa's position is interpolated locally; slices are only fetched every 15 min.
UPDATE_INTERVAL = timedelta(seconds=30)
