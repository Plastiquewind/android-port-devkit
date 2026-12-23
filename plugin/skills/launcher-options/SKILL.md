---
name: launcher-options
description: "Decide and implement which settings a port's launcher offers: the options in android/port.json (page, type, default, texts, which distributions), what the launcher already provides and must not be duplicated, a baseline set for Direct3D 9 ports (render resolution, graphics preset, frame rate limit, FPS counter, language, touch sensitivity, crash monitor), how the game reads each value, how defaults are measured, and the settings menu over the running game (app.overlayMenu) that every port needs for its first release: which settings go in, how they take effect at once, how it is tested. Use when the user asks which settings the launcher should have, wants to add, change or remove a setting, wants the overlay menu in a port, asks why a setting does nothing, or when a port reaches its first playable build. Changes to the launcher's own code are a shared change, covered at the end."
---

# Launcher options

The launcher is shared; what differs per game is data in `android/port.json` (`ext/android-port-launcher/docs/INTEGRATION.md`
has the full field reference). A setting is a promise to the player, so each one needs three things: a real effect in
the game, a default that was measured, and a text a player understands. Run from the game repository's root.

## 1. What the launcher already gives, so you do not repeat it

Game files (folder or ZIP) and distributions, the renderer choice with the Vulkan probe and its reasons, cleanup of
unused files, texture conversion (when the game provides a backend), update checks, the launcher's own language,
Diagnostics and About, a "Skip intro movies" switch (`distributions[].intro`). Options are for the rest.

The cleanup removes only what `cleanup.categories` lists. Look at the installed game's folder and list what the
port never reads: in a 32-bit port the Windows programs and DLLs (every image is linked into the library), a
multiplayer or online game the port does not run, editors, installers and redistributables. Before listing a folder,
start the game once with the verbose log (an empty `verbose` file in userdata, removed afterwards) and check that it
opens no file in it; a part's `marker` and `required` must not name anything a category removes.

## 2. A baseline for these ports

Offer a setting only if the game can honour it and the player can feel it. Start from this list and cut:

| Page | Option | Type and default | Why, and how to choose the default |
| --- | --- | --- | --- |
| display | Render resolution | `choice`: the game's own, then a few heights (for example 540, 720, 900, 1080) | The biggest performance lever. Default to the largest height that holds the frame cap on the priority device from the README, measured with `perf-profile` (`measure_frames`), not guessed |
| display | Graphics quality | `choice`: "as set in the game", low, medium, high | Only when the game's config files can be driven (shadows, AO, blur, reflections). Applied at each start; first choice leaves the game's own file alone |
| display | Frame rate limit | `choice`: 30, 40, 45, 60, "screen maximum" | Steadier pacing, less heat. Never above the screen's rate. A cap the refresh rate cannot divide evenly (45 on a 60 Hz screen) judders: say so in the hint or leave it out. Default 60 |
| display | FPS counter | `choice`: off, frames, frames and times | Reporters quote it; the template already ships it |
| game | Game language | `choice` with the game's own language codes | Text and speech of the game, separate from the launcher's language. Only if the game ships several |
| controls | Touch camera sensitivity | `range` (percent, step 5 or 25) | Only with on-screen controls; players ask for it first. The maximum must feel fast enough: test the top value |
| controls | Button or UI scale | `choice` | Only if the game draws prompts the touch player must hit |
| diagnostics | Crash monitor | `bool`, off | A second process costs memory; offer it, do not force it |

