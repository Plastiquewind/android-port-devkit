---
name: orchestrate
description: "Decide which Claude model a piece of port work needs and whether the main session does it or hands it to one of this plugin's subagents (port-scout, device-runner, port-builder, perf-runner, crash-analyst, change-reviewer): Opus for a port's first lift and first device run, unexplained crashes and lifter or host design; Sonnet for bounded changes with tests, device runs and reviews; Haiku for lookups and log reading. Covers the session model per phase, briefs for subagents, what is never delegated, one writer per device and per repository, and when to escalate to a stronger model. Use at the start of any port session, before spawning a subagent, when the user asks which model to use, or says a task is too slow, too costly or beyond the current model."
---

# Orchestrate: the main session and its subagents

The main session is the orchestrator: it holds the user's goal, decides, and owns everything that changes shared
state. Subagents do bounded pieces and report back; each one starts cold, with only its brief, and runs on the model
its definition pins. Matching the model to the work keeps hard problems on a model that can solve them and keeps the
routine ones cheap and fast.

## 1. The main session's model, by phase

The main session's model is the user's choice (the model picker, or `/model` in a terminal). Suggest a switch when the
phase changes; do not carry on a first bring-up on a small model to save cost, because a wrong turn there costs far
more than the model.

| Phase | Main session | Why |
| --- | --- | --- |
| `check-existing-ports`, `new-port` up to a launcher that opens | Sonnet | Fixed procedure, real commands, little to infer |
| First `analyze-and-lift` of a game and its first run on a device, until the game reaches its menu | **Opus** | Unknown engine, unresolved control flow, missing shims and crashes that interact; every decision shapes the port |
| An unexplained crash, hang or corruption (`triage-crash` finds no usual cause) | **Opus** | Reasoning across lifted C, host, memory order and driver |
| Changes to `x86-recomp-lifter` passes, the host lock, the guest CPU model or anything every port relies on | **Opus** | Must keep every existing port working (`try-changes`) |
| Planning a feature: the plan, the mockup and the talk with the user (`plan-feature`) | **Opus** | A wrong design costs more than the model, above all in code every port shares; once approved, most of the building fits Sonnet |
| Routine iteration on a port that already plays: a shim, a re-lift, a launcher option, a known crash class | Sonnet | Bounded, testable, the skill says how |
| `perf-profile` measuring; interpreting the numbers into a change | Sonnet; Opus when the bottleneck is not obvious | Measuring is procedure, the cause is not always |
| `steam-integration` in one port | Sonnet; Opus for a change in the launcher's `android/steam` | The port adds data and a small shim; the shared code handles every player's saves and sign-in |
| `first-release` audit and its routine steps (input, menus, languages, launcher) | Sonnet | Each step is bounded; its crashes and memory-order faults follow the rows above |
| `triage-issues`, `sync-issues`, `reply-to-issue`, `release`, `go-public`, `launcher-art` | Sonnet | Judgement on text, approvals stay with the user |

Haiku is not a main-session model for port work; it is for subagents whose answer the orchestrator checks.

## 2. The subagents

Defined in this plugin's `agents/`, each with its model pinned in its frontmatter. Call them with the Agent tool by
their plugin name (`subagent_type: "android-port-devkit:port-scout"`); a call may override the model
(`model: "opus"`) when one task is harder than its kind usually is.

