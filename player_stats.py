import requests
from bs4 import BeautifulSoup
from googlesearch import search

def get_player_stats(player_name):
    # Search for Cricbuzz profile
    query = f"{player_name} cricbuzz profile"
    profile_link = None
    
    try:
        results = search(query, num_results=8)
        for link in results:
            if "cricbuzz.com/profiles/" in link:
                profile_link = link
                break
        if not profile_link:
            return {"error": "No player profile found"}
    except Exception as e:
        return {"error": f"Search failed: {str(e)}"}

    # Fetch profile HTML
    try:
        html = requests.get(profile_link).text
        soup = BeautifulSoup(html, "lxml")
    except:
        return {"error": "Could not load Cricbuzz page"}

    # Extract Player main container
    main = soup.find("div", id="playerProfile")
    if not main:
        return {"error": "Profile format changed"}

    # Extract name
    try:
        name = main.find("h1").get_text(strip=True)
    except:
        name = player_name

    # Country
    try:
        country = main.find("h3").get_text(strip=True)
    except:
        country = "N/A"

    # Player Image
    try:
        image = main.find("img")["src"]
    except:
        image = None

    # Personal Info (role)
    try:
        personal_blocks = soup.find_all("div", class_="cb-col cb-col-60 cb-lst-itm-sm")
        role = personal_blocks[1].get_text(strip=True)
    except:
        role = "N/A"

    # Rankings (Cricbuzz has 6 rank blocks)
    ranking_blocks = soup.find_all("div", class_="cb-plyr-rank")
    ranks = [r.get_text(strip=True) for r in ranking_blocks]

    # Safe mapping
    rankings = {
        "batting": {
            "test": ranks[0] if len(ranks) > 0 else "N/A",
            "odi": ranks[1] if len(ranks) > 1 else "N/A",
            "t20": ranks[2] if len(ranks) > 2 else "N/A",
        },
        "bowling": {
            "test": ranks[3] if len(ranks) > 3 else "N/A",
            "odi": ranks[4] if len(ranks) > 4 else "N/A",
            "t20": ranks[5] if len(ranks) > 5 else "N/A",
        }
    }

    # Stats Tables
    tables = soup.find_all("table", class_="table")

    batting_stats = {}
    bowling_stats = {}

    if len(tables) >= 2:
        # Batting Table
        bat_rows = tables[0].find("tbody").find_all("tr")
        for row in bat_rows:
            cols = [c.get_text(strip=True) for c in row.find_all("td")]
            fmt = cols[0].lower()
            batting_stats[fmt] = {
                "matches": cols[1],
                "runs": cols[3],
                "highest_score": cols[5],
                "average": cols[6],
                "strike_rate": cols[7],
                "50s": cols[11],
                "100s": cols[12]
            }

        # Bowling Table
        bowl_rows = tables[1].find("tbody").find_all("tr")
        for row in bowl_rows:
            cols = [c.get_text(strip=True) for c in row.find_all("td")]
            fmt = cols[0].lower()
            bowling_stats[fmt] = {
                "balls": cols[3],
                "runs": cols[4],
                "wickets": cols[5],
                "economy": cols[7],
                "best": cols[9],
                "five-wkt": cols[11]
            }

    # FINAL DATA
    return {
        "name": name,
        "country": country,
        "role": role,
        "image": image,
        "rankings": rankings,
        "batting_stats": batting_stats,
        "bowling_stats": bowling_stats
    }


# Example Usage
if __name__ == "__main__":
    players = ["Mitchell Starc", "Jasprit Bumrah"]
    for p in players:
        print("\n============")
        print("Player:", p)
        stats = get_player_stats(p)
        print(stats)
