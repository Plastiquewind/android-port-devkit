---
name: new-port
description: "Start an Android ARM64 port of a 32-bit Windows Direct3D 9 game from the android-port-template repository up to a first APK that builds, installs and opens its launcher, with no game lifted yet. Covers naming (repository, Java package, library, APK, log names), port_game.h, build.json, port.json, local.json, the port's release keystore and tools/check_toolchain.py. Use whenever the user wants to begin a new port, set up a new game on the shared android-port repositories, fill in the template, or asks why a fresh port does not build."
---

# New port: from the template to a first build

The template (GitHub template repository `Plastiquewind/android-port-template`) holds the game-specific skeleton and
the six shared repositories under `ext/` as git submodules (clone with `--recursive`; after a plain clone run
`git submodule update --init`). The goal of this procedure is an APK whose
launcher opens on a device before any game code is lifted: it proves the toolchain, the shared repositories, the game
layer, the Java and the launcher spec, so that later failures are about the game.

## Before anything: is there a port already?

Run the `check-existing-ports` skill first, unless it already ran for this game in this conversation and the user
accepted its verdict. An existing or active port may mean contributing or continuing instead of starting; that is the
user's decision, taken before any name, repository or build exists.

This procedure fits a Sonnet session. The first lift and first device run that follow it (`analyze-and-lift`) are
where an Opus session pays off; the `orchestrate` skill says which model each phase needs.

## 0. Ask for the names first

Names end up in the package id, in saved data and in public repositories, and the user decides them. Before creating
or renaming anything, ask for and confirm:

| Name | Example shape | Where it goes |
| --- | --- | --- |
| Repository | `owner/SomeGamePort` | GitHub; create it only after the user approves name and visibility |
| Java package / application id | `com.somegameport.port` | manifest, Java folder, `PORT_JAVA_PACKAGE`, `PORT_JNI`, port.json `activity` |
| Native library | `somegame` (gives `libsomegame.so`) | `build.json` `library`, `PortConfig.LIBRARY` |
| APK file | `somegame.apk` | `build.json` `apk` |
| Log tag, log file, crash file | `SomeGame`, `somegame.log`, `somegame-crash.txt` | `port_game.h` |
| Storage folder | `/sdcard/SomeGame` | `port_game.h` `PORT_GAME_STORAGE`, port.json `app.storage` |

The application id can never change after the first public release (updates and saves hang on it); neither can
`PortCrypto`'s key alias and magic values, which become part of what the game stores.

## 1. Create the repository

With the user's approval of name and visibility:

```powershell
gh repo create <owner>/<name> --template Plastiquewind/android-port-template --private --clone
```

Create it **private** and keep it private until the first playable Android version (see `go-public`); propose
`--public` only if the user asks for it.

Run it from a folder outside the devkit checkout or worktree: `--clone` makes the new repository a subfolder of the
current directory, and it must not nest inside another repository. Without GitHub, clone the template and re-point
`origin` later. Do not push anything the user has not approved. Commit on `main` (step 7): a private port has no
one to review a side branch, and work left on one is easily lost or forgotten. The first push is the user's
decision.

## 2. Rename and fill in

Replace every `com.example.port` / `com/example/port` / `com_example_port`:

- `android/app/AndroidManifest.xml` (`package`), the folder `android/app/src/com/example/port` (move it to the new
  package path and fix each file's `package` line);
- `android/game/port_game.h`: `PORT_JAVA_PACKAGE` (slashes) and `PORT_JNI` (underscores; a `_` inside a package
  segment is written `_1` in JNI names);
- `android/port.json`: each distribution's `activity`.

Then fill every `TODO` (`git grep -n TODO -- android tools`):

- `port_game.h`: `PORT_GAME_NAME`, `PORT_LOG_TAG`, `PORT_LOG_FILE`, `PORT_CRASH_FILE`; the guest layout as the game
  expects it on Windows (`PORT_GAME_ROOT` like `C:\\Games\\SomeGame`, `PORT_GAME_BIN` the executable's folder below
  it, `PORT_GAME_EXE`, `PORT_GAME_ARGS`); `PORT_GAME_STORAGE`; `PORT_STEAM_APP_ID` (0 without Steam;
  the launcher's own Steam features, `app.steam` in port.json, come later with `steam-integration`);
  `PORT_HOST_STACK_SIZE` (guest thread stacks: large, since unoptimised giant bodies have big frames);
  `PORT_TURNIP_SYSMEM` (keep 1 until the game is proven on Turnip's GMEM path).
- `android/game/build.json`: `library`, `apk`, `edition` (a short tag; the lifter's call-protocol summary and x87 plan
  carry it, and plans of another edition are refused). Leave `wraps`, `same_unit_wraps`, `x87_slot_modules` empty.
- `android/port.json`: `app.label`, `title`, `logTag`, `storage` (`languages` stays at all four, whatever the
  game speaks); each part's `marker` and `required`
  (folders of game data the port reads, such as the cooked packages, localization and config: they identify the
  game's folder), `hints.gameFiles`. Not the executable in a 32-bit port: `make_pe_tables.py` links every image
  into the library, so the game never reads the executable or its DLLs from the folder, and the cleanup may remove
  them. A 64-bit port reads them from the folder, and there they belong in `required`. `app.github` stays empty
  until the first release is prepared; `go-public` and `release` set it before that APK is built. Keep
  `app.adrenoOnly` at `true`: the ports support only Adreno GPUs, and the launcher tells players with another GPU
  once, before the first start.
- `PortConfig.java`: `LIBRARY` and its TODOs.
- `CLAUDE.md`: the notes for agents working in the port. Replace the placeholders the comment at its top lists
  with the names above and delete the comment; keep its rules, among them the one on shared changes reaching the
  other ports. Add the game's own facts under "Game specifics" as they are learned.
- `.claude/settings.json`: keep it as the template has it. It adds the devkit's marketplace and enables this plugin
  for the repository, so every Claude Code session in the port (and anyone who clones it) gets these skills and
  subagents without a manual install. It names no game, so nothing in it is renamed.
- `THIRD_PARTY_NOTICES.md`: the game's middleware as it becomes known.
- `OWNER/NAME` in the comment of `.github/workflows/update-manifest.yml` (the `update.json` URL).
- `README.md`: the template's README is a guide for the template, not the port's. Delete it (`git rm README.md`).
  A new port has no README, issue forms or issue workflows while it is private: nobody outside reads them and they
  would describe what does not exist yet. The `go-public` skill adds them once the first playable Android version
  runs on a device; suggest it then, not earlier.

## 3. Check the specs

```powershell
python ext/android-port-launcher/tools/launcher.py check --spec android/port.json
python ext/android-port-launcher/tools/icons.py check android/app/res
python ext/android-win32-d3d9-host/tools/check_host_generic.py --word <game word> --word <engine data word>
git grep -n -i "example\|mygame\|TODO" -- android tools
git ls-files .claude/settings.json             # the plugin settings came with the template
```

`check_host_generic.py` reads the new `port_game.h` and fails when host code names the game; on a fresh template it
must pass. Its words are matched as substrings, so a common value such as an executable folder named `System` also hits
Windows API names (`GetSystemTime`). Those hits are false positives: report them to the user rather than renaming the
game's files or editing the host. The last grep should only show what is meant to stay.

## 4. This machine

Windows x64, Python 3.11+ (`pip install pefile capstone unicorn pyelftools`), Android SDK with build-tools 36.0.0,
platform android-37.0, NDK 27.2.12479018 and CMake, JDK 17+, Git for Windows (meson calls its POSIX tools), the
Vulkan SDK's `glslangValidator`. Copy `local.example.json` to `local.json` (gitignored) and set only what is not
found: `android_sdk`, `java_home`; `ANDROID_SDK_ROOT`, `JAVA_HOME` and `NINJA` win over it.

**The port's release keystore, now, before the first build.** Without one, `build_apk.py` signs with the local
debug key. Every test install is then debug-signed, and the first release, signed with the release key, will not
install over it: the only way across is an uninstall, which deletes the saves on the test device. A port found
without a key at its first release has made exactly that mistake. With the user's OK (a signing key is their
identity for the port), make one key per port, never shared with another port, and a random password that is never
printed:

```powershell
New-Item -ItemType Directory -Force keys | Out-Null
python -c "import secrets,sys; open(sys.argv[1],'w',newline='').write(secrets.token_urlsafe(32))" keys/release.password
& "$env:JAVA_HOME\bin\keytool.exe" -genkeypair -keystore keys/release.jks -storetype PKCS12 -alias release `
    -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=<Game> Android port" `
    -storepass:file keys/release.password -keypass:file keys/release.password
```

and set `"keystore": "keys/release.jks"`, `"key_alias": "release"`, `"keystore_password_file":
"keys/release.password"` in `local.json`. Check that `git check-ignore keys/release.jks local.json` prints both.
Tell the user to back both files up outside the repository: losing either means no player gets another update.
From here on every build, test builds included, is signed with this key, and the build receipt
`build/apk/<apk>.json` says so in `signing`.

## 5. First build

```powershell
python tools/check_toolchain.py      # build/apk/<apk>; run it in the background, the first run takes ~30 min
```

It writes a stand-in for the lifted code into `build/host-smoke` (empty dispatch table and module list), builds the
native library from it, then the APK. The first run fetches the pinned sources (Mesa, DXVK, OpenAL Soft, Oboe; a
few hundred MB) into `ext/android-port-native-libs/build/` and compiles Mesa.

Failures seen on fresh checkouts and what they meant:

- A tool that runs `git` inside a source folder that was not fetched yet: move the `ext/android-port-native-libs`
  pin forward (fixed upstream) rather than patching it here.
- Missing headers under `reference/`: the host must include its vendored sources as `../reference/...`; a missing
  folder means an outdated host pin.
- `glslangValidator` not found: install the Vulkan SDK or put it on `PATH`.
- Java errors naming `com.example.port`: a file the rename missed.

## 6. On the device

Install and start it with the `device-loop` skill (free space first, `adb install -r --no-incremental`). Done when
the launcher opens and shows its pages. Play has no game to run yet; that comes with `analyze-and-lift`.

The launcher ships with the template's neutral look and one option. Choose its settings with `launcher-options` and
style it (palette, background, app and notification icon, loading screen) with `launcher-art` once the game's look is known; neither blocks
the first lift.

## 7. Commit

Commit the renamed skeleton on `main`, locally; push only when the user says so. Keep `local.json`, `keys/`, `build/`, `generated/`, `analysis/` and
`game_pc/` out of git (the template's `.gitignore` already does); the game's own files and anything derived from them
never go into the repository.
