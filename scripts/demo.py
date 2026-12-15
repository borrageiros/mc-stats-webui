"""Build the static demo site.

Runs the real mod on a throwaway server with made-up players, saves every API
response as a file and builds the same web UI on top of them. Nothing about the
API or the UI is reimplemented here, so the demo follows the mod.

    python scripts/demo.py --serve               build and open on localhost
    python scripts/demo.py --base mc-stats-webui   build for GitHub Pages
"""
import argparse
import base64
import http.server
import json
import os
import random
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True
from extract_mc_textures import default_jar  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
SITE = WEB / "build-demo"
SERVER = ROOT / "build" / "demo" / "server"
WORLD = "demo-players"
PORT = 25599
API = f"http://127.0.0.1:{PORT}"
WINDOWS = os.name == "nt"
START_TIMEOUT = 900

# Minecraft's own default characters: no real accounts involved, and their skins ship with the game.
# name: (slim, hours, combat, mining, exploring, farming, building, deaths per hour, advancement chance)
PLAYERS = {
	"Steve": (False, 412, 1.0, 1.6, 0.8, 0.9, 1.2, 0.10, 0.88),
	"Alex": (True, 358, 1.7, 1.3, 2.0, 1.1, 1.2, 0.12, 0.91),
	"Ari": (False, 287, 0.6, 0.7, 0.9, 2.1, 1.0, 0.07, 0.80),
	"Efe": (True, 241, 2.0, 0.8, 1.0, 0.5, 0.4, 0.31, 0.83),
	"Kai": (False, 196, 0.8, 0.6, 2.2, 0.6, 0.5, 0.18, 0.79),
	"Makena": (True, 153, 1.1, 1.9, 0.7, 0.8, 0.9, 0.15, 0.75),
	"Noor": (True, 118, 0.4, 0.5, 0.8, 1.3, 2.4, 0.06, 0.71),
	"Sunny": (False, 64, 1.5, 0.9, 1.2, 0.6, 0.6, 0.42, 0.68),
	"Zuri": (False, 23, 0.9, 1.1, 1.1, 1.0, 1.0, 0.35, 0.55),
}

