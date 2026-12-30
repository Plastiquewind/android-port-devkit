# Pitfalls

Lessons from bringing the first ports up on Android with the shared repositories, each paid for with a lost afternoon
or worse. The architecture they refer to is in [ARCHITECTURE.md](ARCHITECTURE.md). Numbers come from a Snapdragon 865
/ Adreno 650 handheld with active cooling; measure your own device before relying on them.

## The device and the player's data

**Incremental installs leak storage.** A plain `adb install` on recent Android installs incrementally and left about
230 MB behind on `/data` per install of a 56 MB APK, until the next reboot: ten installs took a device from 4.4 GB to
1.9 GB free, and a reboot reclaimed about 17 GB. Install with `adb install -r --no-incremental`, which used no extra
space.

**A failed install can delete the app and its saves.** When `/data` dropped below about 1 GB, `adb install -r` failed
with `INSUFFICIENT_STORAGE`, and afterwards the package was gone, and with it `Android/data/<package>/files/userdata`:
configuration and save slots. Check `adb shell df -h /data` before every install and stop when space is short. Keep a
copy of the player's configuration and saves on the PC before risky steps.

**Never uninstall, never lower the versionCode.** Uninstalling deletes userdata. A lower versionCode cannot install
without an uninstall, so the version code only goes up: a port that continues an earlier build's numbering keeps it,
and release versions derive their code from the tag (`build_apk.py`) so that it always rises.

**After a reinstall** the all-files permission may need granting again, and a game that builds its settings on the
first start may exit by itself once (see "First start without settings" below).

## Rendering

**Do not assume Turnip's GMEM path is faster, or even works.** With one Turnip build, a submission of a title scene
never completed in GMEM (tiled) mode and DXVK deadlocked waiting for it (`finishCmdLists` then `waitForIdle`; `nolrz`
and `noubwc` did not help). `PORT_TURNIP_SYSMEM` (`port_game.h`) makes `TU_DEBUG=sysmem` the default for such a game;
`turnip-flags.txt` containing `gmem` turns it off, `autogmem` leaves Turnip's autotune. Newer Turnip builds ran GMEM
without the hang, but for a deferred renderer GMEM saved no GPU time: GPU busy 79% in sysmem or autotune against 95%
with forced GMEM, at the same 60 fps. Measure.

**`flushall` costs about 8% of GPU time.** It is a workaround for a skinning corruption seen on another Adreno GPU; on
the Adreno 650 no glitches showed without it, so it is off by default and only `turnip-flags.txt` turns it back on.

