---
name: device-loop
description: "Install, start and read back an Android port build on a test device without losing the player's saves or filling the device: free-space check, non-incremental install, launch through the launcher, log and logcat. Use whenever a port APK (built by android-port-build's build_apk.py) is about to be installed, run, tested on a device, or when the user asks to 'try it on the device', 'install the build', 'check the log', 'what happened on the phone', even if they don't say adb."
---

# Device loop: install, run, read

A port APK is large (tens of MB packaged, over 1 GB of free space needed while installing), the game's settings and
saves live in the app's own external files folder, and the device is usually a single handheld shared with the
player. Every step below protects one of those.

Build with the commands in the game repository's `CLAUDE.md`, not from memory: some games need a switch that plain
`build_apk.py` does not pass, and without it the APK builds cleanly and crashes at the start. An APK whose size differs
by megabytes from the last good one needs an explanation before it is installed.

Find the names first; they are the game's own, not this plugin's:

| What | Where |
| --- | --- |
| Package | `package` in `android/app/AndroidManifest.xml` |
| APK | `build/apk/<apk>`, `apk` in `android/game/build.json` |
| Log file, crash file, logcat tag | `PORT_LOG_FILE`, `PORT_CRASH_FILE`, `PORT_LOG_TAG` in `android/game/port_game.h` |
| Userdata | `/sdcard/Android/data/<package>/files/userdata` on the device |

A 64-bit game (built with `build_android64.py` and `build_apk.py --host64`) needs nothing besides the game files the
player supplies: the loader reads the executable and DLLs from the game folder (or the stored ZIP the game is played
from), checks each against the size and CRC-32 that `modules64.inc` records, and rebases it in memory. A file of
another version stops the start with "<path> is not the version this port was made for". Only for development,
`PORT_PART_IMAGES` in `userdata/env.txt` may name a folder of images already rebased (`game_pc/`). Its diagnosis
switches (`HOST64_TRACE`, `HOST64_TRACE_D3D`, `HOST64_TRACE_FILES`) go in `userdata/env.txt`.

Use `adb -s <serial>` whenever more than one device is attached (`adb devices`). The device tests read the serial
from `PORT_TEST_ANDROID`.

## 1. Check free space before every install

```powershell
adb shell df -h /data
```

Continue only with well over 1 GB available (more for bigger APKs). An `adb install -r` that runs out of space fails
with `INSUFFICIENT_STORAGE` and can leave the package uninstalled, which deletes its userdata: the player's
configuration and saves. If space is short, stop and tell the user; do not delete anything on the device yourself
(not even your own files in `/data/local/tmp`) without their OK. A reboot often reclaims gigabytes that earlier
incremental installs leaked.

## 2. Install non-incrementally, never uninstall

```powershell
adb install -r --no-incremental build/apk/<apk>
```

- `--no-incremental` matters: a plain `adb install` on recent Android streams the APK incrementally and leaves about
  four times the APK's size behind on `/data` per install until the next reboot. Ten test installs can eat
  gigabytes.
- `-r` keeps the app's data. Never `adb uninstall` and never `install` without `-r`: both delete userdata. The same
  goes for lowering `versionCode`, which Android refuses without an uninstall; versions only go up (see the
  `release` skill).
- An APK signed with a different key than the installed one fails with `INSTALL_FAILED_UPDATE_INCOMPATIBLE`. Do not
  "fix" that by uninstalling; build with the matching key (debug key in `build/android/debug.keystore`, or the
  release key) or ask the user.
- Run `df` again after the install if several installs follow; a drop of several hundred MB per install means an
  incremental install slipped through.

## 3. Start through the launcher

The launcher passes the player's choices (renderer, options, game folders) to the game as `PORT_*` environment
variables; starting the game activity directly skips them and tests a different configuration.

```powershell
adb shell am start -n <package>/<package>.launcher.LauncherActivity
```

Press Play in the launcher (ask the user, or `adb shell input tap` on its position from a screenshot). The game
activity can be started directly only for diagnosis, knowing it runs on defaults:
`adb shell am start -n <package>/.GameActivity`.

For gamepad input from the PC use the build tools' held presses, since instant `input keyevent` presses get lost in
games that sample the pad once a frame:

```powershell
sh ext/android-port-build/tools/pad.sh BUTTON_A DPAD_DOWN BUTTON_A   # PAD_HOLD ms, PAD_GAP s; screenshot to build/pad.png
```

In the game's menus take a screenshot before every press that confirms something. A lost direction press leaves the
highlight on another entry, and that entry can be "New Game", which overwrites the save.

## 4. Read what happened

```powershell
adb shell cat /sdcard/Android/data/<package>/files/userdata/<PORT_LOG_FILE>
adb shell cat /sdcard/Android/data/<package>/files/userdata/<PORT_CRASH_FILE>
adb logcat -d -s <PORT_LOG_TAG>
adb logcat -d -b crash
```

- The host log is the main record (`[host]`, `[dxvk]`, `[gates]` lines). An empty file named `verbose` in userdata
  turns on the verbose log (file opens and more) at the next start.
- The crash file is the crash journal: a native signal with host PC and guest function, a Java exception, or "Clean
  exit" / "Game exited with code N". Hand a crash to the `triage-crash` skill.
- Other diagnosis files in userdata, read at start: `env.txt` (KEY=VALUE lines set before the Vulkan driver loads),
  `dxvk.conf` (DXVK options), `turnip-flags.txt` (first line becomes `TU_DEBUG`), `turnip-driver.txt` (path of
  another Turnip build). Tell the user about any you leave behind; they change the next runs.
- Pull larger files (`adb pull`) into `build/` of the game repository, which is gitignored.

## 5. Leave the device as you found it

Remove diagnosis files you created in userdata (after saying so), stop the game when done
(`adb shell am force-stop <package>`), and never touch the player's saves or configuration files without asking.
Loading a save is not read-only either: many games autosave as soon as a checkpoint loads. Before a test that loads
one, copy the saves to the PC with their checksums, restore them afterwards and compare. Saves may lie outside the
game's documents folder, for example in the folder of a store's cloud saves, so look for them first.
**A launcher signed in to Steam uploads those saves by itself**, after the game and whenever it is opened, and
`am force-stop` does not stop an upload. When `android/port.json` has `app.steam`, sign the launcher out of Steam before
any test that starts the game, unless the test is about the sync itself:

1. Tell the user first: signing out deletes the sign-in from the device, and only they can sign in again.
2. Open the launcher and wait until its Steam card says that the saves match Steam Cloud. If it says anything else, stop
   and ask the user. Then copy the saves to the PC.
3. Press "Sign out" on that card, confirm, and check that the card offers to sign in.
4. After the tests put the saves back and compare the checksums, and only then ask the user to sign in again. Saves equal
   to those of the last sync are not uploaded; others are, without a question.

This works over wireless adb too. If the user wants to stay signed in, take the device offline instead (Wi-Fi and mobile
data, with adb over a cable) before the app is installed or opened, and online again only after the saves are restored.
If the launcher synced since the copy was made, do not restore it: `steam-integration`, section 4.
When a test needs a changed game configuration, back the file up next to it first (`<file>.bak`) and say where.