# Amount per hour of play for an average player. "combat", "mining"... pick the multiplier above.
MOBS = {
	"zombie": 9, "skeleton": 7, "creeper": 4, "spider": 4, "cave_spider": 0.8, "enderman": 3.5, "witch": 0.4,
	"drowned": 1.2, "husk": 0.6, "stray": 0.4, "phantom": 0.7, "blaze": 1.6, "ghast": 0.3, "magma_cube": 0.7,
	"slime": 1.1, "wither_skeleton": 0.9, "piglin": 0.8, "piglin_brute": 0.06, "zombified_piglin": 2.4,
	"hoglin": 0.3, "guardian": 0.8, "elder_guardian": 0.012, "shulker": 0.35, "vindicator": 0.25,
	"evoker": 0.05, "pillager": 1.1, "ravager": 0.06, "vex": 0.12, "breeze": 0.08, "bogged": 0.2,
	"warden": 0.004, "wither": 0.01, "ender_dragon": 0.006,
}
ANIMALS = {"cow": 2.2, "pig": 1.3, "sheep": 1.1, "chicken": 2.8, "rabbit": 0.2, "cod": 0.5, "salmon": 0.4, "squid": 0.2}
BLOCKS = {
	"stone": 190, "deepslate": 120, "cobblestone": 14, "dirt": 38, "grass_block": 17, "sand": 18, "gravel": 11,
	"andesite": 12, "diorite": 11, "granite": 11, "tuff": 13, "netherrack": 60, "end_stone": 5, "blackstone": 4,
	"coal_ore": 5, "deepslate_coal_ore": 0.6, "iron_ore": 4, "deepslate_iron_ore": 2.6, "copper_ore": 3,
	"gold_ore": 0.6, "deepslate_gold_ore": 1.1, "redstone_ore": 0.5, "deepslate_redstone_ore": 2.8,
	"lapis_ore": 0.3, "deepslate_lapis_ore": 0.7, "diamond_ore": 0.15, "deepslate_diamond_ore": 0.95,
	"emerald_ore": 0.06, "nether_quartz_ore": 3.2, "nether_gold_ore": 0.8, "ancient_debris": 0.16, "obsidian": 0.7,
	"sculk": 0.9, "sculk_sensor": 0.05,
}
LOGS = {"oak_log": 9, "spruce_log": 7, "birch_log": 3, "dark_oak_log": 2.5, "cherry_log": 1.2, "crimson_stem": 0.6}
CROPS = {"wheat": 12, "carrots": 5, "potatoes": 5, "sugar_cane": 7, "melon": 2, "pumpkin": 2, "nether_wart": 2.5}
FOOD = {"cooked_beef": 5, "bread": 2.5, "golden_carrot": 3, "cooked_porkchop": 2, "golden_apple": 0.15}
PLACED = {
	"oak_planks": 22, "stone_bricks": 26, "spruce_planks": 17, "glass": 7, "torch": 14, "cobblestone": 12,
	"smooth_stone": 5, "white_concrete": 4, "oak_stairs": 5, "lantern": 1.6, "bookshelf": 0.4, "scaffolding": 4,
}
CRAFTED = {
	"oak_planks": 30, "stick": 12, "torch": 18, "stone_bricks": 25, "chest": 0.9, "oak_stairs": 6, "bread": 2,
	"iron_pickaxe": 0.1, "diamond_pickaxe": 0.03, "golden_carrot": 3, "firework_rocket": 6, "hopper": 0.15,
}
TOOLS = {"iron_pickaxe": 0.08, "stone_pickaxe": 0.07, "iron_sword": 0.04, "iron_axe": 0.04, "shears": 0.01, "bow": 0.015}
KILLERS = {"zombie": 5, "skeleton": 5, "creeper": 7, "spider": 2, "enderman": 2, "blaze": 2, "warden": 1, "piglin": 1}
KM = 100_000
TRAVEL = {"walk": 1.1, "sprint": 2.6, "crouch": 0.05, "climb": 0.06, "fall": 0.25, "walk_on_water": 0.12, "walk_under_water": 0.08, "swim": 0.16}
RIDES = {"aviate": 5.5, "boat": 0.5, "horse": 0.45, "minecart": 0.3, "happy_ghast": 0.2, "nautilus": 0.07, "strider": 0.04, "pig": 0.004}
CUSTOM = {
	"combat": {"damage_dealt": 2600, "damage_taken": 620, "damage_blocked_by_shield": 90, "raid_trigger": 0.03, "raid_win": 0.022, "target_hit": 0.1},
	"exploring": {"open_chest": 14, "sleep_in_bed": 0.9, "open_enderchest": 1.3, "open_barrel": 4, "inspect_hopper": 0.3},
	"farming": {"animals_bred": 2.4, "fish_caught": 0.9, "traded_with_villager": 4.5, "talked_to_villager": 6, "eat_cake_slice": 0.04},
	"building": {
		"interact_with_crafting_table": 5, "interact_with_furnace": 2.5, "interact_with_anvil": 0.25, "enchant_item": 0.35,
		"interact_with_smithing_table": 0.06, "interact_with_beacon": 0.03, "interact_with_stonecutter": 0.6,
		"interact_with_brewingstand": 0.2, "open_shulker_box": 1.4, "pot_flower": 0.08, "play_noteblock": 0.1, "play_record": 0.03,
	},
}


def gradle_property(name: str) -> str:
	for line in (ROOT / "gradle.properties").read_text(encoding="utf-8").splitlines():
		key, _, value = line.partition("=")
		if key.strip() == name:
			return value.strip()
	raise SystemExit(f"{name} is missing in gradle.properties")


def player_uuid(name: str) -> str:
	return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{name.lower()}.demo.mc-stats-webui"))


def write_json(path: Path, body) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(json.dumps(body), encoding="utf-8")