**Engine render scaling below 100% can break the picture** (seen with UE3's ScreenPercentage): the upscale sampled the
whole buffer and the frame nested inside itself. Lower the game's resolution instead.

**Resolution comes from the game, not the command line.** DXVK listed only the display's mode, and games snap
fullscreen sizes to listed modes; the bridge now lists the 16:9 sizes up to the display, and the launcher can write the
resolution into the game's own settings.

**Sizing the Android surface to the back buffer did not work.** `ANativeWindow_setBuffersGeometry` at the game's
resolution (to let the display scale instead of a GPU blit) cropped and zoomed the picture and made `vkQueuePresent`
take 2.2 ms of CPU: DXVK's presenter or the WSI still assumes the display size.

**`d3d9.floatEmulation` is not where GPU time goes.** DXVK already uses the lighter mode on Turnip; `False` gave no
gain.

**Windowed mode may not be tested by the game.** One game crashed at startup with `Fullscreen=False` (a null guest
read); keep games fullscreen unless windowed mode was verified.

**Screenshots lie about colours.** The picture looks washed out while `adb exec-out screencap` runs (composition during
capture), not in play.

**Temporal upscaling and frame generation need motion vectors**, which Direct3D 9 era renderers do not produce; FSR 1
(in `postfx.c`) is spatial, and its quality was judged poor.

## PanVK on Mali GPUs

Seen on one phone, a Mali-G78 with the pinned driver; other Mali generations may differ. How to add and measure it:
`launcher-options`, section 7, and `perf-profile`, section 6.

**Every barrier ends a GPU job.** 400 small texture copies took 13 ms with a barrier each and 0.75 ms with one for all.
Group uploads, and keep clears, copies and draws in one render pass where the order allows it.

**No memory is both coherent and cached.** DXVK put textures the CPU reads again into uncached memory, and movies ran at 25
to 29 fps. Kept in ordinary memory until their upload, the same movie ran at almost 60.

**Mali GPUs may have no DXT.** Those textures are stored as ETC2. Converting them while the render thread waited caused
most of the long frames where a game streams textures; background threads, and a compute shader for large ones, removed
most of them. The shader ran seven times as fast with its work groups counted in z instead of x or y.

**A draw without effect can be very slow.** Draws that wrote no colour and had no depth or stencil buffer took 260 to
560 ms each, and one scene ran at about 1 fps. They are left out now, unless a query counts them. The reason is unknown.

**Quickly linked pipelines draw wrongly.** With `VK_EXT_graphics_pipeline_library` alone a title screen was a flat colour.
In play they serve only until the optimized pipeline is ready, and no wrong frame was caught, so the extension stays on.
Turning it off (`dxvk.enableGraphicsPipelineLibrary = False`) costs stutter.

**One frame ahead of the GPU.** A 64-bit game that waited on an event query every frame never made the GPU look busy, and
Android kept its clock low: 28 fps. With the host's event-query helper (`HOST64_EVENT_LAG`) it ran at 45 on a cool phone,
less on a hot one. On Turnip the same helper was reported to leave that game polling for ever; the cause was not found, so
the port turns it on for PanVK only. In a 32-bit game the same
idea gained nothing: the render thread then waited for occlusion results instead.

**Targeted wakes are for PanVK only.** Waking only the waits on a signalled object saved a fifth of the busiest thread's
time in one game. On Turnip an earlier version lost occlusion results after thousands of frames, seen in open areas, so a
short or indoor test does not clear it.

**The phone's limits come first.** The governor raised the GPU clock only at a very high load (about 95% in one
game), the GPU's limit fell after about three minutes, and the CPU's followed the skin temperature. That phone had no
performance hints through which an app could ask for more.

## Threads, locks and memory order

**The SetEvent wake storm.** All waits once slept on one global condition variable, so every `SetEvent` (about 20,000
a second when an engine signals its render thread per command) woke every waiting thread, and the host lock was held
3.4 s of every 10 s. Single-object waits now sleep on a per-object bucket (`threads.c`), the event, mutex, semaphore
and single-wait shims skip the host lock, and a bucket is broadcast only when it has sleepers, because bionic's
broadcast is a futex system call even with nobody waiting. When adding any wait or wake path, keep wakes targeted and
free when nobody sleeps.

**x86 store order is not ARM's.** An engine's lock-free render command ring relied on x86's total store order: once the
render thread stopped taking the host lock, it read half-written commands on ARM (a null+4 read). The fix wraps the
ring's publish and consume functions with acquire and release fences in the game layer (`build.json` wraps). Other
lock-free game code can need the same. The signature is a crash in a lifted worker or render thread reading a
just-published object, appearing when a lock that used to serialise the threads goes away. Fix the specific publisher
and consumer; making all guest memory sequentially consistent would cost far more.

**"All guest memory plain" is refused on purpose.** `RECOMP_PLAIN_MEMORY` would let clang hoist a flag-polling loop's
load out of the loop, because guest registers live in C locals; `guest_state_prefix.h` rejects it. Plain stack
accesses (`RECOMP_PLAIN_STACK`, `esp`-relative only) are safe and on.

**Lock order is Direct3D, then host.** Direct3D calls run outside the host lock under their own lock and take the host
lock only for host state. Holding the host lock while waiting for Direct3D deadlocks; the bridge logs the first such
wait.

