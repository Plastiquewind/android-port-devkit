---
name: release
description: "Publish a release of an Android port built with android-port-build: suggest a version from what changed since the last release and tag the chosen one, check the derived versionCode, build with the release keystore (PORT_KEYSTORE), create the GitHub release with the APK, and get update.json built so installed launchers offer the update. Use whenever the user wants to cut, tag, sign, publish or ship a release or a test build for players, bump the version, set up update checks, asks which version number fits, or asks why an update does not install or is not offered."
---

# Release a port

A release is outward-facing and hard to undo: a published tag, a signed APK players install, and an update offer every
installed launcher sees. Ask the user before each of: creating the tag, pushing, creating the GitHub release. The
version number is theirs too: suggest one from what changed (section 1) and let them choose.

Show every text players will read as a draft first: the release title and notes, and any later edit to a published
release, however small. Publish only the exact text the user approved. Release title and notes follow one pattern
for every port (section 4). When the port already has releases, read the latest one (`gh release view`) before
drafting, so the new notes match its wording.

## 1. Suggest the version

Read what changed since the last release before naming a number. In the game repository:

```powershell
gh release list                                   # the latest release and its tag
git log --oneline <last tag>..HEAD
git diff --submodule=log <last tag> HEAD -- ext   # what the moved pins bring
```

List the changes players notice, one line each, and let the biggest one decide:

| The biggest change | Raise | After 0.1.5 |
| --- | --- | --- |
| Fixes, better speed, a new setting or choice, a small change to a feature that exists | PATCH | 0.1.6 |
| Something players could not do before: a new screen, menu, editor or renderer | MINOR, PATCH back to 0 | 0.2.0 |
| The user calls the port finished | MAJOR | 1.0.0 |

- Several small changes stay a PATCH: their count does not matter, only the biggest.
- When nothing players notice has changed, say so and suggest not releasing.
- 1.0.0 never follows from a list of changes. Suggest it only when the user says the port is finished.
- A first release is `v0.1.0`.

Show the user the list, the suggested number and the reason in one line, then let them choose: "0.2.0: the layout
editor is new; the other four changes are fixes."

Trial builds carry the number suggested when they are made, with a suffix (`0.2.0-dev1`). That number is a working
name, not a decision: work the suggestion out again before the release, because the changes may have grown. It can
rise freely. A release below a trial build cannot be installed over it, since Android refuses the lower versionCode;
tell the user when a device has such a trial build.

### Tags and versionCode

Tags are `vMAJOR.MINOR[.PATCH][-dev|-alpha|-beta|-rcN]`, with at most one digit after a suffix. `build_apk.py`
takes the version from a `v*` tag on the checked-out commit (or `--version`) and derives the versionCode from it:

```
versionCode = MAJOR*1000000 + MINOR*10000 + PATCH*100 + S
S: dev = 10+N, alpha = 30+N, beta = 50+N, rc = 70+N, final = 99
0.2.0-dev -> 20010   0.2.0-rc1 -> 20071   0.2.0 -> 20099   1.0.0 -> 1000099
```

Check that the new versionCode is higher than the installed and every published one: Android refuses a lower one
without an uninstall, and an uninstall deletes the player's saves. Avoid `v0.22`-style minors (0.22 sorts above 0.3
by this formula, not below). A port that inherited a higher versionCode from somewhere else must keep going up from
it.

## 2. Make sure the tree is the release

```powershell
git status                     # clean; nothing untracked that the build reads
git log --oneline -5
python ext/android-port-launcher/tools/launcher.py check --spec android/port.json
```