def player_stats(rng: random.Random, profile: tuple) -> dict:
	_, hours, combat, mining, exploring, farming, building, death_rate, _ = profile
	skill = {"combat": combat, "mining": mining, "exploring": exploring, "farming": farming, "building": building}

	def amounts(rates: dict, factor: float) -> dict:
		# Rare things use a random draw, so short sessions often get none of them
		values = {}
		for key, rate in rates.items():
			expected = rate * hours * factor * rng.uniform(0.65, 1.35)
			values[key] = int(expected) + (rng.random() < expected % 1)
		return values

	def merge(*groups: dict) -> dict:
		total: dict[str, int] = {}
		for group in groups:
			for key, value in group.items():
				total[key] = total.get(key, 0) + value
		return {f"minecraft:{key}": value for key, value in total.items() if value > 0}

	killed = {**amounts(MOBS, combat), **amounts(ANIMALS, farming)}
	blocks = amounts(BLOCKS, mining)
	logs = amounts(LOGS, (building + mining) / 2)
	crops = amounts(CROPS, farming)
	placed = amounts(PLACED, building)
	deaths = max(1, round(hours * death_rate))
	killed_by = dict.fromkeys(KILLERS, 0)
	for killer in rng.choices(list(KILLERS), weights=list(KILLERS.values()), k=round(deaths * 0.7)):
		killed_by[killer] += 1
	custom = {
		"play_time": hours * 72_000 + rng.randrange(72_000),
		"total_world_time": hours * 75_000,
		"time_since_death": rng.randrange(20_000, 900_000),
		"time_since_rest": rng.randrange(1_000, 70_000),
		"sneak_time": int(hours * 2_500 * rng.uniform(0.6, 1.4)),
		"jump": int(hours * 420 * rng.uniform(0.7, 1.3)),
		"leave_game": int(hours * 0.5) + 1,
		"drop": int(hours * 5 * rng.uniform(0.6, 1.4)),
		"mob_kills": sum(killed.values()),
		"player_kills": rng.randrange(int(combat * 4) + 1),
		"deaths": deaths,
	}
	for key, rates in CUSTOM.items():
		custom.update(amounts(rates, skill[key]))
	travel = {**amounts({k: v * KM for k, v in TRAVEL.items()}, 1), **amounts({k: v * KM for k, v in RIDES.items()}, exploring)}
	custom.update({f"{key}_one_cm": value for key, value in travel.items()})
	drops = {"cobblestone": blocks["stone"], "cobbled_deepslate": blocks["deepslate"], "dirt": blocks["dirt"] + blocks["grass_block"],
		"diamond": int((blocks["diamond_ore"] + blocks["deepslate_diamond_ore"]) * 2.1),
		"raw_iron": int((blocks["iron_ore"] + blocks["deepslate_iron_ore"]) * 2), "rotten_flesh": killed["zombie"],
		"bone": killed["skeleton"], "gunpowder": killed["creeper"], "ender_pearl": killed["enderman"] // 2,
		"elytra": amounts({"elytra": 0.006}, exploring)["elytra"]}
	return {
		"stats": {
			"minecraft:custom": merge(custom),
			"minecraft:killed": merge(killed),
			"minecraft:killed_by": merge(killed_by),
			"minecraft:mined": merge(blocks, logs, crops),
			"minecraft:crafted": merge(amounts(CRAFTED, building)),
			"minecraft:used": merge(placed, amounts(FOOD, 1), {"diamond_pickaxe": sum(blocks.values()), "diamond_sword": sum(killed.values())}),
			"minecraft:broken": merge(amounts(TOOLS, mining)),
			"minecraft:picked_up": merge(drops, logs, {"wheat": crops["wheat"]}),
			"minecraft:dropped": merge(amounts({"cobblestone": 6, "dirt": 3, "rotten_flesh": 1.5, "andesite": 1}, 1)),
		},
		"DataVersion": 0,
	}


def read_advancements(jar: zipfile.ZipFile) -> dict[str, str | None]:
	"""Visible advancements and their parents, parents first."""
	prefix = "data/minecraft/advancement/"
	parents = {}
	for name in sorted(jar.namelist()):
		if name.startswith(prefix) and name.endswith(".json"):
			body = json.loads(jar.read(name))
			if "display" in body:
				parents["minecraft:" + name[len(prefix):-5]] = body.get("parent")

	def depth(key: str) -> int:
		parent = parents.get(key)
		return 0 if parent not in parents else 1 + depth(parent)

	return {key: parents[key] for key in sorted(parents, key=lambda key: (depth(key), key))}


def player_advancements(rng: random.Random, profile: tuple, parents: dict[str, str | None]) -> dict:
	when: dict[str, datetime] = {}
	start = datetime(2026, 9, 1, 18, tzinfo=timezone.utc) + timedelta(hours=rng.uniform(0, 72))
	for key, parent in parents.items():
		if parent in parents and parent not in when:
			continue
		if parent in parents and rng.random() > profile[-1]:
			continue
		when[key] = when.get(parent, start) + timedelta(hours=rng.expovariate(1 / 60))
	return {
		key: {"criteria": {"demo": at.strftime("%Y-%m-%d %H:%M:%S +0000")}, "done": True} for key, at in when.items()
	}


