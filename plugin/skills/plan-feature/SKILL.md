---
name: plan-feature
description: "Plan a new feature of an Android port or of the shared repositories before any of it is built: read the ticket and the code, write a short plan (what the player gets, what is left out, repositories and ports it reaches, steps, checks, open decisions), draw a mockup of anything the player sees, and start building only after the user approves both. Use whenever the user wants to develop, add, build or design something new, or to change how something looks or behaves for players, also when a ticket already describes it. Not for bug fixes, routine work or a change the user has already spelled out."
---

# Plan a feature before building it

A ticket says what is wanted, seldom how it should look or behave, and the user often finds out what they want only
when they see a proposal. A question answered on a mockup costs a minute; the same question after the build costs the
work. So: plan, approval, then code.

## 1. When this applies

| Work | Plan first? |
| --- | --- |
| Something players could not do before: a screen, a menu, an editor, a renderer | Yes |
| A change to how something existing looks or behaves for players | Yes |
| A new capability of a shared repository that ports are meant to use | Yes |
| A bug fix that restores what was meant, a crash, a re-lift, a missing shim, a pin move, a measurement | No |
| A change the user has already spelled out, or a setting from a list approved in `launcher-options` | No |

Size the plan to the work: a small feature needs a few lines, not a document. When a fix turns out to need a new
design, stop and plan it. "Start on the ticket" or "develop this" asks for the feature, so it starts with the plan; it
does not approve a design the user has not seen. When a feature is also an experiment, plan it here first and then
follow `try-changes` for its branches and tests.

## 2. Who does it

- **The main session** writes the plan, draws the mockup and discusses both with the user. A subagent cannot talk to
  the user and does not know what they have said, so planning is never handed over.
- **Opus** suits this phase, because a wrong design costs more than the model. The model is the user's choice: on a
  smaller one, suggest the switch before planning, then go on with what they choose.
- `port-scout` may look things up for a wide search. Subagents that build get approved steps only, with the approved
  plan and mockup in their brief (`orchestrate`, section 5).

## 3. Read first, change nothing

Read the ticket with its comments and linked issues, the code the feature touches, and how it was solved elsewhere in
the shared repositories. Until the approval: no branch, no code, no edit of a ticket, no install. Reading, and a
mockup kept out of git, are fine.

If the plan depends on a fact only an experiment can show (whether the game can really pause, for example), say so and
propose that experiment as the first step, with what happens for either result.

## 4. The plan

Show it in chat, short enough to be read in one go:

1. **What the player gets**, in their words, and how they reach it by touch and by gamepad.
2. **What is left out**, so nobody expects it.
3. **What it reaches**: the repositories, and whether other ports change. In shared code the present behaviour stays
   the default and a port opts in.
4. **Steps** in order, each with how it is checked, and which device or hardware a check needs.
5. **Risks** worth knowing: saves, performance, a renderer or a device it may not work on.
6. **Decisions for the user**, each with a recommendation and its reason.

Anything the user did not ask for (a limit, a note on the screen, an extra setting) is marked as a suggestion. It
enters a ticket or its acceptance criteria only after the user agrees to it.

## 5. The mockup

Needed for everything the player sees: a screen, a panel, an on-screen control, a new kind of row, a dialog. Not
needed for work without a visible part; say that in the plan.

- Draw what is there already, not a generic design: the launcher's fonts (`titleFont` in the `theme`, and the fonts
  in `ext/android-port-launcher/android/src/port/launcher/Ui.java`), the port's colours (`theme` in
  `android/port.json`), its section headings and its kinds of control.
- Show it in its place at the device's proportions: over a picture of the game if it lies over the game, beside the
  on-screen controls if both can be visible.
- Show the states that matter: closed, open, a list opened, selected with a gamepad, a long text in another language.
- Show how it is opened and closed, by touch, by gamepad and with Back, and what keeps it clear of the game's own
  touches and of the system's edge gestures.
- Where two designs are both sensible, show both and recommend one.

Any means of showing a picture or a page in the session will do. A mockup is a throwaway: keep it out of git, and any
game picture in it out of anything published.

## 6. Approval

End with one plain question that names what is being approved: the plan, and the mockup when there is one. Then stop.

- A yes to that question is the approval. A question, a comment or a wish is not: answer it, change the plan or the
  mockup, show the changed part, and ask again.
- The approval covers building and testing what was shown. Pushes, pins, releases, new names and installing on a
  device the user is playing on keep their own yes.
- When the work has a ticket, record the approved plan in it, with the date.

## 7. While building

Follow the approved plan. Small choices inside it are yours; name them in the report. When something visible, the
scope, the repositories it reaches or a decision the user made has to change, stop, show what changes and why, with a
new mockup if it can be seen, and ask before going on. In the final report, compare the result with the plan: what is
done, what differs, and what was not checked.
