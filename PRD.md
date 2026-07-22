# PRD: Local Restaurant Finder

**Status:** Draft  
**Scope:** Small feature — one session, one developer (or one builder agent)

---

## Overview

A single-page web app that detects the user's location from their IP address and displays a list of nearby restaurants pulled from the OpenStreetMap Overpass API. The user can filter results by result count and cuisine type.

No login. No map. No account. No API key required. Opens in browser, shows restaurants, done.

---

## User

Anyone who opens the page in a browser. No technical knowledge assumed. One type of user, no roles.

---

## Inputs

| Input | Source | Notes |
|-------|--------|-------|
| User's location (lat/lon) | IP address — auto-detected on page load | Uses `https://ipinfo.io/json` (free, no key). Parse `loc` field: `"41.8781,-87.6298"` → lat=41.8781, lon=-87.6298. |
| Result count | Dropdown on page | Options: 5, 10, 20. Default: 10. |
| Cuisine type | Text field on page | Free text (e.g. `italian`, `pizza`, `sushi`). Empty = all cuisines. |

---

## Outputs

A web page rendered in the browser showing:

- Header line: "Restaurants near {city}, {region}" using the `city` and `region` fields from ipinfo.io
- Filter controls (result count dropdown, cuisine text field) with an **Apply** button
- A list of restaurant cards, each showing:
  - Name
  - Cuisine (from OSM `cuisine` tag; show `—` if absent)
  - Distance in miles (one decimal place, e.g. `0.3 mi`)
  - Address (see address format rules below)

No ratings. No map. No photos. No external links.

**Example card layout:**

```
Joe's Pizza          Italian    0.3 mi   123 Main St
Burger Barn          American   0.5 mi   456 Oak Ave
Sakura Sushi         —          0.7 mi   (address unknown)
```

**Address format rules:**
- If both `addr:housenumber` and `addr:street` are present: show `"{housenumber} {addr:street}"`
- If only `addr:street` is present: show `"{addr:street}"`
- If neither is present: show `(address unknown)`
- Do not append city or state to the address line

**Missing name rule:** If `tags.name` is absent, skip that node entirely — do not show unnamed restaurants.

---

## File Structure

```
app.py              ← Flask app (all backend logic)
templates/
  index.html        ← Single HTML template (all frontend HTML + inline CSS)
```

No other files. No `static/` folder. CSS goes inside a `<style>` block in `index.html`.

---

## Routes

One route only:

```
GET /
Query params: count (int, default 10), cuisine (str, default "")
```

The page loads, runs IP lookup and Overpass query server-side, and renders `index.html` with results. The filter form submits to `GET /` with the updated query params. No JavaScript fetch calls. No `/search` endpoint. No AJAX.

---

## Tech Stack

| Layer | Choice |
|-------|--------|
| Backend | Python 3 + Flask |
| IP lookup | `ipinfo.io/json` — free, no key |
| Restaurant data | OpenStreetMap Overpass API — free, no key |
| Frontend | Plain HTML + inline CSS in `<style>` block |
| HTTP client | Python `urllib.request` (stdlib only — no `requests` library) |

---

## Acceptance Criteria ("Done" Means)

- [ ] `python app.py` starts without errors; no environment variables or API keys required
- [ ] Opening `http://localhost:5000` in a browser shows a list of restaurants for the user's actual location
- [ ] The header correctly shows city and region (e.g. "Restaurants near Chicago, Illinois")
- [ ] Count dropdown (5 / 10 / 20) changes the number of results shown; selection persists after Apply
- [ ] Cuisine text field filters results; field value persists after Apply
- [ ] Zero results returns an empty list with "No restaurants found" text — not a Python traceback
- [ ] Page is readable on a standard laptop screen (no mobile optimization required)
- [ ] If IP lookup fails or returns no `loc` field: hide the results list and show a plain text input field labeled "Enter your city:" with a Submit button; on submit, geocode the city with Nominatim (see API notes) and render results normally

---

## Out of Scope

The following are explicitly not part of this feature. Agents must not implement these.

- **Star ratings or reviews** — OSM does not provide ratings; do not invent or fetch them from elsewhere
- **Maps or map embeds** — no Google Maps, Leaflet, or any map rendering
- **Restaurant detail pages** — clicking a card does nothing
- **User accounts, favorites, or saved searches**
- **Photos or thumbnails**
- **Sorting controls** — return results in the order Overpass returns them (no re-sorting by distance or name)
- **Pagination** — one page of results only, controlled by the count dropdown
- **Deployment** — localhost only; no Dockerfile, no cloud deploy, no production WSGI server
- **Address or zip code as primary input** — IP detection is the default; manual city entry is the fallback only when IP detection fails
- **Mobile responsiveness** — desktop browser only
- **Any database or file writes** — stateless; nothing is saved to disk
- **Other POI types** — restaurants only (`amenity=restaurant`); no cafes, bars, fast food, or takeaway

---

## API Notes for Builder

**OpenStreetMap Overpass API**

Fetch up to 50 restaurants within 1500 m of the detected point, then filter and truncate in Python:

```
POST https://overpass-api.de/api/interpreter
Content-Type: text/plain

[out:json][timeout:25];
node["amenity"="restaurant"](around:1500,{lat},{lon});
out body 50;
```

After fetching:
1. Filter by cuisine: keep nodes where `tags.get("cuisine", "")` contains the user's cuisine string (case-insensitive). Skip this step if cuisine input is empty.
2. Skip nodes with no `tags.name`.
3. Compute distance from detected lat/lon to each node using the haversine formula (see below).
4. Truncate to the requested count (5, 10, or 20).

**Haversine distance (Python):**

```python
import math

def haversine_miles(lat1, lon1, lat2, lon2):
    R = 3958.8  # Earth radius in miles
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
```

**IP lookup**

```
GET https://ipinfo.io/json
Returns: { "city": "Chicago", "region": "Illinois", "loc": "41.8781,-87.6298", ... }
```

No API key. Call once per request. If the response has no `loc` key, or if the HTTP call fails for any reason, trigger the manual city fallback.

**Nominatim fallback (only if IP lookup fails)**

```
GET https://nominatim.openstreetmap.org/search?q={city}&format=json&limit=1
Headers: User-Agent: restaurant-finder/1.0
Returns: [{ "lat": "41.8781", "lon": "-87.6298", ... }]
```

The `User-Agent` header is required by Nominatim's terms of service — omitting it will cause 403 errors. Parse `lat` and `lon` as floats.
