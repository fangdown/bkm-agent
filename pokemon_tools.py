from __future__ import annotations

import json
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


POKEAPI_BASE = "https://pokeapi.co/api/v2"


class ToolError(Exception):
    pass


@lru_cache(maxsize=512)
def fetch_json(url: str) -> dict:
    request = Request(url, headers={"User-Agent": "bkm-agent/1.0"})
    try:
        with urlopen(request, timeout=12) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise ToolError(f"PokeAPI 请求失败: HTTP {exc.code}") from exc
    except URLError as exc:
        raise ToolError("PokeAPI 网络不可用") from exc


def api_get(path: str) -> dict:
    return fetch_json(f"{POKEAPI_BASE}{path}")


def search_pokemon(name: str) -> dict:
    pokemon_id = quote(name.strip().lower())
    data = api_get(f"/pokemon/{pokemon_id}")
    stats = {item["stat"]["name"]: item["base_stat"] for item in data["stats"]}
    types = [item["type"]["name"] for item in data["types"]]
    abilities = [item["ability"]["name"] for item in data["abilities"]]
    moves = [item["move"]["name"] for item in data["moves"][:12]]
    artwork = data["sprites"]["other"]["official-artwork"]["front_default"]
    return {
        "id": data["id"],
        "name": data["name"],
        "types": types,
        "stats": stats,
        "abilities": abilities,
        "moves": moves,
        "sprite": data["sprites"]["front_default"],
        "artwork": artwork or data["sprites"]["front_default"],
    }


def get_type_matchups(type_name: str) -> dict:
    data = api_get(f"/type/{quote(type_name.strip().lower())}")
    relations = data["damage_relations"]
    return {
        "type": data["name"],
        "double_damage_to": [item["name"] for item in relations["double_damage_to"]],
        "half_damage_to": [item["name"] for item in relations["half_damage_to"]],
        "no_damage_to": [item["name"] for item in relations["no_damage_to"]],
        "double_damage_from": [item["name"] for item in relations["double_damage_from"]],
        "half_damage_from": [item["name"] for item in relations["half_damage_from"]],
        "no_damage_from": [item["name"] for item in relations["no_damage_from"]],
    }


def get_move_detail(move_name: str) -> dict:
    data = api_get(f"/move/{quote(move_name.strip().lower())}")
    return {
        "id": data["id"],
        "name": data["name"],
        "power": data["power"],
        "accuracy": data["accuracy"],
        "pp": data["pp"],
        "type": data["type"]["name"],
        "damage_class": data["damage_class"]["name"],
        "priority": data["priority"],
    }
