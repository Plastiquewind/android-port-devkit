---
name: launcher-options
description: "Decide and implement which settings a port's launcher offers: the options in android/port.json (page, type, default, texts, which distributions), what the launcher already provides and must not be duplicated, a baseline set for Direct3D 9 ports (render resolution, graphics preset, frame rate limit, FPS counter, language, touch sensitivity, crash monitor), how the game reads each value, how defaults are measured, and the settings menu over the running game (app.overlayMenu) that every port needs for its first release: which settings go in, how they take effect at once, how it is tested. Use when the user asks which settings the launcher should have, wants to add, change or remove a setting, wants the overlay menu in a port, asks why a setting does nothing, or when a port reaches its first playable build; also to add the experimental PanVK renderer for Mali GPUs. Changes to the launcher's own code are a shared change, covered at the end."
---

# Launcher options

The launcher is shared; what differs per game is data in `android/port.json` (`ext/android-port-launcher/docs/INTEGRATION.md`
has the full field reference). A setting is a promise to the player, so each one needs three things: a real effect in
the game, a default that was measured, and a text a player understands. Run from the game repository's root.

## 1. What the launcher already gives, so you do not repeat it

Game files (folder or ZIP) and distributions, the renderer choice with the Vulkan probe and its reasons, cleanup of
unused files, texture conversion (when the game provides a backend), update checks, the launcher's own language,
Diagnostics and About, a "Skip intro movies" switch (`distributions[].intro`), and with `app.steam` the Steam Cloud card
and the download from Steam (`steam-integration`), which need no options of their own: signing in turns the sync on.
Options are for the rest.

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
| display | Graphics quality | `choice`: game default, low, medium, high, and "custom" when the game has no graphics menu of its own | Only when the game's config files can be driven (shadows, AO, blur, reflections). "Custom" shows the separate settings (section 3, `shownWhen`). Applied at each start; the first choice brings back the values the game came with (section 4) |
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

**Look at the game's own menu first.** What the game offers there stays there. When its menu has only some of the
settings, or one switch that stands for several, find out which config keys that switch writes: change it on the device
and compare the file before and after. The launcher leaves those keys alone, or the two overwrite each other.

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
- `shownWhen` shows an option only while other options have certain values: `"shownWhen": { "quality": "custom" }`, or
  a list of values. A hidden option keeps its value and the game still gets it, so the game layer must look at the
  controlling option first.