**Moving work out of the host lock may not raise fps.** Taking Direct3D out of the lock cut gated shim calls from 7.5M
to 0.3M per report and the render thread's lock wait from 10.6 to 4 ms per frame, with fps unchanged: the title screen
was GPU-bound at 1080p. Check GPU busy before optimising CPU.

**Bionic owns thread-pointer slot -1.** The guest CPU block lives in slot -2 (`TLS_SLOT_NATIVE_BRIDGE_GUEST_STATE`).
Using -1 overwrites bionic's own TLS block.

**How the CPU block pointer is read matters a lot.** `recomp_cpu()` used to re-read the slot and null-check it after
every guest store (a store might alias the TLS block for all clang knew), so guest registers were reloaded from memory
too. Reading the slot with an asm statement that names no memory, and assuming it non-null in generated code, shrank
hot functions by 17 to 35% and cut render CPU from 8.0 to 6.5 ms per frame. Any change to that accessor or the memory
model macros needs a look at the generated ARM code of a hot function before and after.

**The x87 window's bookkeeping.** An unsigned window index (so clang knows a store into the window cannot hit the stack
pointer) and a top-of-stack that push and pop leave unchanged shrank x87-heavy functions by 15 to 19%.

## Lifting and building

**MSVC keeps data in `.text`.** The VC9 linker puts export and import directories, strings and debug records into
`.text`; disassemblers decode them as giant junk functions (160 KB of decorated names became one "function" in a C++
runtime). Drop catalogued starts inside data directories, drop metadata roots outside known code in the lift, and
compile remaining junk bodies without optimisation (`optnone_lines` in `build.json`): clang took hours on them at -O2.

**Giant bodies must not de-optimise their neighbours.** A source file over 1 MB with an unoptimised giant was once
compiled whole with `-Dalways_inline=noinline`, so every body in it called `recomp_cpu()` out of line at each register
access (30% of a movie decoder's threads' time). `build_android.split_giants` moves the giants into
`<source>_giants.c`.

**Analysis plans belong to one game.** The call-protocol summary and the x87 plan carry the `edition` tag from
`android/game/build.json` and are refused for another game; a warm-function list made for another game must not be
reused either. They are also not checked against the generated bodies: after a re-lift that changes bodies, delete
`build/call-protocol-v2/` so they are made again.

**ARMv8.2-A is the minimum.** The build targets `-march=armv8.2-a` (LSE atomics inline instead of the outline
`__aarch64_*` helpers); the APK does not run on ARMv8.0-only devices.

**Build from a fresh clone before publishing.** A clean clone of the template showed four bugs a working tree hid:
`fetch_sources.py` running `git` inside a source folder that did not exist yet; the host including a header from a
reference folder that was never published; includes of vendored sources that resolved only through an unrelated
include path; and a lift driver reading a config key the published config never had.

**An allowlist `.gitignore` hides new files.** A repository that ignores everything at the top level (`/*` with `!`
exceptions) silently keeps a new top-level file or file type out of commits until it is listed. Check `git status`
after adding files.

**pcrecomp's upstream stores many files with CRLF.** Clone the fork with `core.autocrlf=false`; every file the lift
uses is hash-pinned (`ext/x86-recomp-lifter/dependencies-lifter.json`), and a checkout that converts line endings
breaks the pins.

