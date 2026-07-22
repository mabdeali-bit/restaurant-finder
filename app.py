import math
import json
import urllib.request
import urllib.parse
from flask import Flask, render_template, request

app = Flask(__name__)


def haversine_miles(lat1, lon1, lat2, lon2):
    R = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_ip_location():
    try:
        with urllib.request.urlopen("https://ipinfo.io/json", timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if "loc" not in data:
            return None
        parts = data["loc"].split(",")
        lat = float(parts[0])
        lon = float(parts[1])
        return {
            "city": data.get("city", ""),
            "region": data.get("region", ""),
            "lat": lat,
            "lon": lon,
        }
    except Exception:
        return None


def geocode_city(city_name):
    try:
        params = urllib.parse.urlencode({"q": city_name, "format": "json", "limit": 1})
        url = f"https://nominatim.openstreetmap.org/search?{params}"
        req = urllib.request.Request(url)
        req.add_header("User-Agent", "restaurant-finder/1.0")
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        if not result:
            return None
        lat = float(result[0]["lat"])
        lon = float(result[0]["lon"])
        return (lat, lon)
    except Exception:
        return None


def fetch_restaurants(lat, lon, count, cuisine):
    try:
        query = (
            f'[out:json][timeout:25];\n'
            f'node["amenity"="restaurant"](around:1500,{lat},{lon});\n'
            f'out body 50;'
        )
        data = query.encode("utf-8")
        req = urllib.request.Request(
            "https://overpass-api.de/api/interpreter",
            data=data,
        )
        req.add_header("Content-Type", "text/plain")
        with urllib.request.urlopen(req, timeout=25) as resp:
            response = json.loads(resp.read().decode("utf-8"))

        elements = response.get("elements", [])

        results = []
        for element in elements:
            tags = element.get("tags", {})

            # Skip unnamed nodes
            if not tags.get("name"):
                continue

            # Filter by cuisine (case-insensitive substring match)
            if cuisine:
                if cuisine.lower() not in tags.get("cuisine", "").lower():
                    continue

            # Compute distance
            dist = haversine_miles(lat, lon, element["lat"], element["lon"])
            distance_str = f"{dist:.1f} mi"

            # Format address
            housenumber = tags.get("addr:housenumber")
            street = tags.get("addr:street")
            if housenumber and street:
                address = f"{housenumber} {street}"
            elif street:
                address = street
            else:
                address = "(address unknown)"

            # Cuisine display
            cuisine_display = tags.get("cuisine") or "—"

            results.append({
                "name": tags["name"],
                "cuisine": cuisine_display,
                "distance": distance_str,
                "address": address,
            })

        # Truncate to requested count
        return results[:count]

    except Exception:
        return []


@app.route("/")
def index():
    # Parse query params
    count = int(request.args.get("count", 10))
    if count not in (5, 10, 20):
        count = 10
    cuisine = request.args.get("cuisine", "").strip()
    city = request.args.get("city", "").strip()

    location = get_ip_location()

    if location is not None:
        lat, lon = location["lat"], location["lon"]
        label = f"Restaurants near {location['city']}, {location['region']}"
        restaurants = fetch_restaurants(lat, lon, count, cuisine)
        return render_template(
            "index.html",
            location_label=label,
            restaurants=restaurants,
            count=count,
            cuisine=cuisine,
            show_city_fallback=False,
            city_input="",
            error_msg=None,
        )
    else:
        if not city:
            return render_template(
                "index.html",
                location_label=None,
                restaurants=[],
                count=count,
                cuisine=cuisine,
                show_city_fallback=True,
                city_input="",
                error_msg=None,
            )
        else:
            coords = geocode_city(city)
            if coords is None:
                return render_template(
                    "index.html",
                    location_label=None,
                    restaurants=[],
                    count=count,
                    cuisine=cuisine,
                    show_city_fallback=True,
                    city_input=city,
                    error_msg="Could not find that city. Please try again.",
                )
            else:
                lat, lon = coords
                label = f"Restaurants near {city}"
                restaurants = fetch_restaurants(lat, lon, count, cuisine)
                return render_template(
                    "index.html",
                    location_label=label,
                    restaurants=restaurants,
                    count=count,
                    cuisine=cuisine,
                    show_city_fallback=False,
                    city_input=city,
                    error_msg=None,
                )


if __name__ == "__main__":
    app.run(debug=True)
