---
name: first-release
description: "The checklist from a port that reaches its main menu to its first public release: a playthrough smoke test, gamepad and touch input, offline menu cleanup, languages and audio-language fallback, launcher options and art, the settings menu over the running game, memory-order and performance checks, storage cleanup, going public and the release itself, each step with its exit check and the skill that does it. Use when a port first reaches its main menu, when the user asks what is left before a first release, what the next step is, or for a checklist or plan to a first playable build; also to audit a port against the list and make backlog tickets from what is missing."
---

# First release: from the main menu to v0.1.0

Reaching the main menu proves the lift and the host; it does not make a game a player can use. This list is what the
earlier ports did between that point and their first release, in the order that worked. Steps 1 and 2 decide whether
the game is playable at all and come first; steps 3 to 8 are independent of each other and can be done in any order
or in parallel; steps 9 and 10 come last and publish, so each of their outward steps needs the user's yes.

Run from the game repository's root. Take the game's names from `android/game/port_game.h`,
`android/game/build.json`, `android/port.json` and the manifest.

## 0. Audit the port against the list

Before doing anything, find out which items are already done: read `git log --oneline`, the game layer
(`android/game/*.c`, `build.json` wraps), `android/port.json` (`app.languages`, `app.github`, `app.adrenoOnly`,
`app.overlayMenu`, `app.steam`, `options`, `theme`), and whether `README.md`, `.github/ISSUE_TEMPLATE/` and `keys/release.jks`
exist. Report each step below as done, partly done (say what is missing) or not started. Another port on the same
machine that already released is the best reference for how a step looked in practice: read its history for the same
step, but copy nothing game-specific into shared code.

A step that needs something new for the player, rather than a fix or a setting from the baseline, goes through
`plan-feature` first: a plan, a mockup of what is visible, and the user's approval before any code.

If the user wants the list tracked, make one backlog.md ticket per open step in the port's own backlog (the
`backlog` CLI or MCP server, as `triage-issues` describes; check it serves this repository first), after the user
agrees to the list. A port's local backlog is usually kept out of git; follow what the repository already does.

## 1. Smoke test a playthrough

Start a new game and play the first section on the device (`device-loop`): the opening movies and in-engine
cutscenes, sound and music, physics, a checkpoint or save, quitting to the menu, loading that save, and a second
start of the app that finds it. Note every crash, hang, missing sound or rendering fault; each crash goes through
`triage-crash` before anything else on this list.

Exit check: a new game, a save and a load work twice in a row on the main renderer, with no crash journal.

## 2. Input

- **Gamepad.** The host's XInput controller 0 gets the Android gamepad (`nativeGamepad`); check every button, both
  sticks and triggers, in menus and in play, and rumble if the game uses it (`nativeRumble`).
- **Touch.** The shared app's `TouchPad`, `SwipeCamera` and `Gamepads` give an on-screen pad with the camera on a
  virtual right stick or on swipes, hidden while a controller is in use. The game layer's `port_game_state` hook
  says when the game is in play, in a menu, paused or in a movie, which decides when the pad shows: usually only
  during play, not in the main or pause menu, and it must come back after quitting to the menu and starting again.
- **Menus by touch.** Menus take taps (`UiTouchInput`); button prompts that name a key or pad button should be
  tappable, or at least not name keys the player does not have.

Exit check: the smoke test of step 1 can be played with a controller alone and with touch alone.

## 3. Menus that work offline

Remove or skip what cannot work in the port: online sign-ins and the waits or dialogs they cause, marketing tickers
and in-game store entries, multiplayer entries the port does not support, "quit to desktop" wording (the player
quits the game, not a desktop). These are game-layer changes (wraps or text overrides), never shared code. Check
every language the port offers, since menu texts are per language.

Exit check: the main menu, the pause menu and the options menu show nothing that leads nowhere.

## 4. Languages

- **The launcher's languages are not the game's.** Every port's launcher offers all four it knows, `en`, `ru`, `de`
  and `pl`, whatever the game speaks: `app.languages` in `android/port.json` lists them all, and every text there has
  all four. With only one language listed the launcher hides its language choice, "System" included, and nothing
  else says so. The same goes for the texts of the port's own Java: the messages of `GameActivity` and the crash
  monitor's window.
- **The game's languages:** list the ones the installed game really has (its localisation folders and voice banks).
  When there are several, the launcher offers them as an option of its own (`launcher-options`, "Game language").
- Text and voice can be separate: when the chosen language has no voice banks in the player's installation, fall
  back to the game's default voice language instead of starting silent or crashing.

Exit check: About shows "Language: System", and the launcher, the crash window and the settings menu over the game have
no English text left in the other three (names aside); each offered game language starts, with its text and with
voice or the fallback.

## 5. Launcher options and look

- Options: `launcher-options` (the baseline set for Direct3D 9 ports, defaults measured on the device).
- **The settings menu over the running game** (`app.overlayMenu`): required, not an extra. `launcher-options`,
  section 6, says what it needs, which settings go in and how it is tested. When the port's pins are
  too old to hold the game behind the menu, moving them is open work before the release: tell the user early.
- Theme, app icon, notification icon, backdrop and loading splash: `launcher-art`, with its crop sheets looked at for
  every screen shape. The notification icon is the port's own, not the template's triangle (`launcher-art`, section 3).
- The cleanup categories (`cleanup.categories`, described in `launcher-options`): what in the installed game
  folder the port never reads, such as Windows-only programs, redistributable installers or an online-only game.
- Steam (`app.steam`: cloud saves, download, the player's name) is optional and never holds up a first release. When the
  user wants it, `steam-integration` says whether the game qualifies and how it is tested.
- The PanVK renderer for Mali GPUs is optional and experimental too: `launcher-options`, section 7.

Exit check: every option has a visible effect in the game, the menu opens over the running game and passes the test
list in `launcher-options`, and the launcher no longer shows the template's look.

## 6. Memory order and threads

Look for the engine's lock-free queues between threads, above all a render command ring between the game thread and
the render thread: on ARM they need acquire and release fences that x86 gave for free (`docs/PITFALLS.md`, "x86 store
order is not ARM's"). The signature is a rare crash in a render or worker thread reading a just-published object.
Fix the publisher and consumer with game-layer wraps (`build.json`), and keep any game setting the port inherited
from another port only if this game is shown to need it.

Exit check: an hour of play with no crash in a worker or render thread.

## 7. Performance

`perf-profile` on the main renderer and a demanding scene, with thermal state: frame time, the CPU profile, the
`[gates]` lock report. Fix what is clearly the port's own cost (host lock contention, a hot shim); record the rest
in the backlog. The first release does not need to be fast, but it needs a frame rate limit and preset defaults that
hold on the test device (they feed the defaults in step 5).

Exit check: measured numbers for the default settings, written into the ticket or the release notes.

## 8. Diagnostics a player can send

Check that the crash monitor shows and that the diagnostic report it builds holds the host log, the crash journal and
the device facts, so an issue from a player is actionable. This is shared code; if something is missing, it is a
shared change (`launcher-options`, last section).

Exit check: a forced crash on the device produces a report that `triage-crash` can work from.

## 9. Go public

`go-public`: the port's README with its Status and priorities section and the test device, the issue forms and
checks, `app.github` set so the launcher can check for updates, `app.adrenoOnly` if the port supports only Adreno,
the release keystore. Making the repository public is the user's decision.

## 10. The first release

`release`: the version (`v0.1.0` unless the user chooses otherwise), the versionCode, a build signed with the
release keystore, the GitHub release with the APK and `update.json`. Tagging, pushing and publishing each need the
user's yes.
