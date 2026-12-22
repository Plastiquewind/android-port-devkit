---
name: go-public
description: "Prepare a private Android port repository to become public once its first playable Android version exists: the port's own README with a Status and priorities section, the GitHub issue forms (priorities checkbox, optional save-file ZIP), the language-check issue workflow. Use when the user says the port is playable and asks to publish or open the repository, or when a port reaches its first playable build and the repository is still private. Suggest it then; never run it earlier."
---

# Go public: README and GitHub extras

A new port stays **private** while it is built: the repository holds no README, no issue forms and no issue
workflows, because nobody outside reads them and they describe things that do not exist yet. When the first playable
Android version works on a device (the game starts, shows frames, takes input; `device-loop` proves it), suggest
opening the repository. Everything below is the user's decision, step by step; this skill only prepares files.

## 0. Check it is time

- The game runs on a device and a release APK could be built (`release` skill). If not, say what is missing instead
  of going on. `first-release` lists what usually comes before this point.
- Ask whether to make the repository public now, and whether the first release goes with it. Making it public,
  creating a release and pushing are never done without a yes.
- The repository must hold none of the game's own files or anything derived from them (`game_pc/`, `analysis/`,
  `generated/`, extracted assets). Check `git ls-files` and the history for them first
  (`git log --all --stat -- game_pc analysis generated`). A public repository exposes its whole history; if the
  history holds such files, stop and tell the user before anything else.
- `THIRD_PARTY_NOTICES.md` is no longer the template's TODO (step 1b).
- The port has its own release keystore (`keys/release.jks`, set in `local.json`) and the latest build receipt
  `build/apk/<apk>.json` is signed with it, not with the debug key. If not, make it now (`new-port`, section 4,
  with the user's OK), before anything is published: the first release cannot be built without it.

## 1. The README

Write the port's own README at the repository root, from what exists (read `android/game/port_game.h`,
`android/game/build.json`, `android/port.json`, the manifest). Structure:

1. Title `<Game> for Android` (the game's name, not the repository's), one paragraph on the port and its method (the
   x86 code lifted to C, compiled for ARM64 with a Win32 / Direct3D 9 host; no emulator), an "original port" notice
   right below it (this repository is the original Android port of the game, its official builds are published only
   on its Releases page, and builds from forks are made and supported by their authors, not by this project; link
   the Releases page), a work-in-progress notice
   with the real status, a "bring your own game" paragraph, and an unofficial fan-project disclaimer naming the
   rights holders.
2. **Status and priorities.** Keep exactly this heading: the issue forms link to `#status-and-priorities`. List the
   priorities in order (the renderer the port is built and tuned for, the input device it is played with, the
   cooling it needs) and say what is secondary, so a reporter sees it before filing. Ask the user for the
   priorities; do not guess them from the code. Then the GPU rule every port follows: only Adreno GPUs are
   supported. Add this paragraph unchanged:

   > **Only Adreno GPUs are supported.** Devices with any other GPU (ARM Mali or Immortalis, Samsung Xclipse,
   > Imagination PowerVR and others; this includes most Exynos, MediaTek and Google Tensor devices) may run the
   > port, but problems on them are not investigated or fixed, and bug reports from them are closed. The launcher
   > says so once, before the first start. Pull requests that fix something on another GPU are considered, but the
   > maintainer has no way to check that they work: such a pull request must not change anything on Adreno, must
   > include evidence from the contributor's own device (device, GPU, driver version, before and after), and may
   > break again in a later release without notice.

   The launcher's warning is `"adrenoOnly": true` under `app` in `android/port.json`; check it is set.
3. Requirements, configure, build, identity, releases and update checks, install and supply the game, checks,
   layout. Describe only what exists.
