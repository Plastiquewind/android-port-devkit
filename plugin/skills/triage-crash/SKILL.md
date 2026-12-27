---
name: triage-crash
description: "Turn a crash of an Android port of a recompiled Windows game into a cause: read the crash journal and host log, map the guest function address to its lifted sub_XXXXXXXX body and module, symbolize the host PC against the unstripped native library, and decide whether the lift, the host, a missing function start, memory ordering or the driver is at fault. Use whenever the game crashes, quits to the launcher, shows the crash monitor, hits a 'guest trap', SIGSEGV, SIGBUS, a lift trap, an unresolved control-flow target, or the user pastes a tombstone or crash report."
---

# Triage a crash

Collect first, theorise second. Every step below reads; none changes the device. Names (package, log and crash file
names, library) come from the game repository as listed in the `device-loop` skill.

Collecting fits the `device-runner` subagent and address lookups fit `port-scout`. When none of the usual causes in
section 4 fits, give the saved evidence to the `crash-analyst` subagent (Opus) or switch the main session to Opus
(the `orchestrate` skill).

## 1. Collect

```powershell
adb shell cat /sdcard/Android/data/<package>/files/userdata/<PORT_CRASH_FILE>
adb shell cat /sdcard/Android/data/<package>/files/userdata/<PORT_LOG_FILE>   # the tail matters most
adb logcat -d -b crash
adb logcat -d -s <PORT_LOG_TAG> DEBUG libc
```

Save copies under `build/crash/<date>/` (gitignored) so later builds do not overwrite the evidence.

The crash journal holds one of:

| Text | Meaning |
| --- | --- |
| `Native crash: SIGSEGV` with `Signal code`, `Fault address`, `Host PC`, `Host LR`, `Guest function`, `Guest stack` | A signal in native code (lifted, host or a library) |
| `Java crash on <thread>:` and a stack | An exception in the game's Java |
| `Game exited with code N` | The guest called ExitProcess / the host gave up; the log says why (`guest trap ...` lines are fatal host errors) |
| `Clean exit` | Not a crash |

The crash monitor (launcher option) shows the same text and `ApplicationExitInfo` after the fact.

A hang is not a crash, but the log usually explains it: when no guest thread has made progress for 5 s, the host
writes a `[stall]` block listing each guest thread, the call it is blocked in (with its argument, the guest return
address and function) and, for critical sections, the owning thread. A render thread stuck inside DXVK with no
`[stall]` progress points at the driver (section 4, item 5).

## 2. Guest side: which lifted function

`Guest function` (and `caller` in a `guest trap at XXXXXXXX ...: <reason> (caller YYYYYYYY)` line) is the guest
virtual address recorded on entry of the last lifted function this thread entered. In a normal build a caller does
not restore it when a callee returns, so it names the most recently *entered* function, which is often, but not
always, the one that faulted. Builds made with `build_android.py --diagnostics` restore it on return and record call
rings.

Map the address to its body:

1. Find the module whose range holds it: `config/modules.json` gives each module's `base`; the image size is in the
   module's PE header (`generated/input/<file>`).
2. The body is `sub_%08X` of the address (eight upper-case hex digits), in `generated/<module>/functions_*.c`.
   `generated/` is not tracked, so search it with `rg` or `Select-String`, not `git grep`:

   ```powershell
   rg -n "void sub_00ABC123\(void\) \{" generated
   ```

3. Read the lifted C next to the original instructions (`ext/x86-recomp-lifter/reference/pcrecomp/tools/disasm/disasm32.py`
   on `generated/input/<file>`, or a disassembler of the user's choice) to see what the faulting access was meant to do. `Guest stack` is `esp`; the
   host log's `[void] stack`, `[void] last entries` and `[void] last icalls (from->to)` lines, written on fatal host
   errors, give the path that led there.

Special cases from the trap text:

- `unresolved guest control-flow target (not lifted)`: a function start the analysis missed. Add a seed and lift the
  module again (`analyze-and-lift`, section 7; `relift-function` for one body).
- `null or low guest control-flow target`, `return-address marker used as a call target`: a bad pointer upstream;
  look at the caller and the last icalls.
- `control-flow target outside every lifted image and thunk`: an image that is not lifted (a DLL missing from
  `config/modules.json`) or a corrupted pointer.

## 3. Host side: symbolize the native PC

The APK carries a stripped library; `build/android/lib<library>.so` is the unstripped copy of the same build. First
make sure it is the installed build: `build/apk/<apk>.json` (the receipt) records `library_sha256`; compare it with
the file's SHA-256 (`Get-FileHash`). A rebuild since the install makes symbols lie.

The library's load base comes from the tombstone (`adb logcat -b crash` backtrace lines give `pc <offset>  .../lib<library>.so`
directly) or, while the game runs, from `adb shell run-as <package> cat /proc/<pid>/maps`. Offset = Host PC - base.

```powershell
$NDK = "$env:ANDROID_SDK_ROOT/ndk/27.2.12479018"
& "$NDK/toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-symbolizer.exe" --obj=build/android/lib<library>.so 0x<offset> 0x<lr offset>
```

A symbol `sub_XXXXXXXX` means the fault is in lifted code (go back to step 2 with that address); a host function
(`kernel32.c`, `d3d9_*.c`, `threads.c` ...) points at a shim; `libdxvk_d3d9.so`, `libport_turnip.so` or
`libvulkan_*.so` frames mean the renderer or driver (symbolize those with the unstripped copies under
`ext/android-port-native-libs/build/`).

## 4. Usual causes, in the order to suspect them

1. **A host shim answering differently from Windows**: wrong return value, last-error, struct layout or a missing
   export. Compare with the Win32 documentation and, where the answer matters, write an oracle
   (`implement-win32-api`).
2. **x86 store ordering**: lifted code on several threads. x86 is TSO; ARM is not. Lock-free game code that publishes
   an object with plain stores (command rings, job queues, double-buffered state) can be read half-written on ARM. The
   signature: a crash in a worker or render thread reading a just-published object (null+small offset), appearing
   when a lock that used to serialise the threads goes away. The fix is a wrap of the publishing and consuming
   functions in the game layer with release/acquire fences (`build.json` `wraps`), not a global change.
3. **A missed function start or a mis-decoded jump table**: traps above, or a jump into the middle of a body.
4. **A lift bug** in one instruction form: reproduce with the lifter's tests if possible and fix it in
   `ext/x86-recomp-lifter` (shared), with a test, never by editing `generated/` by hand.
5. **Driver or renderer**: a hang or crash inside DXVK or Turnip. Try the other renderer from the launcher, and for
   Turnip `turnip-flags.txt` (`sysmem`, `gmem`, `flushall`) to bisect. A render thread waiting forever in DXVK for a
   submission is the known failure of Turnip's GMEM path on some drivers.
   On a Mali GPU with PanVK, compare with OpenGL ES, then turn single switches off (`perf-profile`, section 6). Frames in
   `libport_panvk.so` cannot be symbolized: it is a finished download. Things that are black, missing or wrong only for
   the moment they first appear may come from quickly linked pipelines: try `dxvk.enableGraphicsPipelineLibrary = False` in
   `userdata/dxvk.conf`. The player may use a driver of their own; the log names it.
6. **Memory pressure**: SIGKILL without a journal entry, `lowmemorykiller` in logcat.

## 5. Report

State the evidence (journal lines, symbolized frames, the lifted function and its source file), the suspected cause
with its confidence, and the next experiment. Keep a short entry in the repository's private notes if it has them.
