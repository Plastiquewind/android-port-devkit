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
  of going on.
- Ask whether to make the repository public now, and whether the first release goes with it. Making it public,
  creating a release and pushing are never done without a yes.
- The repository must hold none of the game's own files or anything derived from them (`game_pc/`, `analysis/`,
  `generated/`, extracted assets). Check `git ls-files` and the history for them first
  (`git log --all --stat -- game_pc analysis generated`). A public repository exposes its whole history; if the
  history holds such files, stop and tell the user before anything else.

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
   priorities; do not guess them from the code.
3. Requirements, configure, build, identity, releases and update checks, install and supply the game, checks,
   layout, license. Describe only what exists.

Ask the user to read it before it is committed.

## 2. Issue forms and workflows

The files are in this skill's `assets/github/`. Copy them into the repository's `.github/` and fill them in:

```powershell
$skill = "<path of this skill>"
Copy-Item "$skill/assets/github/ISSUE_TEMPLATE" .github/ISSUE_TEMPLATE -Recurse
Copy-Item "$skill/assets/github/scripts" .github/scripts -Recurse
Copy-Item "$skill/assets/github/workflows/*" .github/workflows/
```

- `OWNER/NAME` in `ISSUE_TEMPLATE/config.yml` (the search link) and in `bug_report.yml` and `feature_request.yml`
  (the link to the README's priorities) becomes the real repository.
- The required "Project priorities" checkbox, in both forms: add the priorities as the README states them after the
  link, in the label (for example the supported GPU driver, the input device, the cooling), and what gets less
  attention.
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
    still incomplete after 7 days. Owners, members and collaborators are never checked, so a test from the owner's
    account stays silent: test with an issue from a second account.
  - Create the labels `needs-triage` and `needs-form` (and `needs English`) once, before the first issue arrives.
  After going public, open a test issue in another language and one in free text from a second account, then read
  each run's log (`gh run list`, `gh run view <id> --log`), not only its green tick. Duplicates and scope are not
  automated: a workflow that asked GitHub Models whether an
  issue repeats another stopped working when GitHub retired that service on 30 July 2026, and it had failed
  silently for weeks. Do not rebuild one on a service that needs a model call and a secret; `triage-issues` finds
  duplicates and several-problems issues when the maintainer goes through them.

Commit this on a branch as its own commit, separate from code.

## 3. Publishing

Only after the user says yes to each, one at a time:

1. `gh repo edit <owner>/<name> --visibility public --accept-visibility-change-consequences`
2. The first release (`release` skill). Set `app.github` in `android/port.json` to `<owner>/<name>` and commit it
   before that release's APK is built: the launcher reads it from the APK, so a first release built without it
   shows no GitHub link, no Releases and no update check, and its players are never offered the next release.
   After the release, `.github/workflows/update-manifest.yml` builds `update.json`.
3. Repository settings the user may want: description, topics, issues enabled, Discussions off or on.

Report what was created and what is still open.
