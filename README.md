# ⛏️ mc-stats-webui

**Live competitive rankings for your Minecraft survival server.**

A **Fabric server mod** that embeds a small web UI + API. Players open it in a browser — no client mod needed.

![Ranking home screenshot](screenshots/screenshot.png)

## 🎮 [LIVE DEMO](https://borrageiros.github.io/mc-stats-webui/)

## 📸 [MORE SCREENSHOTS](screenshots/README.md)

## ✨ Features

- 🏆 Home podium with **Champion**, **Most dedicated**, and **Most efficient** crowns
- 🥇 Vanilla advancements: who has the most, who unlocked a specific one, and a player’s full list
- 🆚 Side-by-side player compare
- 📊 Leaderboards for the whole vanilla stats catalog (custom, mined, killed, …)
- 🧮 Transparent scoring (“How we rank”) — farms inflate some boards on purpose
- 🌐 UI in **English / Español / Français** · light / dark / system theme
- 🏷️ Branding via `config/mc-stats-webui.json` (title, slogan, tagline, window title, bind, port)
- ⚡ In-memory stats cache (see below)

## 🧠 Stats cache

On world start the mod loads every player stats file into RAM. The API serves that snapshot — it does not re-scan the disk on each request.

When a connected player gains stats, their UUID is marked dirty. Every ~15 s (and before each API snapshot) dirty players are flushed with vanilla `save()`, then that one entry is reloaded into the cache. Offline players drop out of the dirty set and reload from disk if needed.

| URL | What |
| --- | --- |
| `http://localhost:25580/` | Web UI |
| `http://localhost:25580/api/players` | JSON API |

More detail: [endpoints](docs/endpoints.md) · [stats & champion](docs/stats-analysis.md)

## 🛠️ Development

**Needs:** Java 25 · Node 24+ · [Yarn via Corepack](https://yarnpkg.com/corepack) · Python 3 · Fabric 26.1, 26.2 or 26.3

```bash
./gradlew extractMcTextures   # once, and after switching Minecraft version
cd web
corepack yarn install
corepack yarn dev
```

UI: `http://localhost:5173` (proxies `/api` → `25580`)

```bash
./gradlew build               # default version (mc in gradle.properties)
./gradlew build -Pmc=26.1     # one specific version
python scripts/build_all.py   # every version
```

Jars end up in `build/libs/`, one per Minecraft version.

Each supported version has a file in `versions/`. Code that differs between versions lives in `src/compat/`; everything else is shared. To release, set `mod_version` in `gradle.properties` and push one tag per Minecraft version, such as `v1.2.2+26.1`: GitHub Actions builds that version and publishes its release.

### Demo site

`scripts/demo.py` runs the real mod on a throwaway server with made-up players, saves its API responses as static files and builds the same UI on top, so the demo always matches the mod. Running it accepts the [Minecraft EULA](https://aka.ms/MinecraftEULA).

```bash
python scripts/demo.py --serve   # http://localhost:4173
```

On every push to `main`, GitHub Actions publishes it to GitHub Pages (set **Settings → Pages → Source** to *GitHub Actions* once). In the UI, build links and asset URLs with `withBase()` from `web/src/lib/paths.ts`: the demo does not live at the site root.

The SvelteKit UI is built static and shipped **inside the JAR**.

## 📄 License

[MIT](LICENSE). Minecraft textures and other game assets belong to Mojang and are not covered by it.
