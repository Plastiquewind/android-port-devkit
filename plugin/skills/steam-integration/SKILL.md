---
name: steam-integration
description: "Bring the launcher's Steam features to a port: Steam Cloud sync of saves, the download of the game from the player's own Steam library, and the player's Steam name in the game. Covers whether the game qualifies (Remote Storage or Auto-Cloud, depots and their packing), the app.steam key in android/port.json, the game's Steam shims, the pins it needs, and tests on a device that cannot damage the player's cloud saves. Use when the user wants Steam, cloud saves, a Steam download or the Steam name in a port, asks why saves do not sync or a download stops, or before any test of a build with app.steam on a device that is signed in to Steam."
---

# Steam in a port

The code is shared and finished: sign-in, card, dialogs, sync, download and notifications live in `android/steam` of
`ext/android-port-launcher` and are compiled only when `android/port.json` has `app.steam`. A port adds data, a small
change in its Steam shims, and tests. The full reference is the `app.steam` row of
`ext/android-port-launcher/docs/INTEGRATION.md`; read it first, this skill does not repeat it.

Two things here cannot be taken back: a save uploaded over a good one in the player's cloud, and trust lost over a
sign-in. Hence the rules:

- **Sign-in is by QR code, or by password for players whose Steam app is on the same device.** The password field is
  only in the launcher's own dialog. The password goes to Steam and nowhere else: it is never stored, logged or put in a
  message. Steam takes no sign-in link from another app, so a button that passes the QR code's link on cannot work. An
  agent never signs in for a player and never prints `files/launcher/steam.properties`.
- **The first real upload to an account needs the user's own yes**, apart from the yes to the feature. Until then test
  with uploads refused (section 4).
- **The guide calls `app.steam` "in development, not for releases yet".** While it says so, a release with the key needs
  the user's explicit yes (`release`, section 2).
- **Settled, do not propose again:** uploads while the game runs (they could cost performance), a mobile-data question
  for saves (they are tiny), playing only for owners. Steam is an extra; folder and ZIP always stay.
- Achievements are not part of this. They need a plan of their own (`plan-feature`).

The screens are approved and shared, so a port that only turns them on needs no mockup, but it does need a short plan
with the answers of section 1 and the user's approval.

## 1. Does the game qualify?

| Question | How to find out | If not |
| --- | --- | --- |
| Is it a 32-bit port? | `new-port`, `build_android.py` | The 64-bit host has no Remote Storage and answers the player's name itself (`host64_thirdparty.c`): cloud saves and the Steam name need a shared host change first |
| Does the game save through Steam Remote Storage? | It imports `ISteamRemoteStorage`, and after a save the files are in `userdata/SteamCloud` on the device | Saves that Steam syncs from PC folders by itself (Auto-Cloud) are left alone: no cloud saves for this game |
| Are the cloud's names the same as the port's? | Compare the PC's `Steam/userdata/<account>/<app id>/remote` with `userdata/SteamCloud`. The host keeps one flat folder and turns `/`, `\` and `:` into `_` | Names with folders do not match: a shared change, plan it |
| Which depots hold the game? | Steam's own tools or a public depot list: the Windows depots of the base licence, no add-on, no other language | No `depots`, so no download button; cloud saves work without it |
| Is it the version the port was lifted from? | The executable's SHA-256 against `config/modules.json`; note each depot's manifest id | The files may not fit the port: tell the user |
| How are the depots packed? | Only ZIP works. A download from an LZMA or Zstandard depot ends with a message that names the method | No `depots` for this game |

No shared tool answers the depot questions. A test download on a device (section 4) shows the packing within the first
parts. Asking Steam with an account is the user's to do or to allow.

## 2. Turn it on

1. **Pins.** The launcher needs `android/steam/libraries.json`, the build tools `tools/java_libraries.py`. Move the
   pins of `ext/android-port-launcher` and `ext/android-port-build` together: an older `build_apk.py` does not package
   the libraries. Read what else the new pins bring (`git diff --submodule=log`).
2. **`android/port.json`**, under `app` (numbers invented):

   ```json
   "steam": {
     "appId": 480,
     "depots": { "game": [481] },
     "tested": { "481": "1234567890123456789" }
   }
   ```

   - `appId` equals `PORT_STEAM_APP_ID` in `android/game/port_game.h`.
   - `saves` only when the saves are not in `userdata/SteamCloud`.
   - `depots` needs `needed` on that part: what the port reads, without the game's Windows programs. A 64-bit port reads
     its executable and DLLs from the folder, so there they belong in `needed`; the launcher's text that they are not
     downloaded is then wrong and needs a shared change first.
   - **`needed` works without Steam too**: importing a folder or ZIP then copies only that. Test the import again.
   - `tested` names every depot, manifest ids in quotes. Without it no warning appears when Steam has another version.
3. **The game's Steam shims.** `GetPersonaName` answers with `PORT_STEAM_NAME` and `GetSteamID` with `PORT_STEAM_ID`.
   Both are empty when signed out or not known yet: keep the made-up name and id then. Accept only an id that is a
   person's account (upper 32 bits as in the made-up one). When the shims are generated, change the generator and its
   input, then check that the generated file differs only there. Look first whether the game ties saves to the id; if it
   does, a changed id can hide the saves the player has: stop and tell the user.