def prepare_server(jar: zipfile.ZipFile) -> None:
	if SERVER.exists():
		shutil.rmtree(SERVER)
	SERVER.mkdir(parents=True)
	# Running this script means accepting the Minecraft EULA: https://aka.ms/MinecraftEULA
	(SERVER / "eula.txt").write_text("eula=true\n", encoding="utf-8")
	(SERVER / "server.properties").write_text(
		"server-ip=127.0.0.1\nserver-port=25598\nonline-mode=false\nlevel-type=minecraft\\:flat\nview-distance=2\n",
		encoding="utf-8",
	)
	write_json(SERVER / "config" / "mc-stats-webui.json", {
		"bind": "127.0.0.1",
		"port": PORT,
		"world": WORLD,
		"title": "Ranking",
		"slogan": "Live demo with made-up players.",
		"tagline": "by borrageiros",
		"windowTitle": "{page} - mc-stats-webui demo",
	})
	write_json(SERVER / "config" / "mc-stats-webui-names.json", {player_uuid(name): name for name in PLAYERS})
	parents = read_advancements(jar)
	for name, profile in PLAYERS.items():
		rng = random.Random(name)
		folder = SERVER / WORLD / "players"
		write_json(folder / "stats" / f"{player_uuid(name)}.json", player_stats(rng, profile))
		write_json(folder / "advancements" / f"{player_uuid(name)}.json", player_advancements(rng, profile, parents))


def fetch(path: str) -> bytes:
	with urllib.request.urlopen(API + path, timeout=30) as response:
		return response.read()


def wait_for_mod(server: subprocess.Popen) -> None:
	deadline = time.monotonic() + START_TIMEOUT
	while time.monotonic() < deadline:
		if server.poll() is not None:
			raise SystemExit("The demo server stopped before the mod was ready")
		try:
			fetch("/api/health")
			return
		except (urllib.error.URLError, OSError):
			time.sleep(1)
	raise SystemExit("The demo server did not start in time")


def quote(value: str) -> str:
	return urllib.parse.quote(value, safe="")


def crawl() -> dict[str, bytes]:
	"""Every API response the UI can ask for, by path."""
	index = json.loads(fetch("/api"))
	responses = {path: fetch(path) for path in index.values()}
	players = json.loads(responses["/api/players"])["players"]
	if len(players) != len(PLAYERS):
		raise SystemExit(f"Expected {len(PLAYERS)} demo players, the mod returned {len(players)}")
	catalog = json.loads(responses["/api/leaderboards"])
	advancements = json.loads(responses["/api/advancements"])["advancements"]

	used = set()
	for file in (SERVER / WORLD / "players" / "stats").glob("*.json"):
		for group, values in json.loads(file.read_text(encoding="utf-8"))["stats"].items():
			used.update((group.removeprefix("minecraft:"), key) for key in values)
	unknown = sorted(f"{group}/{key}" for group, key in used if key not in catalog["vanilla"][group])
	if unknown:
		raise SystemExit(f"Demo stats that do not exist in this Minecraft version: {', '.join(unknown)}")

	paths = ["/api/advancements/most"]
	paths += [f"/api/players/{quote(player['name'])}" for player in players]
	paths += [f"/api/leaderboards/{quote(board['id'])}" for board in catalog["boards"]]
	# Boards where nobody has a score are left out: the UI works those out from the player profiles
	paths += [f"/api/leaderboards/{group}/{quote(key)}" for group, key in sorted(used)]
	paths += ["/api/advancements/" + "/".join(map(quote, item["id"].replace(":", "/").split("/"))) for item in advancements]
	with ThreadPoolExecutor(4) as pool:
		responses.update(zip(paths, pool.map(fetch, paths)))
	return responses


def run_server(mc: str) -> dict[str, bytes]:
	gradlew = str(ROOT / ("gradlew.bat" if WINDOWS else "gradlew"))
	server = subprocess.Popen(
		[gradlew, "runDemoServer", f"-Pmc={mc}", "--console=plain"], cwd=ROOT, stdin=subprocess.PIPE, text=True
	)
	try:
		wait_for_mod(server)
		return crawl()
	finally:
		if server.poll() is None:
			server.stdin.write("stop\n")
			server.stdin.close()
			try:
				server.wait(timeout=90)
			except subprocess.TimeoutExpired:
				server.kill()