- Give every text in all four of the launcher's languages, a map of `en`, `ru`, `de` and `pl`, and keep all four in
  `app.languages`, whatever languages the game has: with one language the launcher hides its language choice. A plain
  string is for names that are the same everywhere ("OpenGL ES", "60 fps", a language's own name). The hint says what changes and what it costs, in a sentence; it states measured facts, not hopes.
- `hints.options` is the note under the options (for example that the game's other settings stay in the game).
- **Changing a default or a key** after a release changes what players already have: a new key starts at its
  default for everyone; keep old keys working or leave them unused, never repurpose one.

## 4. Make the game read them

An option does nothing until the game reads it:

- Java: `launch.option("key")` after `Launch.attach(this)` in the game's activity.
- Native: the environment variable `PORT_OPTION_<KEY>` (`ext/android-port-launcher/native/port_env.h`).
- Settings that rewrite the game's own config files (graphics preset, resolution) are applied by the game layer at each
  start; log what was written to the host log, so a report shows what ran.
- **Going back must work.** A preset that only writes its values leaves them behind when the player returns to the
  game's default. Before the first write, record each key's original value, or that it was absent, in userdata; at each
  start write what is chosen and restore every other recorded key. Players who used an earlier build have presets in
  the file already: recognise those and record the values the game ships with instead.
- Change only the keys that are offered, and keep the file's encoding and line ends: UE3 user files may be UTF-16 with
  a byte order mark.
- Options set in the launcher apply from the next start; the launcher says so. Never apply one by changing files while
  the game runs. What changes at once in the running game is section 6.

## 5. Check

```powershell
python ext/android-port-launcher/tools/launcher.py check --spec android/port.json
git grep -n "option(\"\|PORT_OPTION_" -- android
```

Every option key in `port.json` must appear in the grep, and every key in the grep in `port.json`. Then build,
install with the `device-loop` skill, change each option, start, and read the host log for the effect. Do one run at
each end of every range. Remove a setting only when it is shown to do nothing (the game's code never uses the value, or
the port never passes it on) or when it breaks something. Not seeing an effect in the scenes that were tried is not
such proof: the setting stays, and the report says that its effect was not seen.

For graphics settings, a value that arrives in the config file does not prove an effect:

- Change one setting at a time from the same baseline, in a scene that repeats (a loaded checkpoint standing still, a
  scripted cutscene). Measure the baseline first and last; the difference between the two is the noise.
- Use a scene that contains the effect: lens flares need a light in view, reflections need water or glass. A
  difference proves that a setting works; no difference proves nothing about the rest of the game.
- Compare the frame's GPU work as well as fps. Under a frame limit fps stays the same while busy share times clock
  shows the cost.
- Look at the whole picture, not only at the effect. An engine may tie other things to a switch, such as the colour
  grading to depth of field.
- Check each run's screenshot against the baseline scene before believing its number. A lost button press measures a
  menu.
- Test with a config the game has rewritten once, and check that the values survive its start.

## 6. The settings menu over the running game

Every port has this menu by its first release: the player changes settings without leaving the game, moves the
on-screen buttons, and opens it with a handle at the screen's edge, Android's Back or a held Select. The menu is shared
code (`OverlayMenu` in `ext/android-port-app`), so its look and behaviour are settled and need no plan or mockup of
their own; the list of settings in it is part of the list the user approves in section 2. The code to add, with an
example, is in `ext/android-port-launcher/docs/INTEGRATION.md`, "The overlay menu". Follow it; do not write another
menu.

**What it needs.** Shared repositories that have it: `OverlayMenu.java` in `ext/android-port-app`, `app.overlayMenu`
in the launcher's guide, and `nativeHold` in the host. Move the pins first when one is missing: the 64-bit
host has `nativeHold` only since December 2026. Do not turn the menu on over a game that keeps running behind it.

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

## 7. The PanVK renderer for Mali GPUs

DXVK on Mesa's PanVK is an optional renderer for Arm Mali and Immortalis GPUs. It is an experiment: Adreno stays the
supported GPU, and nothing here may change what an Adreno device runs. Add it only when the user wants it, because every
player's APK grows by about 6 MB and Mali reports then stay open (`go-public`). "A PanVK driver on Mali GPUs" in
`ext/android-port-launcher/docs/INTEGRATION.md` describes the launcher's side.

1. **Pins.** Launcher, build tools, native libraries and host must all know it: the kind `panvk` in the launcher's
   guide, `panvk_driver` in `build_apk.py`, `tools/fetch_panvk.py`, and `dxvk-panvk` in the host's `android_main.c` (64-bit: `host64_android.c`).
   These pins bring other changes too, some of which Adreno devices run, such as how Turnip goes on after a GPU hang. Read
   them (`git diff --submodule=log -- ext`), and check the port on Adreno for them as for any pin move.
2. **The driver.** `python ext/android-port-native-libs/tools/fetch_panvk.py` downloads the pinned one. It is a finished
   library, because part of its author's patches is not public. `build_apk.py` stops when it is missing.
3. **`android/port.json`.** Add the mode to `renderers.modes` and its id to the distribution's `renderers`. The id must
   be `dxvk-panvk`, the name the host knows:

   ```json
   {
     "id": "dxvk-panvk", "kind": "panvk", "title": "DXVK (PanVK) · experimental", "vulkan": "1.3", "minSdk": 30,
     "driver": "libport_panvk.so",
     "libraries": ["libport_panvk.so", "libdxvk_d3d9.so", "libc++_shared.so", "libadrenotools.so", "libhook_impl.so",
                   "libmain_hook.so", "libfile_redirect_hook.so", "libgsl_alloc_hook.so"],
     "description": { "en": "DXVK on the Mesa PanVK driver shipped with the port, for Mali GPUs. May run faster than OpenGL ES, or not start at all." }
   }
   ```

   Describe it in every language of the port. `app.adrenoOnly` stays `true`: the launcher then leaves out its warning on
   Mali GPUs only. The mode cannot be the default; players on Mali start with OpenGL ES and choose it.
4. **The game's own code.** `git grep -n "dxvk-turnip" -- android` finds every place that lists renderer names (activity,
   settings, loading text). A list without `dxvk-panvk` silently falls back to another renderer.
5. **Switches a game may need**, each only after a comparison on a Mali device:
   - `PORT_TARGETED_WAKES_PANVK 1` in `port_game.h` (32-bit host): for a game that signals an event after nearly every
     render command. Never turn targeted wakes on for Turnip; occlusion results were lost there.
   - `HOST64_EVENT_LAG` (64-bit host) is on by default for every driver. Only a game that already turns it off, because of
     a freeze on Turnip, needs a line: `port_game_boot` then turns it on when `VOID_DXVK_PANVK` is `1`, with
     `setenv(..., 0)` so that `env.txt` still decides (`docs/PITFALLS.md`, "One frame ahead of the GPU"). Leave the value
     for the other drivers as the port has it.
   - `VOID_SHADOW_VOLUME_BOXES=1`: only for a game that draws its shadow volumes as `dxvk/shadow_volume_box.h` expects.
     Set it for `dxvk-panvk` alone, in the activity with `Os.setenv` before the native start.
6. **Texts.** The PanVK paragraph of the README, the notices and the issue forms: `go-public`.

Test on a Mali device, with the saves copied to the PC first (`device-loop`; with `app.steam` also `steam-integration`,
section 4): the launcher offers it and its driver check passes, DXVK's log says `PanVK: in use:` with the switches
(`perf-profile`, section 6, says where), a playthrough of the first section, a scene with much streaming, and a comparison with OpenGL ES in the same
scene. Then run the port on an Adreno device once more: the launcher must not list PanVK there, and speed and picture
must be as before. Without a Mali device, say so to the user; the renderer is then untested, not finished.

## 8. When the launcher itself has to change

A new page, a new kind of control or another change to how the launcher looks or behaves is planned first:
`plan-feature`, with a mockup, before any code.

A new option type, a new page, a new setting shape or a launcher text is a shared change under
`ext/android-port-launcher/` (its `CLAUDE.md` rules: Java 8, no AndroidX, strings in all four languages, the
selfcheck in `tests/LauncherSelfcheck.java` extended, no game names, committed inside that submodule, then its new pin in the game).
Run `python ext/android-port-launcher/tests/run_tests.py` before committing. Pushing the launcher
repository is the user's decision, and goes before the game's pin is pushed.