**Dispatch registrations at game addresses are refused by default.** `void_dispatch_add` replaces the body at a guest
address only when `void_game_hooks_enabled` is set; otherwise it logs `game hook at 0x... not installed` and does
nothing (a guard against another game's hook addresses). An override registered that way silently never runs.
Link-time wraps (`build.json` `wraps`) are how the game layer hooks game code; confirm any new hook with a one-time log
line.

## 64-bit games

**A packed compare lifted as a scalar one is heard as noise.** The lifter's compare pattern, shared with the 32-bit
lifter, matched `cmpltps` as well as `cmpltss`, so packed compares wrote a mask to lane 0 only and left stale data in
the other three. An audio library's mixer builds masks that way, and the title music came with a high-pitched noise
over it. A 32-bit game once had the same symptom from `punpckh*` unpacking the low half. Run `difftest64.py` over the
middleware DLL itself (its catalogue as the function list, with and without `--clang`): it samples the encodings the
library really uses and found this in minutes. `rcpps` and `rsqrtps` always differ, since the hardware only
approximates.

**`.pdata` is not a function list.** In one large executable it held tens of thousands of entries that were chunks
of other functions rather than starts. It also left out tens of thousands of real functions: leaves that allocate no
stack and call nothing. Catalogue with `catalog64.py`, which uses `.pdata` as one source among several.

**Lane-by-lane SSE stays scalar on ARM64.** The lifter used to write each packed instruction as one C statement per
lane, and clang did not turn those back into vectors. A video decoder's colour conversion then ran at a quarter of
real time: 7 fps for a 30 fps movie. Emitting one `sse_<form>()` helper per instruction, built on vector extensions,
cut the conversion's ARM64 code to about a third. A re-lift with those helpers, plus `--opt-module <decoder>=2`,
brought the movie to full speed. After changing a helper in `cpu64.h`, run `difftest64.py` twice, once with cl and
once with `--clang`, because each compiler builds a different body.

**`ID3DXEffect::GetParameterByName(hParam, NULL)` returns the parameter itself.** A NULL name returns the handle of
the parameter that the first argument names, and that argument may itself be a name string. An engine looked up
every shader constant this way. When the emulation returned 0, no constant was ever set, and every frame rendered
black.

**Run guest threads in parallel, not one at a time.** The 64-bit host first ran one guest thread at a time under a
guest lock, which it handed over every 20000 calls. An engine that splits its frame between a main thread and job
workers then ran on one core, at 7.9 fps. With lifted code in parallel, the host lock held only around shims, the
lifted code at -O2 with direct calls, and keyed wakes (the next item), the same spot ran at 17.4 fps. A spin loop on
`lock cmpxchg` with no call inside also hung New Game under the guest lock, because the workers it waited for never
ran. Parallel threads need every x86 atomic to be atomic on ARM: the lifter turns LOCK read-modify-writes into
compare-and-swap loops and `xchg` with memory into an atomic exchange. Plain stores still follow ARM's weaker
ordering. `debuggerd -b <pid>` (as root) shows where each thread is when something hangs.

**Wake only the waiters a change concerns.** The 64-bit scheduler first woke every blocked thread on every hand-over
of the guest lock. A dozen idle workers each queued for the lock just to test their condition and sleep again, and
the futex traffic took a fifth of the loading thread's time. Together with the two items below, the fix took one
game's start from 150 s to 35 s and its first level load from a hang to 90 s. After the guest lock was gone, one
shared condition variable still woke every idle worker at each critical-section release, and the main thread spent
half its time in the kernel. Each blocked thread now sleeps on a condition variable of its own and is woken by the
keys it waits on; a critical section also spins a while, with the host lock dropped, before it sleeps.

**A sleep must not wait on "any change".** A wait with no keys is woken by every change, which suits a predicate the
scheduler cannot name, but `Sleep(ms)` went through it too. While one guest thread polled with `Sleep`, every
critical section, SRW lock and event the loading thread released took the scheduler's mutex and woke the sleeper,
which found nothing to do and slept again: 40% of the loading thread in futex calls, and the polling thread 80% in the
kernel. `Sleep` now waits on a key nobody notifies, which took one game's start to the menu from 60 s to 30 s and a
level load from 125 s to 33 s. When `/proc/<pid>/task/*/stat` shows a loading thread with as much system time as user
time, look for waits that are woken by changes they do not care about.

**TLS in the host costs a function call.** The host is a dlopened library, so each `_Thread_local` read goes
through `tlsdesc_resolver_dynamic`. Hot paths (the host lock every shim takes, the import a COM thunk serves) keep
per-thread state in the guest CPU's `host` pointer or identify the thread by `__builtin_thread_pointer()` instead.
The saving was small (1.5% of the main thread); profile before moving anything else out of TLS.

**Seeks through stdio cost system calls.** Each `fseek` drops the stream's buffer (1 KB in bionic), so a game that
seeks and reads small pieces paid an `lseek` and a `read` per access: a quarter of the loading thread. The host keeps
the file position itself and reads through a 128 KB `pread` buffer.

**Cache the dispatcher's lookups in a small table.** A binary search per module table on each guest call took a
fifth of the CPU. A 1 MB lookup cache missed the CPU caches and still cost as much; 128 KB, misses included (imports
are no lifted body), fixed it. With parallel threads each thread has its own cache, so it needs no lock.

**`ID3DXConstantTable::GetConstantElement(h, 0)` of an array is not the array.** An engine walks constants by asking
for elements until one describes a single value. Returning the array's own handle made it recurse until the guest
stack overflowed (a fault in the guest stack's guard area right after a level load). Elements and struct members
need handles of their own.

**`SetTexture` inside a pass must reach the next `CommitChanges`.** A GUI that changes the effect's texture between
draws inside one pass expects `CommitChanges` to bind it. When the emulation did not mark the effect dirty, every
draw reused the first texture, and the menu showed black rectangles.

**Effect parameters start at the values their source gives them.** When the effect parser skipped initializers
(`float Scale = 1000.0f;`), an ambient occlusion pass got a radius of 0 and divided by a scale of 0. Its result was
NaN, which `saturate()` turns into 0, and every lit surface came out as a black silhouette against a correct sky and
fog. D3DX uploads defaults at `BeginPass`, and so does the host now. To find which post-process pass breaks a
picture, list its pixel shader in the file `HOST64_FX_WHITE` names: the pass then writes white, so the
picture changes without a restart, and `HOST64_FX_SHOW` logs the constants a shader gets.

**A game may write into a buffer it locked read-only.** One engine filled its static world meshes (terrain, rocks,
cliffs) under `D3DLOCK_READONLY`. On Windows a managed buffer's lock hands over the buffer's own memory, so the writes
land. The DXVK bridge gives the guest a copy, and a read-only copy was never written back. DXVK's read-only lock
uploads nothing either, so every world triangle had zero-filled vertices: trees and characters drew over fog. Buffer
locks now drop the flag. The way there, without restarts, was `HOST64_D3D_KNOBS`. `decls` lists the vertex formats,
and `skip` showed which formats drew nothing visible. `magenta` with `force` showed their pixels never reached the
screen even with depth and culling off. `frame` showed they were drawn into the main pass with sane matrices. Then
`vbdump` showed the game had written real data at Unlock, under lock flags 0x10. Reading a write-only buffer back
through the native side is no evidence: it can return zeros whatever the buffer holds.

## The launcher and the app

**A background start of the Vulkan probe is refused, and must not be cached.** When the launcher opened in the
background (screen off, right after an update), `startService` for the probe failed with "Not allowed to start
service ... app is in background". The launcher used to store that as the build's probe result, leaving the player on
OpenGL ES until the next update; now a refused start leaves no result and the check runs again on window focus. Only
real driver errors and crashes are cached.

**Start through the launcher when testing.** Starting the game activity directly skips the `PORT_*` environment and
the settings the launcher writes, so it tests defaults, not what players run.

**`JNI_OnLoad` needs the game's `PortCrypto` class.** Without it the native library fails to load; the template
ships one with its own constants, which become part of what the game stores: fix them before the first release.

## Steam

**A test can overwrite the player's cloud saves.** A launcher signed in to Steam sends changed saves after every game and
when it is opened. `am force-stop` did not stop an upload, because Android started the job again at once. Sign
the launcher out of Steam before a test, or take the device offline, mobile data included, and restore the saves before
the player signs in or the device goes online again.
After a sync, an older save put back counts as a change made on the device and is uploaded without a question.

**Swiping the game away can stop the whole app.** On one handheld a swipe out of the recent apps force-stopped the
package, which cancels its jobs too, so the saves were sent only when the launcher was opened again. An upload takes
several seconds and the game is paused only a moment before the stop, so sending at the pause would not have helped.

**An empty cloud list proves nothing.** For a game the account does not own, Steam answered with an empty list and no
error, the same as for an owned game without saves. Check the licence first, and never take an empty list as a deletion.
A library that drops the result code makes a refused listing look empty as well.

**A sync without differences does not prove an upload.** A file that is gone from the cloud and unchanged on the device
counts as settled too. Confirm on Steam's remote storage page or on a PC.

**Do not replace Android's "BC" security provider.** Putting a packaged Bouncy Castle in its place broke TLS ("BKS not
found"). Keep Android's provider and take only the missing ciphers and digests from the packaged one.

**The first server Steam names may be a bad one.** Without a region Steam sometimes named servers on another continent
that dropped every connection, and three tries were too few. The launcher tries up to eight, passes over a silent one
after 6 seconds, and keeps the region Steam reports for the next time.

**New file dates can reset ini files.** After the game's files moved to another folder, a UE3 game rebuilt its ini files
once because their dates differed, and a setting the launcher had written there was missing for that session.

## Engine notes (UE3 and similar)

**First start without settings may quit by itself.** With no user settings file, one UE3 game built its ini files from
the defaults, ran a one-time physics step, wrote a flag and exited with code 0 right after creating its window. On PC
the store's launcher writes the file first; the port's Java seeds it (in the game's encoding, UTF-16 there) when the
config folder is empty.

**Command-line switches may be ignored.** One game played its startup movies whatever `-nostartupmovies` said;
skipping works by reporting those files missing (`port_game_hidden_file`). A game that sees an NVIDIA adapter (the
port reports one) may play an extra vendor movie.

**Games may read their language only from their own ini files**, never from Steam's API; write the launcher's
language option there.

**Scaleform menus move their cursor only on mouse motion.** A cursor warp without DirectInput deltas made taps click
the previously hovered item; warps now also report the jump as mouse motion. Button prompts that follow a "last input
came from a gamepad" flag can be kept on the pad's glyphs with a wrap while touch acts as a mouse.

## Measuring

**Thermals decide the numbers.** After hours of testing a device throttled (GPU 587 of 670 MHz, CPU sensors 74 to
85 C) and a scene read 42 to 47 fps against 46 to 51 on a cooler, older build. Check the GPU clock
(`/sys/class/kgsl/kgsl-3d0/devfreq/cur_freq`) and temperatures before a number counts, and compare builds back to back.

**A busy game thread can be waiting for the GPU.** One game thread showed 100% CPU while the GPU sat at 86%, and the
frames alternated between 33 and 50 ms. The CPU profile had a quarter of that thread in the driver's
`vkGetEventStatus` and the polling around it: the engine issued an event query at the start of each frame and spun on
`GetData` until the GPU had finished all earlier work, so CPU and GPU took turns. Windows drivers queue a frame or
more ahead. The 64-bit host now answers an event query done once the event issued before it is done
(`HOST64_EVENT_LAG=0` turns that off), and the scene held 30 fps under vsync with the GPU at 97 to 99%. Cutting
per-call host overhead first changed nothing, because the time was waiting, not work. Before optimising lifted code,
look for a driver wait in the game thread's profile.

**Diagnosis switches must stay cheap when on.** A switch that read the clock on every Direct3D call cost 8% of the
game thread's samples while it was set. Re-read files on a call count, and read environment variables once.

**Use a fixed scene.** Walking around is too noisy to compare builds; a loaded save standing still, a cutscene or the
title screen, with per-thread CPU time from `/proc` over 20 s, gives stable numbers.

**Automated input is unreliable.** Instant `input keyevent` presses get lost in games that sample the pad once a frame
(use held presses: `ext/android-port-build/tools/pad.sh`); injected D-pad presses may not move a menu cursor, menus
remember their last item, so scripted paths only work from a known state, and the analog stick cannot be driven over
adb at all.
