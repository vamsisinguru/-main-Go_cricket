import requests
import json
player_name = "Virat Kohli"  # Replace with the player you want
api_key = "5acd6357-72b2-4b04-96ba-4433dacbb565"
url1 = f"https://api.cricapi.com/v1/players?apikey={api_key}&offset=0&search={player_name}"
response = requests.get(url1)
data = response.json()
print(type(data["data"][0]["id"]))
print(json.dumps(data, indent=4))
id_num = data["data"][0]["id"]
url = f"https://api.cricapi.com/v1/players_info?apikey={api_key}&id={id_num}"
response2 = requests.get(url)
data2 = response2.json()
print(json.dumps(data2["data"]["name"], indent=4))
print(json.dumps(data2["data"]["role"], indent=4))
print(json.dumps(data2["data"]["battingStyle"], indent=4))
print(json.dumps(data2["data"]["country"], indent=4))
print(json.dumps(data2["data"]["playerImg"], indent=4))

