---
name: launcher-art
description: "Style a port's launcher and loading screen: theme colours and the Play button, the launcher's background image, the app icon and notification icon, and the splash screen shown while the game loads; where the images come from (drawn for the port, or composed at build time from the player's installed game so the repository holds none of the game's art), how they are built into the APK, how to check them on a device, and how to keep them from being cropped badly on wide phones, tablets, foldables and round icon masks, and the .nomedia rule that keeps images out of the phone's gallery. Use when the user wants to style or re-style a launcher, make or change a background, splash or icon, or reports that a picture is cut off on some screen or that images show up in the gallery."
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

**Every picture is cropped on some screen.** The launcher's background and the splash fill the window: scaled up, centred,
the overflow cut. Icons are cut by the home screen's mask. So plan what may be cut before drawing: a wide canvas whose
sides are only surroundings, and everything that matters (a title, a face, a whole figure, a logo) in the part every
screen shows. Then look at the crops (section 6); a picture that is right on the test device says nothing about the
other shapes.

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

- JPEG, quality 80-85, under about 600 KB (every KB is APK size and download size). No text in the image, and no title
  or logo: the launcher's own title and cards lie over it, and an upright phone cuts it.
- The window is upright on most phones and sideways on handhelds, tablets and when turned. One wide picture cannot serve
  both when it has a subject: an upright 20:9 phone shows only the middle 17% of the width of a 24:9 picture. A
  picture without a subject (sky, texture, snow) needs only the first of these two files:

  | File in `res/` | Canvas | What every screen of that kind shows |
  | --- | --- | --- |
  | `drawable-nodpi/launcher_backdrop.jpg` | 24:9, 2880×1080 | the middle 45% of the width, the full height |
  | `drawable-port-nodpi/launcher_backdrop.jpg` (upright) | 5:6, 1600×1920 | the middle 50% of the width, the full height |

  Android picks the file by the screen's orientation; `backgroundImage` names both.
- The launcher loads the picture when it opens and keeps it when the device is turned, so each file is also seen on the
  other kind of screen until the launcher opens again. Keep the subject's face or centre near the middle of the height
  too, or at least see that such a crop is not ugly (`--upright` with the files swapped shows it).
- When the splash and the background show the same scene, compose them on the same canvas: they are then cropped alike,
  and Play does not make the picture jump.
- Detail and contrast fade under the shade: aim for a calm, darker picture; raise `backgroundShade`'s alpha instead of
  fighting a bright image.

## 3. Icons

`ext/android-port-launcher/docs/ICONS.md` is the contract (adaptive vector icon with a monochrome twin, 66 dp safe
zone, notification silhouette, one per distribution) and `icons.py` checks it:

```powershell
python ext/android-port-launcher/tools/icons.py check android/app/res
```

