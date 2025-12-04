# app.py
import os
import time
from flask import Flask, jsonify, render_template, request
import requests
from urllib.parse import quote_plus

app = Flask(__name__, template_folder='templates', static_folder='static')

# Configuration
CRICAPI_KEY = os.environ.get('CRICAPI_KEY',
    # "3299628e-f59b-4564-b529-df33e93113ed"  # fallback (you should set env var instead)
    "5acd6357-72b2-4b04-96ba-4433dacbb565"
)

# Endpoints (base used with parameters)
CRICAPI_BASE = "https://api.cricapi.com/v1"
ENDPOINTS = {
    "live": f"{CRICAPI_BASE}/currentMatches",
    "matches": f"{CRICAPI_BASE}/matches",
    "players_search": f"{CRICAPI_BASE}/players",
    "player_info": f"{CRICAPI_BASE}/players_info",
}

# Simple in-memory cache: { key: (expiry_ts, value) }
CACHE = {}
DEFAULT_TTL = 30  # seconds for live; schedule can be longer

def cache_get(key):
    entry = CACHE.get(key)
    if not entry:
        return None
    expiry, value = entry
    if time.time() > expiry:
        del CACHE[key]
        return None
    return value

def cache_set(key, value, ttl=DEFAULT_TTL):
    CACHE[key] = (time.time() + ttl, value)

def cricapi_get(url, params=None, timeout=10):
    if params is None:
        params = {}
    params['apikey'] = CRICAPI_KEY
    try:
        resp = requests.get(url, params=params, timeout=timeout)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        # Return None to allow graceful handling upstream
        return {"error": str(e)}

# Helper to format a match into "DATE - SUMMARY" string (frontend expects "date - details")
def format_match_for_frontend(match_obj):
    # Try to assemble a readable string using common fields from CricAPI
    # The CricAPI /matches and /currentMatches responses can vary; handle gracefully.
    date = match_obj.get('date') or match_obj.get('dateTimeGMT') or match_obj.get('matchStart') or ''
    # If dateTimeGMT present, convert to date-only substring (safe simple fallback)
    if date and 'T' in date:
        date_part = date.split('T')[0]
    else:
        date_part = date
    team1 = match_obj.get('team-1') or match_obj.get('team1') or match_obj.get('team_A') or ''
    team2 = match_obj.get('team-2') or match_obj.get('team2') or match_obj.get('team_B') or ''
    match_desc = match_obj.get('match', '') or match_obj.get('name') or match_obj.get('title') or f"{team1} vs {team2}".strip()
    if not match_desc and team1 and team2:
        match_desc = f"{team1} vs {team2}"
    return f"{date_part} - {match_desc}".strip(" -")

@app.route('/')
def website():
    return render_template('index.html')

@app.route('/live')
def live_matches():
    # Cache live for DEFAULT_TTL seconds (30s)
    cache_key = 'live_matches'
    cached = cache_get(cache_key)
    if cached:
        return jsonify(cached)

    params = {'offset': 0}
    res = cricapi_get(ENDPOINTS['live'], params=params)
    if res is None or 'error' in res:
        return jsonify([]), 200

    # CricAPI returns 'data' array (or similar); tolerate variations.
    data = res.get('data') or res.get('matches') or []
    # Some endpoints return nested lists or objects. Ensure iterable.
    if not isinstance(data, list):
        # Try to find matches inside
        if isinstance(res, dict):
            data = []
            for k, v in res.items():
                if isinstance(v, list):
                    data.extend(v)

    # Build simple list of strings for frontend
    live_list = []
    for m in data:
        try:
            # Some entries include a status or score; attempt to show concise info
            status = m.get('status') or m.get('matchStarted') or m.get('matchStatus') or ''
            formatted = format_match_for_frontend(m)
            if status and isinstance(status, str):
                formatted = f"{formatted} ({status})"
            live_list.append(formatted)
        except Exception:
            # fallback to raw str
            live_list.append(str(m))

    cache_set(cache_key, live_list, ttl=DEFAULT_TTL)
    return jsonify(live_list)

