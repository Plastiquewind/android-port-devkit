---
name: try-changes
description: "Take changes from a fork, or try an experimental change, without risking main: assess each change's risk first and let the user choose, work on try/ branches in every repository it touches (shared ones included), test the branch builds against a build of main on the same save, device and renderer, and merge only after the tests pass and the user says so; if a regression slips through, bisect it by repository and then by change. Use whenever the user asks to look at a fork's commits, port something from another project, try an optimisation, a new approach or a risky refactor, or says 'let's experiment', 'try this', 'is anything in that fork useful'."
---

# Try changes from a fork, or an experiment

Everyday fixes go straight to main. A change that comes from someone else's fork, or one whose effect nobody knows
yet, does not: it can be right on paper and still break the game on one GPU after a few minutes. A shared-repository
change reaches every port that pins it. Threading, locking and wait changes are the worst kind: they shift thread
timing, and timing brings out races elsewhere (in DXVK, a driver, the game) that show up only now and then.

## 1. Assess the risk before touching code

Read every change first (`git log -p`, the fork's compare view) and write one line per change for the user:

| Change | Repository | Touches | Fails how | Risk |
| --- | --- | --- | --- | --- |
| Cache GL sampler state per slot | host | GLES renderer state | wrong textures, at once | medium |
| Fewer wakeups for multi-object waits | host | every guest thread's timing | rare freezes after minutes, one GPU | high |
| Settings saved on pause | game | Java lifecycle | lost settings | low |

- **Repository:** a shared repository (`ext/<name>`) reaches every port, the game repository only this one.
- **Touches:** threads, locks, waits, memory ordering and GPU synchronisation (queries, fences, flushes) are high
  risk however small the diff; renderer state caches are medium; isolated code covered by a test is low.
- **Fails how:** at once and everywhere (cheap to catch) or intermittently on one device (needs long runs).
- What the change claims to gain, and whether it was measured.

Let the user pick what to try. Leave out what gains nothing measurable. A fork's code is GPL like the port, so it
may be used; commit messages describe the change itself, not where it came from.

## 2. Branch in every repository it touches

Nothing goes to main yet. In each repository, from its main:

```powershell
git -C ext/<name> switch main
git -C ext/<name> switch -c try/<topic>
git switch -c try/<topic>                  # the game repository, when the game or its pins change
```

One change per commit, so a single change can be dropped later. Build the test APK from the branches with a dev
version above the installed one (`release` skill, section 1: the suggested number and its versionCode), so it
installs over the player's build with `-r`:

```powershell
python ext/android-port-build/tools/build_apk.py --version <next>-dev
```

Keep a baseline APK built from main with the same `--version`, and copy each APK under its own name in `build/`
(gitignored), since every build writes the same `build/apk/<apk>`.

## 3. Test the branch against main

Follow `device-loop` (back up the saves first, restore them and the launcher settings after) and compare the
branch build with the baseline on the same save, the same place in the game, the same renderer and a similar
temperature (`perf-profile`).

- **Every renderer the change reaches** (DXVK and OpenGL ES for host changes) and every GPU family at hand.
- **Long runs for timing-sensitive changes:** threads, locks, waits or GPU synchronisation need several runs of
  10,000 frames or more on each device (about three minutes at 60 fps); a freeze or stall may come after
  minutes, on one device only.
- **Errors in the log:** run the same steps on the baseline before blaming the branch, so warnings that predate it
  are not counted.

Report the numbers to the user: frame rate both ways, runs and frames without a problem, what is not tested.

## 4. Merge only with the user's OK

When the tests pass and the user agrees, bring each branch onto main, shared repositories first:

```powershell
git -C ext/<name> switch main
git -C ext/<name> merge --ff-only try/<topic>   # rebase the branch onto main first if main moved
```

Push each shared repository (asking first), then move the pins in the game repository and commit them on main.
Delete the `try/` branches afterwards. Changes left out stay unmerged; say which, and why.

## 5. If a regression slips through

Bisect it on the device with builds that differ in one piece each, the newest pins against the previous release's:

1. **By repository:** the old pins with only one repository moved to the new one (or the reverse). A pin can be
   set for a build with `git -C ext/<name> checkout <commit>`; put the pins back afterwards.
2. **By change, inside the guilty repository:** a branch from the new main with one change put back
   (`git checkout <old commit> -- <file>`, or a revert), built and run as in section 3.

Count a run clean only past the frame where the bad builds failed, and repeat it: one clean run of an intermittent
fault proves little. When the problem is a race elsewhere that the change only brings out, take the change back and
file the race itself in the backlog; a guard that keeps the game running (a timeout, a log line) can stay as a net.
