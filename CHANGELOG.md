# Changelog

Numbers like #2 are [issues](https://github.com/juiceybgg/RunClipper/issues). Every version is tagged (`v0.2.0`, ...); older downloads are on the releases page.

## 0.4.2 (2026-12-21)

- Notes the map name in a small save slot (RunClipperMap) as soon as a level has loaded, so helper programs can tell which map is open before the clock starts.
- A clip is only marked _PB when the run beats your best time in the game itself. Before, it was compared with earlier clips, so a slower run could get _PB when your real best was never clipped (#1). The same goes for "Only save clips that are a PB". The game's save is only read.
- Installer: if the record of what is installed goes missing, the installer now recognises every one of my mods in the game file, so it can no longer save an already modded file as the original. It also knows the original file of the current VHOLUME version (Steam build 27527208).

## 0.4.1 (2026-12-17)

- Works with the new Mods button on the main menu. Run Clipper registers with it and can be switched off there. It has no menu page of its own, so it adds no button by itself.

## 0.4.0 (2026-12-17)

- Two new options in the OBS script. "Only save clips that are a PB" (off by default) skips a clip when the run was not your best time on that map. "Add _PB to the clip name" (on by default) marks a personal best with _PB before the run number.
- Your best time for each map is rebuilt when a recording starts, from the clips already cut and the recent game log, so it survives restarting OBS. A tie is not a PB, and a run you restarted never gets _PB.

## 0.3.2 (2026-12-10)

- Each missing piece (OBS open, Python 3.12, ffmpeg) is now explained in the installer window with the exact command it would run, and asked as Y/N. Nothing is installed without a Y.

## 0.3.1 (2026-12-10)

- If ffmpeg is missing, the installer now asks (a small Yes/No window) and installs it with winget if you agree.

## 0.3.0 (2026-12-10)

- One installer does it all: `INSTALL.cmd` (and the Mod Loader) also puts the OBS script in place, adds it to the OBS scene collection you use and points OBS at Python if it has none. No separate step in OBS.
- It tells you what is still missing (OBS open, Python, ffmpeg) instead of failing.
- Clips go to a `Runs` folder inside the folder OBS is recording to.

Known issues: none yet. Tested on wherelings (long recordings too) and racetrack.

## 0.2.0 (2026-12-10)

First public version.

- Cuts every finished run out of the running OBS recording into its own clip, named after the map and your time.
- Installs and removes on its own, next to other mods (also through the VHOLUME Mod Loader).
- The OBS script finds your recordings folder by itself, and `ADD-TO-OBS.cmd` puts it somewhere that stays put.

Known issues: none yet. Tested on wherelings (long recordings too) and racetrack.