@app.route('/schedule')
def schedule():
    # Cache schedule longer (5 minutes)
    cache_key = 'schedule_matches'
    cached = cache_get(cache_key)
    if cached:
        return jsonify(cached)

    params = {'offset': 0}
    res = cricapi_get(ENDPOINTS['matches'], params=params)
    if res is None or 'error' in res:
        return jsonify([]), 200

    data = res.get('data') or res.get('matches') or []
    if not isinstance(data, list):
        data = []

    schedule_list = []
    for m in data:
        try:
            schedule_list.append(format_match_for_frontend(m))
        except Exception:
            schedule_list.append(str(m))

    cache_set(cache_key, schedule_list, ttl=300)  # cache 5 minutes
    return jsonify(schedule_list)









# The frontend calls /players/<player_name>
# We'll use players search endpoint to find player id, then call players_info
@app.route('/players/<player_name>', methods=['GET'])
def get_player(player_name):
    try:
        cache_key = f"player:{player_name.lower()}"
        cached = cache_get(cache_key)
        if cached:
            return jsonify(cached)

        # 1) Search players by name
        params = {'offset': 0, 'search': player_name}
        search_res = cricapi_get(ENDPOINTS['players_search'], params=params)
        if not search_res or 'error' in search_res:
            return jsonify({"error": "Player search failed"}), 200

        players = search_res.get('data') or []
        if not isinstance(players, list) or len(players) == 0:
            return jsonify({"error": "No player profile found"}), 404

        # Prefer exact match; fallback to first
        player_obj = next((p for p in players if (p.get('name') or '').strip().lower() == player_name.lower()), players[0])
        player_id = player_obj.get('id')
        if not player_id:
            minimal = {
                "name": player_obj.get('name') or player_name,
                "country": player_obj.get('country') or '',
                "image": player_obj.get('playerImg') or '/static/images/player-placeholder.jpg',
                "role": player_obj.get('role') or '',
                "rankings": {"batting": {"test": "-", "odi": "-", "t20": "-"}, "bowling": {"test": "-", "odi": "-", "t20": "-"}},
                "batting_stats": {},
                "bowling_stats": {}
            }
            cache_set(cache_key, minimal, ttl=360)
            return jsonify(minimal)

        # 2) Get detailed player info using id
        info_res = cricapi_get(ENDPOINTS['player_info'], params={'id': player_id})
        if not info_res or 'error' in info_res:
            return jsonify({
                "name": player_obj.get('name') or player_name,
                "country": player_obj.get('country') or '',
                "image": player_obj.get('playerImg') or '/static/images/player-placeholder.jpg',
                "role": player_obj.get('role') or '',
                "rankings": {"batting": {"test": "-", "odi": "-", "t20": "-"}, "bowling": {"test": "-", "odi": "-", "t20": "-"}},
                "batting_stats": {},
                "bowling_stats": {}
            })

        detail = info_res.get('data') or info_res
        name = detail.get('name') or player_obj.get('name') or player_name
        country = detail.get('country') or player_obj.get('country') or ''
        image = detail.get('playerImg') or player_obj.get('playerImg') or '/static/images/player-placeholder.jpg'
        role = detail.get('role') or detail.get('playing_role') or ''

        # Rankings (placeholder, can be improved if API supports)
        rankings = {"batting": {"test": "-", "odi": "-", "t20": "-"}, "bowling": {"test": "-", "odi": "-", "t20": "-"}}

        # 3) Normalize stats from 'stats' array returned by API
        def normalize_stats(stats_array, fn_type):
            result = {"test": {}, "odi": {}, "t20": {}}
            if not stats_array:
                return result
            for s in stats_array:
                if s.get("fn") != fn_type:
                    continue
                fmt = s.get("matchtype", "").strip().lower()
                stat = s.get("stat", "").strip()
                value = s.get("value", "").strip()
                if fmt in result:
                    result[fmt][stat] = value
            return result

        batting_stats = normalize_stats(detail.get("stats", []), "batting")
        bowling_stats = normalize_stats(detail.get("stats", []), "bowling")

        player_data = {
            "name": name,
            "country": country,
            "image": image,
            "role": role,
            "rankings": rankings,
            "batting_stats": batting_stats,
            "bowling_stats": bowling_stats
        }

        cache_set(cache_key, player_data, ttl=360)
        return jsonify(player_data)

    except Exception as e:
        return jsonify({"error": f"Server error: {str(e)}"}), 500



if __name__ == "__main__":
    # Use host=0.0.0.0 for container deployment if needed
    app.run(debug=True, port=5000)
