# android-port-devkit

The development kit for Android ARM64 ports of statically recompiled 32-bit and 64-bit Windows Direct3D 9 games: a
Claude Code plugin with the working procedures, the architecture and the hard-won pitfalls, next to the exact shared
code they describe. A game's x86 code is lifted to C, compiled for ARM64 together with a Win32 / Direct3D 9 host, and
packaged with a launcher into an APK; no x86 emulator runs on the phone.

| Path | What |
| --- | --- |
| `plugin/` | The Claude Code plugin: `.claude-plugin/plugin.json`, its skills under `skills/` and its subagents under `agents/` (below) |
| `.claude-plugin/marketplace.json` | This repository is its own plugin marketplace, listing `plugin/` |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How lifted code, game layer, host, native libraries, launcher and app fit and talk: processes, JNI, threads, the guest CPU model, the host lock, rendering, audio, userdata |
| [docs/PITFALLS.md](docs/PITFALLS.md) | Lessons from the first ports: device and data safety, Turnip, memory order, locks, lifting, launcher, measuring |
| `ext/` | The six shared repositories as git submodules (below) |

## The shared repositories

| Folder | Repository | Role |
| --- | --- | --- |
| `ext/android-win32-d3d9-host` | [android-win32-d3d9-host](https://github.com/Plastiquewind/android-win32-d3d9-host) | The Win32 / Direct3D 9 host the lifted code calls |
| `ext/android-port-native-libs` | [android-port-native-libs](https://github.com/Plastiquewind/android-port-native-libs) | DXVK with its Android WSI and bridge, Mesa Turnip, an optional PanVK driver for Mali GPUs, vkd3d-shader, OpenAL Soft |
| `ext/x86-recomp-lifter` | [x86-recomp-lifter](https://github.com/Plastiquewind/x86-recomp-lifter) | The x86-to-C lift and the passes over the lifted code |
| `ext/android-port-launcher` | [android-port-launcher](https://github.com/Plastiquewind/android-port-launcher) | The launcher |
| `ext/android-port-app` | [android-port-app](https://github.com/Plastiquewind/android-port-app) | Shared Java of the game's activity |
| `ext/android-port-build` | [android-port-build](https://github.com/Plastiquewind/android-port-build) | Build, packaging and device tools |

A new port starts from [android-port-template](https://github.com/Plastiquewind/android-port-template), which holds the
same repositories. Here they are for reading, for the skills to point at, and for working on the shared code itself:
commit inside `ext/<name>/` (each is a checkout of its repository; `git -C ext/<name> switch main` first), push it to
that repository, then commit the new pin here. Clone with `--recursive`, and update them with

```powershell
git clone --recursive <url>                    # a fresh clone, with the shared repositories
git submodule update --init                    # an existing clone, after a pull that moved or added a pin
git submodule update --remote ext/<name>       # move one shared repository to its latest main
git add ext/<name>; git commit -m "ext/<name>: <what the new pin brings>"
```

## The skills

Each skill is a procedure built on the shared repositories' actual commands and paths, run from a game repository's
root (the one that holds them under `ext/`). None holds anything about a particular game: each reads the game's names
(package, library, log files) from its `android/game/port_game.h`, `android/game/build.json` and manifest.

| Skill | What it does |
| --- | --- |
| `check-existing-ports` | Before a port starts: search the user's repositories, GitHub, other hosts and forums for ports, recompilations and engine reimplementations of the same game, and report a verdict for the user to decide on |
| `new-port` | From the template to a first APK with no game lifted: names, `port_game.h`, `build.json`, `port.json`, `local.json`, `tools/check_toolchain.py` |
| `analyze-and-lift` | pcrecomp analysis, `augment_catalog`, `gap_seeds`, `config/modules.json`, catalogs, a lift driver around `lift_game`, `make_pe_tables`, the call-protocol and x87 passes |
| `device-loop` | Free-space check, `adb install -r --no-incremental`, never uninstall, start through the launcher, read the host log, crash journal and logcat |
| `triage-crash` | Crash journal and host log, guest function to `sub_XXXXXXXX`, host PC symbolized against the unstripped library, the usual causes in order |
| `relift-function` | Regenerating single bodies after a lifter or input fix, protocol summaries after a re-lift, wraps of lifted functions in the game layer |
| `implement-win32-api` | A host shim that answers as Windows does, its C fixture, a Windows oracle, the host lock rules, `check_host_generic.py` |
| `try-changes` | Changes from a fork or an experiment: risk of each change first, `try/` branches in every repository it touches, branch builds tested against main on the same save and renderer (long runs for timing changes), merge only with the user's OK, bisecting a regression by repository and change |
| `perf-profile` | Thermal state, `measure_frames`, `profile_cpu`, the `[gates]` lock report, `gpu_passes` with Turnip traces, Turnip flags, the PanVK switches on Mali GPUs |
| `plan-feature` | Before a new feature is built: read, write a short plan, draw a mockup of anything visible, and start only after the user approves both; who plans and who builds |
| `release` | The version suggested from what changed since the last release, versionCode, the release keystore (`PORT_KEYSTORE`), the GitHub release, `update.json` |
| `first-release` | From a port that reaches its main menu to its first release: the checklist (playthrough, input, offline menus, languages, launcher, the settings menu over the game, memory order, performance, diagnostics, going public, release) with an exit check and the skill for each step, and an audit of the port against it |
| `go-public` | When the first playable Android version runs: the port's README, the issue forms and workflows (from the skill's `assets/`), then making the repository public with the user's yes |
| `launcher-options` | Which settings the launcher offers: the `port.json` options by page with measured defaults, what the launcher already provides, how the game reads each value, the settings menu over the running game that every port needs, the experimental PanVK renderer for Mali GPUs, when the launcher itself must change |
| `launcher-art` | Theme, Play button, background, app and notification icon and the splash shown while the game loads; drawn or composed at build time so no game art is committed; previews of how each screen shape and icon mask crops them; the `.nomedia` rule for images on shared storage |
| `steam-integration` | Steam Cloud saves, the download from the player's Steam library and the Steam name in the game: whether the game qualifies, `app.steam` in `port.json`, the Steam shims, tests that cannot damage the player's cloud saves |
| `triage-issues` | Pull the GitHub issues, analyze them (form fields, diagnostic report, attached save), find duplicates in issues and backlog tickets, and make tickets in the project or the shared backlog.md with drafted replies |
| `reply-to-issue` | Draft a reply, label or closure; publish it only after the user approves the exact text |
| `sync-issues` | Compare issue states with the tickets made from them and bring them in line both ways, writing to GitHub only with approval |
| `orchestrate` | Which Claude model each phase needs (Opus for a first lift and device run, unexplained crashes and lifter or host design; Sonnet for routine work; Haiku for lookups), what goes to which subagent, the brief, what is never delegated, one writer per device and repository, escalation |

## The subagents

The main session orchestrates; these do bounded pieces and report back, each on the model its work needs. They are
called by name through the Agent tool; the `orchestrate` skill says when.

| Agent | Model | What it does |
| --- | --- | --- |
| `port-scout` | Haiku | Read-only lookups: address to module and `sub_XXXXXXXX`, call sites, config values, saved logs |
| `device-runner` | Sonnet | One `device-loop` pass: install, start, collect logs into `build/crash/<date>/`, summarise |
| `port-builder` | Sonnet | One bounded change with its test (a shim, a re-lift, a launcher option); commits on a branch, never pushes |
| `perf-runner` | Sonnet | `perf-profile` measurements and A/B comparisons; returns the report table |
| `crash-analyst` | Opus | `triage-crash` from collected evidence to a cause with evidence and a proposed fix; read-only |
| `change-reviewer` | Sonnet | Reviews a diff against the shared repositories' rules; one line per finding |

## Install

In Claude Code, from anywhere:

```
/plugin marketplace add Plastiquewind/android-port-devkit
/plugin install android-port-devkit@android-port-devkit
```

Or for one session from a local clone: `claude --plugin-dir <path to android-port-devkit>/plugin`.

Port repositories do not need this by hand: the template's `.claude/settings.json` adds this marketplace and
enables the plugin, so Claude Code offers to install it on the first session in a port made from the template.

## License

GPL-3.0-or-later (`LICENSE`). The shared repositories keep their own licenses and notices.