Check the signing key before anything else, and before the version is even proposed: `keys/release.jks` (or the
`keystore` in `local.json`, or `PORT_KEYSTORE`) must exist, and the latest receipt `build/apk/<apk>.json` should
say `signing` with that keystore, not `debug keystore`. If the port has no keystore yet, `new-port` should have made
one; make it now as described there (with the user's OK), and tell the user that the debug-signed build on their
test device will not take the release as an update: back its `userdata` up before switching. If the receipts are
debug-signed while a keystore exists, `local.json` does not point at it; fix that first.

In a public port, check that its issue forms, workflows and labels are those every port has (`go-public`, section 2):

```powershell
python "<path of the go-public skill>/tools/github_files.py" check --labels
```

On a difference, stop and bring the port in line first (`write`, commit; `labels` with the user's OK). The new forms
become visible with the push, so a release that adds or removes a renderer is pushed together with them.

Run the repository's checks (its README lists them) and a device run of the exact build (`device-loop`).
`android/port.json` must have `app.github` set to `owner/repo` before this build, for the launcher to show the
GitHub link and Releases and to check for updates. The value is built into the APK: a release built with it empty
never checks, and above all a first release built that way leaves its players without the next one. If it is
empty, set it, commit, and only then tag and build.

When `android/port.json` has `app.steam`, look at that row of `ext/android-port-launcher/docs/INTEGRATION.md` at the
current pin. While it says "not for releases yet", stop and ask the user whether this release may carry it; without a
yes, take the key out for the release. With a yes, the device tests of `steam-integration` (section 4) must have passed
with this launcher pin, and `git -C ext/android-port-launcher status` must be clean: a test build that refuses uploads
must never reach players.

## 3. Tag and build with the release key

```powershell
git tag v0.2.0-dev
$env:PORT_KEYSTORE = "keys\release.jks"                      # or "keystore" in local.json
$env:PORT_KEY_ALIAS = "release"                              # or "key_alias"
$env:PORT_KEYSTORE_PASSWORD_FILE = "keys\release.password"   # or "keystore_password_file"; or PORT_KEYSTORE_PASSWORD
python ext/android-port-build/tools/build_apk.py
```

- Without a keystore the APK is signed with the local debug key, and it will not install over a release (nor a
  release over it). Check the build's output and the receipt `build/apk/<apk>.json`: version name, versionCode and
  signing.
- Every release of a port uses the same keystore forever. Losing it means no updates for existing installs. `keys/`
  is gitignored; never commit, print or upload the keystore or its password, and remind the user to keep a backup
  outside the repository if none exists.
- A new keystore belongs to a port's setup (`new-port`, section 4), not its first release, and is made only with the
  user's OK; one per port, never another port's.

## 4. Draft, then publish (with the user's OK)

**Title:** the bare tag, such as `v0.2.0`, always passed as `--title`; never a title like "<Game> for Android
0.2.0". Without `--title` the release can be created with no title at all, and GitHub then shows something else.

**APK name:** `<game>-<version>.apk`, the game's name in lower case with hyphens and the version without `v`, such
as `example-game-0.1.8.apk`. The build writes `build/apk/<apk>` without a version, so copy it to that name for
the upload; the asset's name is the file's.

**Notes for a port's first release**, in this shape:

```markdown
First public build of the native Android ARM64 port of **<Game>** (<store> PC build).

**Work in progress.** Priorities: <the README's priorities, one line>. Everything else is secondary.

**Bring your own game.** The APK contains no game assets. Copy `<folders>` from your <store> installation to the device (for example `/sdcard/<Game>/game`, or a ZIP) and choose it in the launcher on the **Game** page.

- Android 11 or newer, arm64-v8a. Tested on <device> (<SoC>, <GPU>).
- Bundles DXVK <version> and Mesa Turnip <version>, both built from source.
- <Only with the PanVK renderer:> Also ships Mesa PanVK <version> by <author>, a finished driver not built here, for Mali GPUs, experimental.
- The launcher checks this repository's releases for updates.

See the [readme](https://github.com/<owner>/<repo>#readme) for status, build instructions and licenses.
```

**Notes for every later release**, in this shape:

```markdown
**<version without v>**

- Fixed: <what the player saw, on which devices, in the player's words>.
- <A new feature or setting, named as the launcher or game shows it, and what it does.>

Updating from any earlier version keeps your settings and saves. Tested on <devices>.
```

The last line names no version: "Install over 0.1.5" reads as if only that version could be updated. It is true when
every earlier release has the same package and signing key and a lower versionCode (`versions.json` of the latest
release lists them).

Write what changed for players, not how; nothing about builds that were withdrawn or replaced. Save the draft as
`build/release-notes-<version>.md`, show the user the title, the APK name and the notes, and publish only after
their OK:

```powershell
git push origin v0.2.0
Copy-Item build/apk/<apk> build/apk/<game>-0.2.0.apk
gh release create v0.2.0 build/apk/<game>-0.2.0.apk --title v0.2.0 --notes-file build/release-notes-0.2.0.md
gh release view v0.2.0 --json name --jq .name   # must print v0.2.0
```

Do not mark it as a pre-release if players should be offered it: the launcher ignores pre-releases. After an edit of
a published release's title or notes (`gh release edit`, again only after the user approved the draft), run the
update-manifest workflow by hand so `update.json`, which carries them, follows.

## 5. update.json

The workflow `.github/workflows/update-manifest.yml` (copied from `ext/android-port-launcher/ci/update-manifest.yml`)
runs on each release: it reads every non-draft, non-pre-release release's APK (package, versionCode, versionName,
signing certificate, SHA-256) and attaches `update.json` to the latest release. Launchers read it from
`https://github.com/<owner>/<repo>/releases/latest/download/update.json` at most every 6 hours and on
**Check for updates**, and offer an APK only with the same package and signing certificate.

Once per repository: Settings > Actions > General > Workflow permissions: Read and write; then run the workflow by
hand the first time (Actions > Update manifest > Run workflow).

The workflow must read the signing certificate with apksigner from build-tools 36.0.0 on Java 17, as the launcher's
`ci/update-manifest.yml` does at its current main: the runner's newest build-tools under its default Java failed to
verify release APKs, and the run stayed green with `"signer": null` in `update.json`, which costs players the warning
about an update signed with another key. Before the first release, compare the port's copy with the template
(`git diff --no-index ext/android-port-launcher/ci/update-manifest.yml .github/workflows/update-manifest.yml`; only the
header's repository name should differ) and copy it again when it lags. `--require-signer` in the template needs the
launcher pin at the commit that adds it or later; with an older pin, keep the Java 17 and build-tools 36.0.0 steps and
leave that flag out until the pin moves. Locally, for checking:

```powershell
python ext/android-port-launcher/tools/update_manifest.py --repo <owner>/<repo> --out build/update.json
```

## 6. Verify

After the workflow ran: the latest release has `update.json` with the new versionCode and a `signer` equal to the
`signer_certificate_sha256` of the build receipt, not `null`:

```powershell
gh release download <tag> -p update.json -O - | python -c "import json,sys; print(json.load(sys.stdin)['latest']['apk']['signer'])"
```

A `null` there is a release left half done: fix the workflow (section 5) and run it by hand before reporting the
release as published. An older install on the device
shows the update in the launcher (About page or **Check for updates**); installing the downloaded APK over it keeps
the saves.
