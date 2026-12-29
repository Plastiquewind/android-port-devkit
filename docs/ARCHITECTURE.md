# Architecture

How a port built on the shared repositories fits together at run time and at build time: the lifted game code, the
game layer, the Win32 / Direct3D 9 host, the native libraries, the launcher and the app. Paths are those of a game
repository made from [android-port-template](https://github.com/Plastiquewind/android-port-template), which holds the
shared repositories under `ext/` as git submodules. `<package>` is the game's Android package, `<library>` the
`library` of its `android/game/build.json`. Everything up to "Saves and userdata" describes 32-bit games; a 64-bit
game uses a separate lifter path and host, described in [64-bit games](#64-bit-games).

## The pieces

```
 APK (<package>)
 ├─ Java ─────────────────────────────────────────────────────────────────────────────────────────────
 │   launcher (:launcher)        ext/android-port-launcher, rewritten into <package>.launcher
 │   Vulkan probe (:probe)       ext/android-port-launcher/native/vulkan_probe.c
 │   crash monitor (optional)    the game's own activity in a separate process
 │   game activity (main proc.)  android/app/.../GameActivity and the game's controls and settings
 │                               + ext/android-port-app (port.app: CrashReport, GameFiles, FpsOverlay, ...)
 │        │ JNI (PORT_JNI)  +  PORT_* environment
 ├─ lib<library>.so ─────────────────────────────────────────────────────────────────────────────────
 │   lifted code    generated/<module>/functions_*.c, generated/dispatch.c      (from x86-recomp-lifter)
 │   game layer     android/game/*.c, port_game.h, pe_tables.inc (and a Steam emulation if the game needs one)
 │   host           ext/android-win32-d3d9-host/host/*.c, runtime/recomp_types.h
 │   MojoShader, dlmalloc (vendored by the host)
 │        │ void_dxvk_* bridge, OpenAL, adrenotools
 ├─ native libraries (ext/android-port-native-libs) ──────────────────────────────────────────────────
 │   libdxvk_d3d9.so + libport_dxvk.a (bridge, linked into lib<library>.so), libport_turnip.so,
 │   libvkd3d_shader.a (linked), libopenal.so (with Oboe)
 └─ system: Vulkan loader or Turnip via adrenotools, EGL/GLES (OpenGL ES renderer), AAudio, bionic
```

## Build time

1. **Analysis** (once per game): pcrecomp (`ext/x86-recomp-lifter/reference/pcrecomp`) finds function starts in the
   game's executable (unpacked first if it is DRM-wrapped) and its DLLs; `augment_catalog.py` and `gap_seeds.py` add
   vtable targets and starts after padding (`ext/x86-recomp-lifter/README.md`).
2. **Catalogs and lift**: the game's own driver around the lifter's `lift_game.py` checks each image against
   `config/modules.json` (name, file, SHA-256, base), rebases DLLs that share a preferred base to private bases, lifts
   every catalogued function to C in `generated/<module>/`, and writes `generated/dispatch.c` (guest address to C
   function) and `generated/modules.inc`. `ext/android-port-build/tools/make_pe_tables.py` then writes
   `android/game/pe_tables.inc`.
3. **Native build**: `ext/android-port-build/tools/build_android.py` (run by `build_apk.py`) reads
   `android/game/build.json`, applies the whole-program passes (masked call protocol, x87 stack in locals; their
   summaries are made on first use under `build/call-protocol-v2/`), compiles generated code, game layer and host for
   ARMv8.2-A with the NDK, and links `build/android/lib<library>.so` with `--wrap` for the game layer's wraps. The
   native libraries are built from pinned sources by the tools of `ext/android-port-native-libs`; only the optional
   PanVK driver is a pinned download (`tools/fetch_panvk.py`).
4. **APK**: `build_apk.py` renders the launcher's Java into the game's package, expands the manifest markers, writes
   `port.json` and `build.json` into the assets, compiles the game's and the shared Java, adds generated resources
   (the game's optional `tools/game_build.py`, e.g. an icon taken from the installed game), strips the library for
   packaging (the unstripped copy stays in `build/android/` for symbols) and signs it. A receipt next to the APK records
   the hashes of the APK and the library.

## Processes

| Process | What runs there |
| --- | --- |
| `:launcher` | The launcher activity, its file browser and its background work service. It never loads the game's native library. |
| `:probe` | A short-lived service that loads the Vulkan driver (system or bundled Turnip) and reports its capabilities, so a driver crash cannot take the launcher down |
| main | `GameActivity` and `lib<library>.so`: the game |
| optional | A crash monitor activity in its own process that starts the game, stays for the session and shows the reason after a crash |
| `:steam` | Only with `app.steam`: a small service bound by the game's process, which notices that the game has ended so that the saves can be sent |

The launcher hands over through small property files under `files/launcher/` and the environment: `Launch.attach()`,
called in the game process before native code starts, sets the `PORT_*` variables
(`ext/android-port-launcher/native/port_env.h`): `PORT_DISTRIBUTION`, `PORT_VERSION_NAME`/`CODE`, `PORT_LANGUAGE`,
`PORT_RENDERER`, `PORT_SKIP_INTRO`, `PORT_PART_<ID>` (a part's folder), `PORT_MOUNT_<ID>` and `PORT_MOUNT_FD_<ID>`
(playing from a stored ZIP), `PORT_OPTION_<KEY>` (each `port.json` option), `PORT_TURNIP_DRIVER`, `PORT_UPDATE_*`,
and with `app.steam` `PORT_STEAM_NAME` and `PORT_STEAM_ID` (empty when signed out).
Native code reads them with `getenv`, so it needs neither JNI calls nor the package name for them. A normal game exit
returns to the launcher and ends the game process, so every start is a fresh process. A game whose settings live in
its own ini files can write the launcher's choices into them from Java before the start.

## JNI

The host's JNI entry points are written with `PORT_JNI(GameActivity, method)` from `android/game/port_game.h`, which
expands to `Java_<package with underscores>_GameActivity_<method>`; the shared host never spells the package. The main
ones (`ext/android-win32-d3d9-host/host/android_main.c`, `input.c`, `touch_pad.c`, `postfx.c`):

| Method | Direction and purpose |
| --- | --- |
| `nativeConfigure` | Before start: frame rate limit, DXVK query-wait and precache-wait policy, benchmark mode |
| `nativeStart` | Userdata folder, renderer, fixed seed, render size, execution mode; starts the game thread |
| `nativeSurface`, `nativePause` | The `Surface` from `SurfaceView` (an `ANativeWindow` for the WSI or EGL), pause and resume |
| `nativeStatus`, `nativeFrameTimes`, `nativeGpuStrings` | Polled by Java: the game's state (`Integer.MAX_VALUE` after the first frame, `MIN_VALUE` while running without one, else its exit code), the FPS overlay, system info |
| `nativeKey`, `nativeButton`, `nativePointer`, `nativeMouseWheel`, `nativeGamepad`, `nativeTouch*`, `nativeTouchPad`, `nativeText*`, `nativeUi*` | Input from Android to the host's DirectInput, XInput and window messages |
| `nativeRumble`, `nativeTouchPadState` | Polled by Java: rumble strength, whether the on-screen pad should show (`port_game_state`) |
| `nativePostfx` | Optional post-processing (FSR 1, AA) |

The host calls into Java only through the game's `PortCrypto` class (Win32 protected data,
`CryptProtectData`/`CryptUnprotectData`, and the adapter identity), with a cached `JavaVM` and class; `JNI_OnLoad`
fails, and the library with it, when that class is missing. Everything else flows from Java to native or is polled.

## Threads

- **Java UI thread**: activity lifecycle, input events, `SurfaceHolder` callbacks; calls the `native*` methods.
- **Game main thread**: `nativeStart` creates a pthread that runs `void_host_main`: it reserves the guest address
  space, maps the lifted images (`pe_images.c` checks each against `pe_tables.inc`), runs DLL entry points and enters
  the executable's entry point as the guest's main thread.
- **Guest threads**: every `CreateThread` of the game is a pthread with `PORT_HOST_STACK_SIZE` (unoptimised giant
  bodies have large frames and recurse, so it may need hundreds of MB). Engine render threads, worker pools, physics,
  audio middleware and movie decoders all run lifted code in parallel (`RECOMP_THREADED`). Guest threads are pinned to
  cores (re-pinned at most once a second).
- **Host threads**: the DirectSound mixer (`dsound.c`), multimedia timers (`system.c`), the OpenGL ES renderer's own
  render thread (`d3d9_thread.c`, GLES only), and the stall watchdog (`threads.c`: the `[gates]` report every 10 s; a
  `[stall]` dump when no guest thread made progress for 5 s).
- **Library threads**: DXVK's submission, presentation and pipeline compiler workers, and OpenAL Soft / Oboe's audio
  threads.

## Guest CPU state and memory

The lifted code is C that manipulates an x86 machine model (`ext/android-win32-d3d9-host/runtime/recomp_types.h`):

- **Registers per thread**: each thread's guest CPU block (`recomp_cpu_t`: eax..ebp, lazy flags, x87 window, MMX/SSE,
  segment bases, `cur_func`) is reached through the thread-pointer register: `tpidr_el0` slot -2
  (`TLS_SLOT_NATIVE_BRIDGE_GUEST_STATE`, unused by apps). Bionic uses slot -1 for its own TLS block, so -1 must never
  be used. The slot is read by an asm statement that names no memory, so clang loads it once per function and keeps
  guest registers in host registers across guest memory accesses. Lifted code assumes the block exists; the host
  creates it before any lifted code runs on a thread (`recomp_cpu_create`).
- **Guest memory** is a reserved 4 GB region (`void_guest_reserve`; a large-address-aware executable gets the full
  4 GB, as on 64-bit Windows). Guest addresses are 32-bit offsets into it (`MEM32`, `GPTR`); the guest heap
  (`void_galloc`, dlmalloc) lives inside it. Host pointers never reach the guest.
- **Calls**: direct calls are C calls. Indirect calls look the target up in the dispatch table (published as one block
  with release/acquire, so threads can read while the host adds entries). Imports are thunks at
  `GUEST_THUNK_BASE + 16 * i`, each mapped to a host shim. An address outside every lifted image and thunk traps with
  `void_lift_trap` (logged as `guest trap at ...`).
- **Atomics**: `lock cmpxchg`, `xadd`, `xchg` and `cmpxchg8b` become real atomics. Plain loads and stores stay plain:
  x86's total store order is *not* reproduced, which matters for lock-free game code ([PITFALLS.md](PITFALLS.md)).
- **x87**: a sliding-window x87 stack in the CPU block (`RECOMP_X87_WINDOW`), or C locals where the x87 plan proved the
  stack depth static (`x87_locals.py`). Stack-relative accesses (`esp`-based) are plain memory (`RECOMP_PLAIN_STACK`).

## The host lock

The host's own state (handle tables, the window system, COM wrappers, the guest heap, file tables) is guarded by one
**machine lock** (`threads.c`: spin briefly, then sleep on a futex). Lifted code never holds it:

- Each import thunk enters through a **thunk gate** (`core.c`, `thunk_gates.inc` generated by the host's
  `tools/make_thunk_gates.py`) that takes the lock around the shim, unless the thread already holds it (a shim calling
  a shim, or the host calling guest code back).
- Calls from host code into guest code (`void_call_guest`, window procedures, thread entries, exception handlers) drop
  the lock for the call.
- Hot shims that touch only thread-safe state skip the gate: Sleep, critical sections (futex-based), Interlocked*,
  TLS, timers, GetLastError/SetLastError, string conversions, SetEvent/ResetEvent/ReleaseMutex/ReleaseSemaphore and
  single-object waits (kernel objects have their own locks and per-object wait buckets), and `D3DXMatrixInverse`.
- **Direct3D** (`DXVK::` COM methods) skips the gate and is serialised by its own recursive Direct3D lock in
  `d3d9_dxvk.c`; it takes the host lock only for host state: device creation, `Present`, `Reset`, the device's
  `Release`, and the last `Release` of other objects.
- **Lock order: Direct3D, then host.** Code holding the host lock must not wait for the Direct3D lock; the bridge logs
  `[dxvk] Direct3D call ... waited with the host lock held` once if it happens.
- Other locks are leaves: the log lock, the kernel-object wait lock, the dispatch table's writers.

The `[gates]` lines every 10 s report the busiest gated shims and, per shim, how long the lock was held and waited for.

## The host and the game layer

The host (`ext/android-win32-d3d9-host/host`) implements Windows: kernel32, user32/gdi32 (windows, messages, the
cursor), advapi32 (a read-only registry from the game layer's table), ole32/COM, Winsock, DirectInput 8, XInput,
DirectSound (on OpenAL Soft), Direct3D 9 and D3DX (on Vulkan through DXVK, or on OpenGL ES through MojoShader in
`d3d9_gl.c`), crypt32, setupapi, imm32, the PE loader, SEH (`eh.c`) and files (`files.c`: `PORT_GAME_ROOT` maps to the
game folder from `PORT_PART_GAME` or a mounted ZIP, with an overlay in userdata for replaced files).

It asks the game layer (`android/game`) for everything about the game, through `port_game.h`:

| Game layer piece | Used by the host for |
| --- | --- |
| `port_game.h` macros | Guest paths and executable, command line, storage, log tag and files, Java package and `PORT_JNI`, Steam app id, guest stack size, Turnip sysmem default |
| `game.c` tables | Pseudo DLLs the host answers itself, DLL aliases (e.g. an older CRT answered by a lifted newer one), registry values and keys, text lines to replace in the game's text files |
| Hooks | `port_game_frame` (once a frame on the game thread), `port_game_state` (gameplay, menu, paused, movie bits; drives the touch pad), `port_game_hidden_file` (files reported missing, e.g. unskippable startup movies) |
| Steam emulation | When the game imports the Steam API: generated from the interface versions of its own `steam_api.dll`; saves through the host's `steam_storage.c`; the player's name and SteamID from `PORT_STEAM_NAME` and `PORT_STEAM_ID`, or made-up ones |
| Engine readers | Optional: reading the engine's object system at run time for the game state |
| Wraps (`build.json`) | Link-time wraps of lifted functions: fences around a lock-free command ring, input flags, frame boundaries |

The host's `tools/check_host_generic.py` fails if host code names the game:
`python ext/android-win32-d3d9-host/tools/check_host_generic.py --dir ext/android-port-native-libs/dxvk --word <game word> ...`.

## Rendering

The renderer is chosen in the launcher (`PORT_RENDERER`):

- **DXVK on Turnip** (the tuned path): `d3d9_dxvk.c` wraps DXVK's native D3D9 objects as guest COM objects;
  `ext/android-port-native-libs/dxvk/bridge.cpp` translates guest calls (x86 argument layout) to DXVK. DXVK uses an
  Android WSI on the `ANativeWindow`. Turnip (`libport_turnip.so`, Mesa) is loaded through libadrenotools instead of
  the system driver; `TU_DEBUG=sysmem` is set when `PORT_TURNIP_SYSMEM` is 1.
- **DXVK on the system Vulkan driver**.
- **DXVK on PanVK** (`dxvk-panvk`, optional, an experiment for Arm Mali GPUs): the same DXVK and bridge on Mesa's PanVK
  driver, loaded through libadrenotools like Turnip. The host sets `VOID_DXVK_PANVK=1`; the bridge then opens
  `libport_panvk.so`, or the player's own driver (`PORT_TURNIP_DRIVER`), and accepts only PanVK on an Arm GPU. A port
  opts in with a mode of the kind `panvk` in `port.json`; the launcher lists it on Mali GPUs only and never chooses it by
  itself. What DXVK does differently there (render passes, copies and clears, DXT textures stored as ETC2, memory) is
  behind the switches of `dxvk/panvk_tuning.h`, all off on every other driver.
- **OpenGL ES** (`d3d9_gl.c`, MojoShader for shader translation): a fallback.

Shaders compiled at run time by the game (`D3DXCompileShader`) go through vkd3d-shader. The bridge lists 16:9 modes up
to the display, so the game's own resolution setting applies.

## Audio

DirectSound buffers are mixed by the host onto OpenAL Soft (built with EAX), which outputs through Oboe/AAudio.
Middleware that talks DirectSound (or OpenAL) works through it unchanged.

The 64-bit host (`host64_audio.c`) instead offers the Windows audio endpoint API (WASAPI: `IMMDeviceEnumerator` from
`CoCreateInstance`, `IAudioClient`, `IAudioRenderClient`, `IAudioClock`) and winmm's `waveOut`, both over AAudio.
The game's audio middleware is lifted like any other module and mixes in lifted code; the host only converts its
frames to float stereo and hands them to an AAudio callback, which signals the client's event after each burst. A
video library's `waveOut` headers play through the same device. When the middleware DLL is not lifted, the host's
silent FMOD stand-in (`host64_fmod.c`) answers instead.

## Saves and userdata

`Android/data/<package>/files/userdata` holds the game's documents folder (configuration), its saves (for Steam
games through the emulated Steam Remote Storage, as files), the host log (`PORT_LOG_FILE`), the crash journal
(`PORT_CRASH_FILE`), the text overlay, and diagnosis files (`verbose`, `env.txt`, `dxvk.conf`, `turnip-flags.txt`,
`turnip-driver.txt`). It survives `adb install -r` and is deleted by an uninstall.

### Steam in the launcher

With `app.steam` in `port.json` the launcher syncs the saves with the player's Steam Cloud and can download the game with
the player's licence; without the key the APK holds none of this code. The host does not take part: it sees only the
folder `userdata/SteamCloud`, one flat file per Remote Storage file, the same bytes as in a PC's
`Steam/userdata/<account>/<app id>/remote`.

- **Code.** `android/steam` in `ext/android-port-launcher`, on the JavaSteam library. `android-port-build` fetches the
  pinned jars (`tools/java_libraries.py`), shrinks them with R8 and adds them as further dex files.
- **Sign-in.** By QR code or by password, which is not kept. The login name and token are in `files/launcher/steam.properties`, encrypted with a key
  of the Android Keystore; the public name and SteamID beside them are what the game is told.
- **Saves.** Newer ones are fetched at Play (at most 10 seconds) and the game's are sent after it: when the game's
  process ends, its binding to `:steam` ends, and a job sends the files once there is a network. Nothing is sent while
  the game runs. What was last synced is in `files/launcher/steam-sync.properties`; changes on both sides are a question
  to the player. Replaced files are kept in `SteamCloud.backup` and `SteamCloud.conflicts` beside the folder.
- **Download.** The launcher asks Steam for the manifest and the depot key, fetches the parts over HTTPS into
  `<folder>.download`, checks each against Steam's checksum, and renames the folder when all are there.

The keys are in the launcher's `docs/INTEGRATION.md`; the `steam-integration` skill brings it to a port.

## 64-bit games

A game whose executable is PE32+ (x86-64) goes through a separate lifter path and a separate host. A build uses one
host or the other, never both. The launcher, the app, the DXVK and Turnip libraries, the APK tool and the device loop
are shared.

**Lift.** pcrecomp's `generate64.py` and `lift64_cpu.py` (under `ext/x86-recomp-lifter/reference/pcrecomp/tools/lift`)
turn each image into C over the machine model in `runtime/recomp64_cpu/cpu64.h`: a `CPU` struct with the general
registers, flags, the x87 stack and `XMM xmm[17]`. `generate64.py` does not look for functions itself. A PE32+ image
carries `.pdata`, but that table splits functions into chunks and leaves out leaves that use no stack, so
`ext/x86-recomp-lifter/tools/catalog64.py` builds the list from `.pdata`, exports, relocated code pointers,
direct call targets and rip-relative addresses. The game's own driver (in its `tools/`) does the following for each image:
- It rebases the image to a private base with `pe_rebase.py`, which handles PE32+ too. 64-bit DLLs usually share one
  preferred base.
- It catalogues the image and runs `generate64.py <image> <catalog> generated/<module> --hle-base <range>`, giving each
  image its own range of import sentinels.
- It records in `config/modules.json` the original's SHA-256, size and CRC-32, its path below the game folder and
  the rebased copy's hash.
- It writes `generated/modules64.inc`, one `MODULE64(id, "File.dll", base, hle_base, imports, exe)` line per module
  and one `MODULE64_FILE(id, "bin\\File.dll", size, crc32)` line with where the loader finds the original and what
  it must be.

**Host.** `ext/android-win32-d3d9-host/host/host64_*.c` (header `host64.h`) is compiled as one translation unit
around `host64_android.c`:
- **Memory and calls.** Guest memory is a reserved window, and guest pointers are real 64-bit addresses inside it. A
  `call` to a fixed address that is a catalogued entry is a direct C call of that body (`generate64.py` rewrites the
  lift's `dispatch(c, 0x...)`; `--dispatch-calls` keeps the dispatcher for comparison). Indirect calls and imports go
  through `dispatch()`, whose per-thread cache remembers what each address is. `ret` returns from the C function.
- **Atomics.** `lock xadd` and `lock cmpxchg` are single atomics; every other LOCK-prefixed read-modify-write on memory
  (`inc`, `dec`, `add`, `or`, `and`, `bts`, ...) is a compare-and-swap loop, and `xchg` with memory is an atomic
  exchange (`cpu64.h`, `atomic_*`). As in the 32-bit lift, x86's store order is not reproduced for plain stores.
- **Imports.** An import slot holds a sentinel from the module's range. Calling a sentinel runs the host's shim, which
  sets `rax`/`xmm0` and returns.
- **What the shims cover.** kernel32, user32, the CRT, files, heap and virtual memory, threads and TLS, COM, audio
  (WASAPI and waveOut over AAudio, or a silent FMOD stand-in), Steam stubs, and a game's own Bink DLL, which is lifted like any other module.
- **Direct3D 9.** It goes to DXVK through `ext/android-port-native-libs/dxvk/bridge64.cpp`. Guest and DXVK share the
  calling convention, so one generic thunk per slot forwards each call. The slot table is `guest_slots64.inc`,
  generated by `generate_dxvk_bridge.py`.
- **D3DX effects** (`ID3DXEffect`: parameters, techniques, passes, the state manager) are emulated in `host64_fx.c`,
  with `D3DXPreprocessShader`, `D3DXCompileShader` and `ID3DXConstantTable` over vkd3d-shader.
- **Threads** (`host64_sched.c`). Every guest thread is a host thread, and all of them run lifted code in parallel.
  Host state (the heap, handles, kernel objects, windows, COM wrappers, Direct3D) is guarded by one recursive **host
  lock** (a futex word that spins briefly): `dispatch()` takes it around every shim, and `void_call_guest64` drops it
  for the guest call, so lifted code never runs holding it. A cross-module call to another lifted module's export
  takes no lock. Large `ReadFile` reads run without it. A blocking shim drops it while it sleeps; waits name what they
  wait on (`void_sched64_wait_keys`), so a release nobody waits for wakes nobody.

`host64_boot.c` reads each image listed in `modules64.inc` from the player's installation (`MODULE64_FILE`), checks
its size and CRC-32, moves it to its private base in memory (`void_pe64_rebase`, the same bytes `pe_rebase.py` writes),
maps it, binds its imports, runs DLL entry points and enters the executable. `host64_files.c` plays the game from a
stored ZIP like `files.c` (`PORT_MOUNT_GAME`, `zipmount.c`): stored files are read in place, the folder holds the
unpacked and written ones, and a file only the archive has is copied into the folder before it is written. The JNI contract is a subset of the 32-bit one: `nativeConfigure`, `nativeStart`,
`nativeSurface`, `nativePause`, `nativeStatus`, `nativeFrameTimes`, `nativeKey`, `nativeGamepad`, `nativeGpuStrings`,
`nativeHold`, `nativeFpsLimit`.

**Build.** Build the native libraries first, as `build_android64.py`'s docstring lists. Then:

```powershell
python ext/android-port-build/tools/build_android64.py [--opt N] [--opt-module ID=N ...]
python ext/android-port-build/tools/build_apk.py --host64
```

- `build_android64.py` compiles every lifted file and the host on its own (objects are cached by their inputs) at
  `-O2` by default, which builds little slower than `-O1`; `--opt 1` builds quicker while a game is brought up.
- `--opt-module` sets one module's level by its `MODULE64` id.
- `build_apk.py --host64` packages the library with the DXVK bridge, libc++ and, when built, Turnip. It packages no
  audio library yet.

**Files on the device.** The game, its executable and DLLs included, is under `PORT_PART_GAME` (default
`PORT_GAME_STORAGE "/game"`) or in the stored ZIP the launcher mounts. For development, `PORT_PART_IMAGES` may name a
folder of images already rebased, the driver's copies in `game_pc/`, which the loader then reads instead. Userdata is as for 32-bit games. The host reads `userdata/env.txt` at start, one `KEY=VALUE` per line, and that is
where its diagnosis switches go:
- `HOST64_TRACE`, `HOST64_TRACE_D3D` and `HOST64_TRACE_FILES` turn on traces.
- `HOST64_HIST` reports the newest guest call targets.
- `HOST64_GATES` adds `[gates]` lines to the 10 s heartbeat: the shims called most, and those that held and waited
  for the host lock longest.
- `HOST64_D3D_KNOBS=<file>` names a file of words the host re-reads every second while the game runs. Each word
  writes `[d3d9]` lines to the log or changes the drawing:
  - `stats`: one line a second of draw and query counts.
  - `queries-visible`: every occlusion query reports visible.
  - `decls`: draws a second for each vertex format.
  - `skip N...` or `only N...`: drop the draws of the formats `decls` numbered, or every other format.
  - `force N...` with `noz`, `nocull`, `noblend`, `noalphatest`, `nostencil`, `noscissor` or `colorwrite`: switch
    those render states before each draw of the listed formats. With `magenta` the draws use an opaque magenta pixel
    shader. With `vbdump` the first draws print their arguments, indices, vertex positions with their clip
    coordinates, and what the game wrote into each buffer at Unlock.
  - `frame`: one whole frame of calls, with render target sizes and the vertex format of each draw.
- `HOST64_DUMP_FX=<folder>` keeps each effect pass's HLSL and each `D3DXCompileShader` source and bytecode.
- `HOST64_EVENT_LAG=0` turns off the frame of lag event queries get. By default an event query that is still pending
  answers done once the event issued before it is done, so the game thread can prepare a frame while the GPU draws the
  previous one.
- `HOST64_PRESENT_UNLOCKED=1` or `0` decides for any driver whether `Present` runs without the host lock. By default it
  does so on PanVK only.

**Checking the lift.** `difftest64.py <image> <catalog>` assembles each distinct encoding of the image's
instructions, runs it on the real x86-64 CPU and through the lifted C, and compares registers and flags.
- It needs Visual Studio; `vswhere` finds it.
- `cpu64.h` has two bodies for its packed SSE operations: vector extensions for GCC and Clang, which the ARM64 build
  uses, and lane loops for other compilers. MSVC only ever sees the second, so `--clang <clang.exe>` (an NDK's clang
  works) is what tests the first.
- `tests/host64_runner.c` in the host runs the lifted game on the desktop over a null Direct3D device. It takes the
  install from `HOST64_GAME`.