def build_site(base: str, responses: dict[str, bytes], jar: zipfile.ZipFile) -> None:
	env = {**os.environ, "VITE_DEMO": "1", "BASE_PATH": base}
	yarn = ["cmd", "/c", "corepack", "yarn"] if WINDOWS else ["corepack", "yarn"]
	subprocess.run([*yarn, "build"], cwd=WEB, env=env, check=True)
	for path, body in responses.items():
		# Same naming as apiUrl() in web/src/lib/paths.ts
		file = SITE / (path.lstrip("/").replace("%3A", "_") + ".json")
		file.parent.mkdir(parents=True, exist_ok=True)
		file.write_bytes(body)
	for name, profile in PLAYERS.items():
		write_skin(name, profile[0], jar)
	print(f"Demo site ready in {SITE} ({len(responses)} API responses)")


def write_skin(name: str, slim: bool, jar: zipfile.ZipFile) -> None:
	"""Answer like Mojang's profile API, which the mod proxies under /mojang."""
	key = name.lower()
	skin: dict = {"url": f"http://textures.minecraft.net/texture/{key}.png"}
	if slim:
		skin["metadata"] = {"model": "slim"}
	textures = base64.b64encode(json.dumps({"textures": {"SKIN": skin}}).encode()).decode()
	player = player_uuid(name)
	write_json(SITE / "mojang" / "session" / "minecraft" / "profile" / player, {
		"id": player.replace("-", ""),
		"name": name,
		"properties": [{"name": "textures", "value": textures}],
	})
	image = SITE / "mojang" / "textures" / "texture" / f"{key}.png"
	image.parent.mkdir(parents=True, exist_ok=True)
	image.write_bytes(jar.read(f"assets/minecraft/textures/entity/player/{'slim' if slim else 'wide'}/{key}.png"))


def serve(base: str, port: int) -> None:
	"""Local server that resolves paths like GitHub Pages does."""

	class Handler(http.server.SimpleHTTPRequestHandler):
		def translate_path(self, path: str) -> str:
			clean = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
			if not (clean + "/").startswith(base + "/"):
				return str(SITE / "missing")
			file = (SITE / clean[len(base):].strip("/")).resolve()
			if not file.is_relative_to(SITE):
				return str(SITE / "missing")
			if file == SITE:
				return str(SITE / "index.html")
			page = file.with_name(file.name + ".html")
			return str(page if not file.is_file() and page.is_file() else file)

		def send_error(self, code, message=None, explain=None):
			if code != 404:
				return super().send_error(code, message, explain)
			body = (SITE / "404.html").read_bytes()
			self.send_response(404)
			self.send_header("Content-Type", "text/html; charset=utf-8")
			self.send_header("Content-Length", str(len(body)))
			self.end_headers()
			if self.command != "HEAD":
				self.wfile.write(body)

		def log_message(self, *args):
			pass

	print(f"Demo on http://localhost:{port}{base}/ (Ctrl+C to stop)", flush=True)
	try:
		http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
	except KeyboardInterrupt:
		pass


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	parser.add_argument("--base", default="", help="path the site is served from, e.g. mc-stats-webui")
	parser.add_argument("--serve", action="store_true", help="serve the result on localhost")
	parser.add_argument("--serve-only", action="store_true", help="serve the last build; pass the same --base")
	parser.add_argument("--port", type=int, default=4173)
	args = parser.parse_args()
	# Given without the leading slash because Git Bash turns "/name" into a Windows path
	folder = args.base.strip("/")
	base = f"/{folder}" if folder else ""
	if not args.serve_only:
		mc = gradle_property("mc")
		gradlew = str(ROOT / ("gradlew.bat" if WINDOWS else "gradlew"))
		# Also downloads the client jar and the web dependencies that the steps below need
		subprocess.run([gradlew, "classes", f"-Pmc={mc}", "--console=plain"], cwd=ROOT, check=True)
		with zipfile.ZipFile(default_jar(mc)) as jar:
			prepare_server(jar)
			build_site(base, run_server(mc), jar)
	if args.serve or args.serve_only:
		serve(base, args.port)


if __name__ == "__main__":
	main()