| Agent | Model | Does | Never |
| --- | --- | --- | --- |
| `port-scout` | Haiku | Read-only lookups: address to module and `sub_XXXXXXXX`, call sites, config values, which files hold what, grepping saved logs | Edit, run builds, touch the device |
| `device-runner` | Sonnet | One `device-loop` pass: free space, install, start, wait, collect log, crash journal and logcat into `build/crash/<date>/`, summarise | Uninstall, clear data, edit saves or configuration without the brief saying so |
| `port-builder` | Sonnet | One bounded change in one repository with its test: a Win32 shim (`implement-win32-api`), a re-lift (`relift-function`), a launcher option, a build fix | Push, tag, move a pin, change more than the brief names |
| `perf-runner` | Sonnet | `perf-profile` measurements on a given build and scene, with thermal state; returns the report table | Change code, draw conclusions past the numbers |
| `crash-analyst` | Opus | `triage-crash` from collected evidence to a cause, with the evidence and a proposed fix | Edit code, touch the device (it asks for more evidence instead) |
| `change-reviewer` | Sonnet | Reviews a diff in a shared repository against the rules: game-neutral, existing ports keep working, host lock rules, `check_host_generic.py`, real commands in skills | Edit; it reports findings only |

## 3. When to delegate, and when not

Delegate when the piece is bounded, its result can be stated in a few lines, and the orchestrator can check that
result: lookups that would otherwise flood the main context with search output, a device run that takes minutes,
a measurement series, an independent review. Run independent pieces in parallel (a `port-scout` lookup while a
`device-runner` pass runs).

Keep in the main session:

- Anything that publishes or is hard to undo: pushes, tags, releases, GitHub comments, making a repository public,
  moving a submodule pin, merging a `try/` branch. These need the user's yes, and the user talks to the main session.
- Planning a feature (`plan-feature`): a subagent cannot talk to the user or know what they said. Nothing is built, by
  the main session or a subagent, until the user has approved the plan and, for anything visible, the mockup.
- Decisions about the player's data on the device (deleting files, changing configuration), and any test that can upload
  saves to the player's Steam Cloud.
- The first bring-up's decisions themselves; subagents may gather for them.
- Work smaller than the brief that would describe it.

## 4. One writer at a time

- **The device.** Only one agent installs, starts or stops the game at a time; parallel device work gives logs that
  belong to the wrong run. Read-only `port-scout` work may run alongside.
- **A repository.** Two `port-builder` agents never edit the same repository at once. For parallel changes in one
  repository use worktree isolation (`isolation: "worktree"`) and merge in the main session.
- **`ext/<name>/`.** A shared-repository change is made by one agent on a branch inside the submodule
  (`git -C ext/<name> switch main` first); the main session reviews it (`change-reviewer`), then commits the pin.

## 5. The brief

A subagent knows nothing of the conversation. Every brief gives:

1. The game repository's absolute path and, for device work, the serial.
2. The skill to follow, by name, and the section if only part applies.
3. The concrete inputs: addresses, file paths, build to install, the scene to measure, the log lines that matter.
4. What done is, and the shape of the answer (a table, a file:line list, a diff summary, a cause with evidence).
5. For a step of a planned feature: the approved plan and mockup, and which step this is.
6. What it must not do, when the agent's own limits are not enough for this task.

Example:

```text
Game repository: C:\Ports\ExampleGameRecomp (device serial R5CX00000).
Follow device-loop sections 1-4. Install build/apk/examplegame.apk, start through the launcher, wait 90 s or until
the crash monitor shows. Save log, crash journal and logcat under build/crash/<today>/.
Answer: did it reach the main menu (from the log's last lines), the crash journal's first 20 lines if any, the paths
of the saved files.
```

## 6. Check, then escalate

A subagent's report is evidence, not a fact: before acting on it, check the part the next step depends on (open the
`sub_` it named, read the log lines it quoted). Escalate one model up when:

- a Haiku lookup comes back empty, ambiguous or contradicts what is known: rerun it on Sonnet with what was missing;
- a Sonnet `port-builder` fails the same test twice, or its fix needs a change outside the brief: stop it, take the
  problem to the main session, and switch the main session to Opus if it is a design question;
- a `crash-analyst` on Opus names no cause: collect more evidence (a `--diagnostics` build, call rings, a `[stall]`
  block) before trying again, rather than guessing.

Going down a model is fine once a problem is understood: after Opus finds the cause, the fix and its test usually fit
a `port-builder`.
