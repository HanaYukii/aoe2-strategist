# AoE2 Strategist

English | [繁體中文](README.zh-TW.md) | [简体中文](README.zh-CN.md)

*Know your opponent, know yourself.*

**See your opponents' Elo and civilization bonuses on a second screen while you play.**

A desktop companion for Age of Empires II: Definitive Edition. It detects matches from local replay headers and puts build orders, unit counters and tactical reminders beside the game.

### [Download for Windows](https://github.com/HanaYukii/aoe2-strategist/releases/latest/download/aoe2-strategist.exe)

Windows 64-bit. No Python installation required. Primarily tested with the Steam version of AoE2 DE.

[Release notes](https://github.com/HanaYukii/aoe2-strategist/releases) · [Report an issue](https://github.com/HanaYukii/aoe2-strategist/issues)

English and Traditional Chinese are included from v0.4.0.

## Know your opponent from the start

See **current 1v1 and team-game Elo, civilization bonuses and unique technologies** without opening another website. Ratings reflect the time of lookup, not the historical match rating.

In team games a **Team bonuses** tab opens first: your team and the opponents side by side, with every player's civilization, team bonus and each team's average rating. Click a civilization to open that player's tab.

![Opponent ratings and civilization bonuses — Traditional Chinese example](docs/images/opponent-elo.png)

![Team bonuses and average ratings side by side — Traditional Chinese example](docs/images/team-bonuses.png)

## Get started

1. Open the app, confirm your game and recording folders, and select your player identity.
2. Choose `en` for English, `tw` for Traditional Chinese or `zh` for Simplified Chinese in Settings, then restart. Existing users keep their saved language; first-time users default to their system language where supported.
3. Start a recorded game. The app detects the new replay and displays the match.
4. Switch between **Match, Opening, Tactics, Map tips and Build library**.

The window prefers a secondary display and remembers its position. You can keep it on top, adjust text size and collapse the match list. It does not register gameplay hotkeys.

## Build orders and quick references

- **45 build orders** in English, Traditional Chinese and Simplified Chinese, with civilization and map recommendations. Search common strategy names, switch builds and click a step to mark your place.
- **Tactical cards** for worker allocation, upgrades, army transitions and extra TCs. Roman guides separate Feudal, Castle and Imperial play, with branches against archers, cavalry archers and knights.
- **Arena defense guides** for castle drops and tower rushes, plus a Burgundian economy reference.
- **Naval quick reference** for ship counters, dock defense and upgrade priorities. Open it from the match header on supported water maps or from the build library.
- **28 map guides** covering unusual starts, food sources, fishing, defensive adjustments and team-game coordination.
- **Default opening card** on every page, matched to your civilization and map: key timings, farm rules and early upgrades. Without a card of its own, a civilization gets the map's default, taken from the most common opening of strong players there. A map without data says so.

Counts and timings are practical starting points, not mandatory thresholds. Adapt to scouting, pressure and your economy.

![English opening table and gameplay reminders](docs/images/opening-en.png)

![Roman tactical branches — Traditional Chinese example](docs/images/roman-reference.png)

![Naval quick reference — Traditional Chinese example](docs/images/naval-reference.png)

Guides are bundled for offline use. Optional local videos/PDFs are not included or required.

## Data and limitations

- Civilization and unit descriptions come from your installed game. The app also lists unique/regional unit counters from the game's descriptions; it does **not** detect the opponent's live army.
- Settings and recordings stay local. Optional rating lookup sends player profile IDs to the official leaderboard API.
- With rating lookup on, recent matches are colored by result from the official match history (green win, red loss, with the rating change for ranked games). Local matches appear first and colors follow; if the lookup is off or unavailable, the list still shows without them.
- The app reads replay headers, not game memory. It does not currently provide automatic post-game reviews, live worker allocation or duration analysis.
- Screenshots show the Windows app in Traditional Chinese with finished games loaded from their recordings; the English one is an older macOS preview. Tactical content is bundled reference material, not analysis inferred from the displayed game.
- This is an unofficial community tool. The Windows executable is unsigned.

[Development, offline preview and packaging](opponent-civ/README.en.md)
