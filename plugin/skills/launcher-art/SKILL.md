---
name: launcher-art
description: "Style a port's launcher and loading screen: theme colours and the Play button, the launcher's background image, the app icon and notification icon, and the splash screen shown while the game loads; where the images come from (drawn for the port, or composed at build time from the player's installed game so the repository holds none of the game's art), how they are built into the APK, how to check them on a device, and the .nomedia rule that keeps images out of the phone's gallery. Use when the user wants to style or re-style a launcher, make or change a background, splash or icon, or reports that images show up in the gallery."
---

# Launcher art and loading screen

Every port has its own look: palette, background, icon and a splash while the game loads. Run from the game
repository's root. Two rules shape everything here:

- **The repository must not hold the game's art.** APKs and repositories are published. Do not commit the original's
  logos, cover art, screenshots or textures, nor images derived from them (a recoloured or cropped game texture is
  still the game's art). Art is either drawn for the port, or composed **at build time** from the player's installed
  game; then the repository holds only the code.
- **Images written to shared storage need a `.nomedia` file** (last section).

I cannot generate pictures with the tools I have. I can draw vector art and procedural backgrounds, compose and
crop images with Pillow from files that are on the machine, and write precise prompts and size specifications for an
image generator the user runs. Pictures made by such a generator are used only after the user says where they come
from and that the licence allows publishing them; they must not show the game's characters or logos.

## 1. Theme

In `android/port.json`, `theme` (the full list is in `ext/android-port-launcher/docs/INTEGRATION.md`; the Play button in
`docs/PLAY_BUTTON.md`):

- Take the palette from the game's own look, in three steps: a dark background gradient (`background`, three colours),
  one accent (`accent`, `accentDark`), and the button set (`primaryFill` a dark shade of the accent, `accentDark` an
  outline clearly lighter than the fill, `playGlow` saturated, `playParticles` light). Text on the cards at least 4.5:1
  (`text` on `card`), the label on the Play button at least 4.5:1 against its glow.
- `playEffect`: `none`, written out. The Play button does not animate; leaving the key out gives the launcher's
  default, `sparkle`. Use `pulse` or `sparkle` only when the user asks for an animated button.
- Several distributions: a `theme` per distribution for the Play button only, and tell them apart by shape in the icon
  as well as by colour.
- `titleFont` is a system font family (`sans-serif-medium`, `serif-bold`, ...): no font files.

## 2. Background image

`theme.backgroundImage` names a drawable of the app; it is drawn over the gradient, cropped to fill the window, under
`theme.backgroundShade` (a translucent colour, default `#99000000`) which keeps the cards readable.

- JPEG in `res/drawable-nodpi/launcher_backdrop.jpg`, 1920 px on the long side is enough, quality 80-85, under about
  600 KB (every KB is APK size and download size).
- The window is portrait on phones and landscape on tablets and when rotated, and it is cropped, so keep the subject
  in the middle 60% and let the edges be plain sky, gradient or texture. No text in the image.
- Detail and contrast fade under the shade: aim for a calm, darker picture; raise `backgroundShade`'s alpha instead of
  fighting a bright image.

## 3. Icon

`ext/android-port-launcher/docs/ICONS.md` is the contract (adaptive vector icon with a monochrome twin, 66 dp safe
zone, notification silhouette, one per distribution) and `icons.py` checks it:

```powershell
python ext/android-port-launcher/tools/icons.py check android/app/res
```

The icon is either drawn by hand as vectors (your own abstraction of the game's theme), or built at build time from the
installed game's executable icon. The check treats a raster launcher icon as a warning.

## 4. Loading screen (splash)

The launcher itself shows nothing while the game loads; the **game's activity** covers its surface from Play until the
first frame. The template's `GameActivity` only shows a "Loading…" label. To add a splash:

- an `ImageView` named by a drawable (`game_splash`, found with `getResources().getIdentifier(...)` so a build
  without it simply has no splash), scale type `CENTER_CROP`, black background, added over the surface and the touch
  controls;
- removed when native status reports the first frame: fade it out (about 250 ms) and remove the view, then call
  `launch.firstFrame(root)`;
- hide the status label while the splash is up; the label stays for errors and exit codes.

The image: 16:9, 1920×1080 JPEG in `res/drawable-nodpi/game_splash.jpg`. `CENTER_CROP` cuts the edges on every other
aspect ratio (20:9 phones, 4:3 tablets), so keep everything that matters inside the middle 80% by 70%.

## 5. Where the images come from, and how the build gets them

| Route | When | Where it lives |
| --- | --- | --- |
| Drawn for the port (vectors, procedural gradients, shapes) | No dependence on the game's files | In the repository as `res/` files or a small generator script |
| Composed from the player's installed game at build time | The look should match the game and the game's art is the source (a title-screen texture, the executable's icon, a splash bitmap) | Code only: `tools/game_build.py` with `resources(res)`, called by the shared `ext/android-port-build/tools/build_apk.py`, writes into the staged `res/drawable-nodpi/`; the files are not committed |
| Made with an image generator | The user wants original art | The generated file in the repository, only with the user's confirmation of the licence |

For the build-time route, keep the generated images out of git (`.gitignore`), use Pillow (`pip install pillow`), and
decide what a build does when the game folder is absent: fail with a clear message, or skip the image (the launcher
and the activity both tolerate a missing drawable). Never read the game's files from anywhere but the player's own
installation, and do not copy them into the repository to "cache" the result.

Things met on a first run:

- Look in the game's installation before designing: a window splash bitmap (`bin/splash.bmp` or similar) is often the
  one clean piece of logo art. Old splash bitmaps are tiny (a few hundred pixels) and sit on a flat colour key: cut the
  key away with a flood fill from the corners **and** wherever the exact key colour remains (gaps inside letters), shave
  one pixel off the edge, set the logo at about a third of the screen width on your own gradient, and look at a crop
  at full size before accepting it.
- `build_apk.py`'s `icon_from_exe` takes the largest image of the executable's first icon group, PNG-encoded or an
  old DIB (`ext/android-port-build/tools/exe_icon.py` decodes DIBs with the standard library). Old executables often
  hold only a 128 px image, which is soft on a high-density screen: show it to the user. The adaptive icon's
  foreground is then an `<inset>` of `drawable-nodpi/ic_game.png` (`android:inset="16.667%"`, i.e. 18 of 108 dp on each side; a fraction, not `18dp`, since dp insets do not scale and shrink the picture wherever the icon is drawn small, such as Settings); the picture cannot be a themed
  icon, so the monochrome layer is a drawn silhouette (an own letter or emblem) in its own drawable and in the
  `mipmap-anydpi-v33` twin, which `icons.py check` demands.
- Generated images go into the staged resources (`resources(res)` gets that folder), so nothing needs a
  `.gitignore` entry, and the game's installation is found through an environment variable, `local.json`, then the Steam
  library folders. When it is missing, stop with a message naming them: the icon drawable the foreground refers to
  must exist, so only images nothing refers to (the splash, the backdrop) could be skipped.
- A drawn icon or silhouette: a letter or emblem of your own, built from polygons with `fillType="evenOdd"` for counters,
  inside the 66 dp circle; render a flat PNG of it (Pillow) for the user before trusting the vector.

## 6. Check

1. Render the images to PNG and open them at phone and tablet crops (portrait 9:20, landscape 20:9, 16:9, 4:3) before
   building. Check the safe areas, contrast of the cards over the background, and file sizes.
2. Build, install with the `device-loop` skill, and look at the launcher on the device in both orientations, the Play
   button's states, and the splash from Play to the first frame. Capture what you see:

   ```powershell
   adb exec-out screencap -p > analysis/launcher-portrait.png
   ```

3. Show the user the screenshots and ask for approval; art is a matter of taste.
4. `python ext/android-port-launcher/tools/launcher.py check --spec android/port.json` after any theme change.

## 7. Keep images out of the gallery (`.nomedia`)

Android's media scanner lists every picture it finds in shared storage (`/sdcard/...`) in the gallery and photo
apps. Images inside the APK's resources are not on storage and are never scanned; images **written to storage** are.
A folder is skipped when it holds a file named `.nomedia`.

- The launcher writes an empty `.nomedia` into every part folder when it unpacks or imports it, and again at each
  start for folders installed earlier, so the game's own pictures (splash bitmaps, textures shipped as images) stay
  out of the gallery.
- Any other folder the port or its tools create under `{storage}` that can hold images (extracted or converted art,
  cached splash or backdrop copies, screenshots, texture caches) needs its own `.nomedia`, written **before** the
  first image lands. Do it where the folder is created, and for folders that already exist at each start.
- Check a device after a run:

  ```powershell
  adb shell "find /sdcard/<storage> \( -iname '*.jpg' -o -iname '*.png' -o -iname '*.bmp' -o -iname '*.jpeg' -o -iname '*.webp' \) | sed 's#/[^/]*$##' | sort -u"
  adb shell "ls -a /sdcard/<storage>/<one of those folders> | grep nomedia"
  ```

  Every folder the first command lists must show `.nomedia` in the second. Then look at the gallery app after a
  media rescan (or a reboot); a found picture means a folder was missed. Use the real storage folder from
  `app.storage` in `port.json`.