Leave out: anything per device that the launcher can decide itself (the renderer, texture format), developer-only
switches (keep those as files in the userdata folder or environment variables, documented in the game's notes), and
any setting nobody can notice. Fewer, clearer options beat a long list: five pages already exist
(`game`, `display`, `controls`, `diagnostics`, `about`).

Ask the user to approve the list before writing it; show for each option what it changes in the game. That approval is
enough for options of the existing kinds.

## 3. Write them in `port.json`

```json
{
  "key": "fps_limit",
  "page": "display",
  "type": "choice",
  "default": "60",
  "title": { "en": "Frame rate limit" },
  "hint":  { "en": "A lower limit gives steadier pacing and less heat. Never above the screen's refresh rate." },
  "choices": [ { "value": "30", "title": { "en": "30 fps" } }, { "value": "60", "title": { "en": "60 fps" } } ]
}
```

- `key` is `[a-z0-9_]+`. Types: `bool`, `choice` (more than three choices become a list in a dialog), `range` (`min`,
  `max`, `step`, `unit`; the default must lie on the steps), `text`. `only` limits an option to distributions;
  `defaultMinRamGiB` makes a `bool` default to on only on phones with enough RAM; `arm64Only`.
- Give texts in every language the port lists in `app.languages` (a plain string or a map of `en`, `ru`, `de`,
  `pl`). The hint says what changes and what it costs, in a sentence; it states measured facts, not hopes.
- `hints.options` is the note under the options (for example that the game's other settings stay in the game).
- **Changing a default or a key** after a release changes what players already have: a new key starts at its
  default for everyone; keep old keys working or leave them unused, never repurpose one.

## 4. Make the game read them

An option does nothing until the game reads it:

- Java: `launch.option("key")` after `Launch.attach(this)` in the game's activity.
- Native: the environment variable `PORT_OPTION_<KEY>` (`ext/android-port-launcher/native/port_env.h`).
- Settings that rewrite the game's own config files (graphics preset, resolution) are applied by the game layer at each
  start; log what was written to the host log, so a report shows what ran.
- Options set in the launcher apply from the next start; the launcher says so. Never apply one by changing files while
  the game runs. What changes at once in the running game is section 6.

## 5. Check

```powershell
python ext/android-port-launcher/tools/launcher.py check --spec android/port.json
git grep -n "option(\"\|PORT_OPTION_" -- android
```

Every option key in `port.json` must appear in the grep, and every key in the grep in `port.json`. Then build,
install with the `device-loop` skill, change each option, start, and read the host log for the effect. Do one run at
each end of every range. A setting that has no visible or logged effect is removed, not left in.

## 6. The settings menu over the running game

Every port has this menu by its first release: the player changes settings without leaving the game, moves the
on-screen buttons, and opens it with a handle at the screen's edge, Android's Back or a held Select. The menu is shared
code (`OverlayMenu` in `ext/android-port-app`), so its look and behaviour are settled and need no plan or mockup of
their own; the list of settings in it is part of the list the user approves in section 2. The code to add, with an
example, is in `ext/android-port-launcher/docs/INTEGRATION.md`, "The overlay menu". Follow it; do not write another
menu.

**What it needs.** Shared repositories that have it: `OverlayMenu.java` in `ext/android-port-app`, `app.overlayMenu`
in the launcher's guide, and `nativeHold` in the host. Move the pins first when one is missing. The 64-bit host has no
`nativeHold` yet: for a 64-bit game that is a shared host change to make first. Tell the user, and do not turn the menu
on over a game that keeps running behind it.

**Which settings go in.** Only those that take effect at once; the menu has no "after the next start".

| Setting | In the menu | How it changes at once |
| --- | --- | --- |
| On-screen controls, their opacity, camera control | Yes | `TouchPad.apply` |
| The layout of the on-screen buttons | Yes | `TouchPad.Options.layouts` and `Host.pad`; the menu brings the editor |
| Frame rate limit | Yes | the host's `nativeFpsLimit`; a limiter of the game's own must allow the highest rate from the start |
| FPS counter | Yes | remove the `FpsOverlay` and add one for the new mode |
| Rumble | Yes, if the port has it | the port's own input code |
| Camera sensitivity | Yes, if the launcher offers it | the game layer, see below |
| Resolution, graphics preset, renderer, game language | No | they need a new start and stay in the launcher |

Without a word in `port.json` the menu lists the Controls page, `fps_limit` and `fps_counter`; `"overlay": true` or
`false` on an option decides otherwise. `live(key)` in the activity then drops what `apply` does not handle. Name only
settings there that really change in the running game, and leave none out silently: tell the user which ones the menu
lacks, and why.

**A setting of the game's own.** A value the game reads from a file at its start does not change by writing the file
again. Find where the running game keeps it and set it there from the game layer (`android/game`):

- The activity calls a native function that only stores the wanted value. The game's own thread picks it up at a safe
  point, once a frame for example, because the interface's thread must not write into the game's memory.
- Use the same formula as the code that writes the file, so the value is the same after a restart.
- Set it again when the game makes the object anew, as engines do on a map load.
- Check every address and size before writing, change nothing when something looks different, and log the outcome.

**Test it on the device** (`device-loop`). Copy the saves to the PC first and compare them afterwards: walking a few
steps can trigger an autosave.

1. The game stands still behind the menu (no new frames, no sound) and goes on afterwards, also after Home and back
   with the menu open, and with every renderer the port offers.
2. It opens and closes by swipe, Back and held Select. A short Select still reaches the game.
3. Nothing leaks into the game: press every button and move both sticks with the menu open, hold a button and a stick
   while it opens and while it closes, and tap where the on-screen buttons are. See first what each does with the menu
   closed, or a missing effect proves nothing.
4. Each setting takes effect at once, shows in the launcher afterwards, and still holds after a restart.
5. Touch alone and gamepad alone are both enough, and the texts fit in every language the launcher offers.
6. On a phone or an emulator, Back opens it with gesture and with button navigation. In a full-screen game Android
   spends the first swipe on showing its bars, so Back takes two steps there; that is not a fault.

Put back every setting the test changed.

## 7. When the launcher itself has to change

A new page, a new kind of control or another change to how the launcher looks or behaves is planned first:
`plan-feature`, with a mockup, before any code.

A new option type, a new page, a new setting shape or a launcher text is a shared change under
`ext/android-port-launcher/` (its `CLAUDE.md` rules: Java 8, no AndroidX, strings in all four languages, the
selfcheck in `tests/LauncherSelfcheck.java` extended, no game names, committed inside that submodule, then its new pin in the game).
Run `python ext/android-port-launcher/tests/run_tests.py` before committing. Pushing the launcher
repository is the user's decision, and goes before the game's pin is pushed.