4. **Notices.** The build puts the libraries' licenses into the APK. Name the libraries of `libraries.json` in the
   port's `THIRD_PARTY_NOTICES.md`.

## 3. Check on the PC

```powershell
python ext/android-port-launcher/tools/launcher.py check --spec android/port.json
python ext/android-port-launcher/tests/run_tests.py      # sync and download against a fake Steam
python ext/android-port-build/tools/build_apk.py
```

The first build with `app.steam` fetches the pinned libraries and shrinks them, about a minute; later ones use
`build/java-libraries/`. The APK grows by about 2 MB; far more or nothing at all means something went wrong. A port
without the key must build as before.

## 4. Test on a device

Follow `device-loop`. Before the first start of a build with `app.steam`, copy to the PC, with checksums:
`userdata/SteamCloud`, its siblings `SteamCloud.backup` and `SteamCloud.conflicts` if they exist, and the cloud's files
(the PC's `remote` folder after Steam has synced).

**Uploads refused, first.** There is no switch for it. In a build that is never committed or published, put
`if (true) throw new IOException("uploads refused");` first in `send` of
`ext/android-port-launcher/android/steam/src/port/launcher/SteamFiles.java` (a bare `throw` does not compile); it is the
only place that uploads or deletes in the cloud. Undo it afterwards and check that
`git -C ext/android-port-launcher status` is clean.

1. The user signs in, by QR code or by password; they type it themselves. The card shows the name and whether the account owns the game.
2. Saves that differ on both sides raise the question; nothing moves before the choice. After choosing Steam's
   side, the files equal the cloud's by checksum and the replaced ones are in the copies.
3. A save from the PC loads in the game. The game shows the Steam name; signed out it shows the made-up one, and the
   existing saves still load.
4. Save, then quit from the game's own menu. Within seconds the saves are reported as not sent: on the card when the
   launcher is in front, by a notification when quitting leads to the home screen.
5. Offline: Play starts the game after at most 10 seconds, and nothing is lost.

**Then a real upload**, after the user's yes, with one slot that may be lost. The normal build sends everything that is
still unsent from the tests before, deletions in the cloud included. So before it is installed, bring the device's saves
to the cloud's state: with the device offline and the old ones copied to the PC, make `userdata/SteamCloud` hold exactly
the cloud's files (a difference left by a refused upload raises no question, so the card cannot do this). Compare all
files by checksum, then let only that slot differ. Confirm the upload from outside the launcher: on Steam's remote
storage page, or by loading it on a PC. A second sync without differences is no proof.

**The download**, when `depots` is set: a full one into a new folder, with free space checked first and the size told
to the user. For it give the test build its own distribution `id` and `folder`, so that the installed game and its
folder choice stay as they are, and restore `port.json` afterwards. Pause and resume it, turn Wi-Fi off and on, stop
the app and go on. Then compare the files with a known good installation and play with a save loaded, which can
upload saves like any other play. Ask before deleting the copy.

### What makes a test go wrong

- **A signed-in launcher uploads by itself**, after every game and when it is opened, over any network. `am force-stop`
  does not stop an upload: Android starts the job again. For a test that is not about the sync, sign the launcher out
  first (`device-loop`, section 5). For one that needs the sign-in but must not upload, take the device offline before
  the app is installed or opened: Wi-Fi and mobile data both off, checked, since airplane mode can leave Wi-Fi on.
- **Restoring saves can overwrite newer ones in the cloud.** The launcher remembers what was last synced, so an older
  file put back after a sync counts as a change made on the device and is uploaded without a question; signing out does
  not forget that. Restore a copy only when no sync has run since it was made, and before the device goes online or
  the user signs in again. After a sync, let the cloud's files stand, or put the old save back only if the user wants it in the cloud too.
- Loading a slot at the very start of a game can make the game save over it.
- Swiping the game out of the recent apps stops the whole app on some devices, jobs included. The saves then go when the
  launcher is opened again. That is the intended answer, not a fault.
- An empty cloud list means "no saves" or "not owned", never "deleted".
- Files in another folder, or with other dates, can make an engine rebuild its ini files once. Settings the launcher
  wrote there are then missing for that session.

## 5. When a player reports a problem

The launcher logs to logcat under the tag `Launcher`, in lines that start with `steam`:
`adb logcat -d -s Launcher`. A cause in `android/steam` is a shared fix in the launcher repository.

| Report | Look at |
| --- | --- |
| Saves do not arrive on the PC | Was the game swiped away? Open the launcher, wait for the card. Does the account own the game? |
| An older save came back | `<saves>.backup` (the folder before each of the last three downloads) and `<saves>.conflicts` (every save that lost a choice or that the game deleted) still hold the other one. Copy them before anything else |
| The download stops with a message | It names the reason: space, packing method, another version, a refused depot |
| "Player" instead of the name | Signed out, the shims of section 2 are missing, or the pins are too old |

Never ask a player for `steam.properties`, a QR code, a password or account data, and take a SteamID or an account name out of
anything that goes into a ticket or a reply.