4. **License and credits.** Do not copy this section from another port's README: each port's history differs, and a
   copied one credits the wrong origin. Only the first port, the one the shared repositories were made from, was
   built directly on phys-winner's ports. Every later port runs on those shared repositories, so its credits say:
   - GPL-3.0-or-later, see `LICENSE`;
   - what was written for this port (its own game layer; and, for a 64-bit port, the 64-bit host and lifting tools);
   - that it runs on the shared repositories made from the first port by this port's author (link that port: the
     shared repositories' `THIRD_PARTY_NOTICES.md` name it), and anything taken from another port (touch controls,
     launcher options), naming it;
   - what those repositories hold from phys-winner's ports, by way of their Unreal Tournament 3 port, piece by
     piece, as each shared repository's `THIRD_PARTY_NOTICES.md` states it at the current pin: the Win32 /
     Direct3D 9 host and runtime (Heroes V, itself based on The Void), the x86 lifting tools (The Void and Heroes V;
     a 64-bit port uses only the OpenGL ES renderer's Direct3D 9 from the host), the launcher and `zipmount.c`
     (their launcher base), DXVK's Android WSI (Frostpunk), the build tools;
   - the third-party components by name, pointing at `THIRD_PARTY_NOTICES.md`, the thanks to phys-winner, and any
     image in the repository that is not the port's own, with its source and license.

   Name only components the APK really ships: list the built APK's `assets/native-licenses/` and `lib/arm64-v8a/`
   (a 64-bit port ships no OpenAL Soft or Oboe).

Ask the user to read it before it is committed.

## 1b. The third-party notices

`THIRD_PARTY_NOTICES.md` at the root is what the launcher's licenses page shows, and a new port starts with the
template's TODO there. Before going public it must be filled: the same origin as the README's credits, the
retained-notice table of the host and lifter (from their `THIRD_PARTY_NOTICES.md` at the current pins), the shipped
native libraries with the file names of `assets/native-licenses/` in the built APK, and a section on the game: its
rights holders, the middleware found in its images (look for the names in the executable and in its
`Binaries` folder rather than guessing), which of its modules are translated into `lib<library>.so`, and that none
of the game's files are in the repository. If it still holds the TODO, write it before anything goes public.

## 2. Issue forms and workflows

The files are in this skill's `assets/github/`. Copy them into the repository's `.github/` and fill them in:

```powershell
$skill = "<path of this skill>"
Copy-Item "$skill/assets/github/ISSUE_TEMPLATE" .github/ISSUE_TEMPLATE -Recurse
Copy-Item "$skill/assets/github/scripts" .github/scripts -Recurse
Copy-Item "$skill/assets/github/workflows/*" .github/workflows/
Copy-Item "$skill/assets/github/pull_request_template.md" .github/
```

- `OWNER/NAME` in `ISSUE_TEMPLATE/config.yml` (the search link) and in `bug_report.yml` and `feature_request.yml`
  (the link to the README's priorities) becomes the real repository.
- The required "Project priorities" checkbox, in both forms: add the priorities as the README states them after the
  link, in the label (for example the supported GPU driver, the input device, the cooling), and what gets less
  attention. Keep the sentence that only Adreno GPUs are supported.
- The required "GPU" field of `bug_report.yml` (Adreno or Other) stays as it is: `triage-issues` and the form check
  rely on it. The diagnostic report's GPU line is the authority when the two disagree.
- `pull_request_template.md` asks a change aimed at another GPU for evidence from the contributor's device and a
  statement that nothing changes on Adreno; it needs no edits.
- The optional "Save file" field of `bug_report.yml`: replace its `TODO` with the real folder where the port keeps
  saves (`Android/data/<package>/files/userdata` or the `PORT_GAME_STORAGE` path). Saves go in as a ZIP: GitHub
  accepts few other file types.
- Check the YAML parses (`python -c "import yaml,sys; [yaml.safe_load(open(p, encoding='utf-8')) for p in sys.argv[1:]]" .github/ISSUE_TEMPLATE/*.yml`):
  a `: ` inside an unquoted description breaks a form.
- Two issue workflows, both without a secret, and both need Actions enabled:
  - The language check (`issue-language.yml`) asks for English and closes such issues after 7 days.
  - The form check (`issue-form.yml`, script `scripts/issue_form_check.mjs`) labels each new issue `needs-triage`,
    and labels one whose body is not from a form or misses a required field `needs-form` with a comment naming the
    missing fields. A daily sweep removes `needs-form` once the body is complete and closes, as not planned, those
    still incomplete after 7 days. A bug report from a GPU other than Adreno (by the diagnostic report's GPU line,
    else the form's GPU field) also gets `gpu-unsupported`; the check never closes it for that. Owners, members and
    collaborators are never checked, so a test from the owner's account stays silent: test with an issue from a
    second account.
  - Create the labels the two checks use once, before the first issue arrives, with exactly these colours and
    descriptions, so that every port's issue list looks the same (`--force` updates a label that already exists):

    ```powershell
    gh label create needs-triage --color ededed --description "New issue, not yet looked at" --force
    gh label create needs-form --color ededed --description "Not from a form or missing a required field" --force
    gh label create "needs English" --color ededed --description "Not written in English; asked to translate" --force
    gh label create gpu-unsupported --color B60205 --description "Report from a GPU other than Adreno; only Adreno is supported" --force
    ```

  After going public, open a test issue in another language and one in free text from a second account, then read
  each run's log (`gh run list`, `gh run view <id> --log`), not only its green tick. Duplicates and scope are not
  automated: a workflow that asked GitHub Models whether an
  issue repeats another stopped working when GitHub retired that service on 30 July 2026, and it had failed
  silently for weeks. Do not rebuild one on a service that needs a model call and a secret; `triage-issues` finds
  duplicates and several-problems issues when the maintainer goes through them.

Commit this on a branch as its own commit, separate from code.

## 3. Publishing

Only after the user says yes to each, one at a time:

1. The repository's description, set in the same step as the visibility: a public repository without one shows an
   empty line under its name in search results and on the user's profile. Draft it in one line, in the shape
   `Native Android ARM64 port of <Game> (<store> PC build): static recompilation, Win32/D3D9 host, DXVK on Turnip.
   Bring your own game.`, show it with the visibility question, and after the yes:
   `gh repo edit <owner>/<name> --description "<text>"`, then
   `gh repo edit <owner>/<name> --visibility public --accept-visibility-change-consequences`. Check both with
   `gh repo view <owner>/<name> --json description,visibility`.
2. The first release (`release` skill). Set `app.github` in `android/port.json` to `<owner>/<name>` and commit it
   before that release's APK is built: the launcher reads it from the APK, so a first release built without it
   shows no GitHub link, no Releases and no update check, and its players are never offered the next release.
   After the release, `.github/workflows/update-manifest.yml` builds `update.json`.
3. Repository settings the user may want: topics, issues enabled, Discussions off or on.

Report what was created and what is still open.