It measures vectors only. A raster foreground (a picture from the game's executable) gets no geometry check, so look at
it under the masks (section 6). Of the 108 dp canvas a home screen shows 72 dp at most, and a round mask cuts the
corners of that; only the 66 dp circle in the middle is safe everywhere. Two ways to place a picture:

- **It fills the canvas:** compose a square picture for all 108 dp (432 px), the subject inside the 66 dp circle, its
  surroundings (sky, colour, gradient) continued to the edges. No mask shows a frame. Prefer this.
- **The executable's icon inset by 16.667%** fills the 72 dp square: good when its corners hold nothing that matters,
  since round masks cut them. When they do (a letter, a full emblem), inset it by 28.5%, so that the whole square lies in
  the circle, on a background of the picture's own edge colour.

The icon is either drawn by hand as vectors (your own abstraction of the game's theme), or built at build time from the
installed game's executable icon. The check treats a raster launcher icon as a warning.

**The notification icon is a picture of its own.** The launcher shows `res/drawable/ic_notify.xml` in the status bar and
the notification shade while it unpacks, imports, downloads or syncs. The template ships a plain play triangle there, and
nothing complains when it stays: `icons.py` does not look at the file. It is easily forgotten when the app icon comes
from the game's executable, since nothing is drawn then. Draw it together with the app icon; a hit here means that the
port still has the template's:

```powershell
git grep -n -F "M8,5 L19,12 L8,19 Z" -- android/app/res/drawable/ic_notify.xml
```

- Android uses only the transparency and paints the shape in one colour. A picture or an opaque background becomes a
  solid square, so this is always a drawn vector: white on nothing, 24×24 dp, the shape about 20 dp across.
- Take the motif of the app icon, reduced to one shape that is recognised at a glance: an emblem, a letter, an
  outline of the figure. The monochrome layer's shape, cropped to fill 24 dp, is often enough. Inner details are gaps
  (`fillType="evenOdd"`), not colours.
- In the status bar it is a few millimetres wide: no gaps or lines thinner than about 1.5 dp. When the monochrome shape
  is finer than that, draw a simpler one.
- One file serves the whole app, also with several distributions, so it shows what they have in common.
- Keep the name `ic_notify`: the launcher finds it by name, and without it shows Android's download arrow.

## 4. Loading screen (splash)

The launcher itself shows nothing while the game loads; the **game's activity** covers its surface from Play until the
first frame. The template's `GameActivity` only shows a "Loading…" label. To add a splash:

- an `ImageView` named by a drawable (`game_splash`, found with `getResources().getIdentifier(...)` so a build
  without it simply has no splash), scale type `CENTER_CROP`, black background, added over the surface and the touch
  controls;
- removed when native status reports the first frame: fade it out (about 250 ms) and remove the view, then call
  `launch.firstFrame(root)`;
- hide the status label while the splash is up; the label stays for errors and exit codes.

The image: a **24:9** JPEG, 2880×1080, in `res/drawable-nodpi/game_splash.jpg`. The game runs sideways, and 24:9 is wider
than those screens, so `CENTER_CROP` only ever cuts the sides. A 16:9 picture loses a fifth of its height on a 20:9
phone, and that is where heads and titles are. What each screen shows of the width of a 24:9 picture (the height is
always whole):

| 21:9 | 20:9 | 16:9 | 16:10 | 4:3 | unfolded foldable, 6:5 |
| --- | --- | --- | --- | --- | --- |
| 88% | 83% | 67% | 60% | 50% | 45% |

- Title, logo and faces go in the middle 45% of the width; that is 1296 of 2880 px. When a wide scene cannot fit there,
  decide which part may go (an arm, a second figure), never half a word or half a face.
- Leave about 5% free at the top and the bottom.
- The rest of the width is surroundings that look finished on a 21:9 phone and are missed by nobody on a tablet. The
  game's own art is mostly 4:3 or 16:9: put it in the middle at full height and continue it to the sides with its
  mirrored edges or its edge colours, blurred, with a soft seam. Look for doubles in what is mirrored (a second hand,
  letters).
- Do not move the crop instead (a scale type that starts at the top): that saves one screen shape and cuts another.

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

1. Draw the crops of every picture and open the sheets before building (needs Pillow). `$art` is the folder the pictures
   are in; those composed at build time are in `build/art-cache/res` after a build. Write the sheets under `build/`, not
   into a folder git keeps: they may show the game's art.

   ```powershell
   $skill = "<path of this skill>"
   $art = "build/art-cache/res"
   python "$skill/tools/crop_preview.py" splash "$art/drawable-nodpi/game_splash.jpg" --out build/art-check/splash.png
   python "$skill/tools/crop_preview.py" backdrop "$art/drawable-nodpi/launcher_backdrop.jpg" --upright "$art/drawable-port-nodpi/launcher_backdrop.jpg" --shade "#99000000" --out build/art-check/backdrop.png
   python "$skill/tools/crop_preview.py" icon "$art/drawable-nodpi/ic_game.png" --out build/art-check/icon.png
   ```

   Leave out `--upright` when there is one background file; `--shade` is the theme's `backgroundShade`. For an icon with an
   inset add `--inset 16.667` and `--background` (a colour or a picture). A vector icon needs a flat PNG first.

   In every crop: is a word, a face or a logo cut? Is a figure cut where it looks like a mistake? Does a mirrored or
   blurred side draw the eye? Is something important in an icon outside the circle? Fix the picture's composition, not
   one crop. Then check the contrast of the cards over the background, and file sizes.
2. Build, install with the `device-loop` skill, and look at the launcher on the device in both orientations, the Play
   button's states, and the splash from Play to the first frame. Look at the notification icon too, in the status bar
   and in the open shade, on a light and a dark background: during an import or a download, or with a test
   notification, which stays until it is swiped away:

   ```powershell
   adb shell "cmd notification post -i @<package>:drawable/ic_notify icon-test 'Icon test'"
   ```

   Capture what you see:

   ```powershell
   adb exec-out screencap -p > analysis/launcher-portrait.png
   ```

3. Show the user the screenshots and the sheets, since one device shows one shape, and ask for approval; art is a matter of taste.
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
