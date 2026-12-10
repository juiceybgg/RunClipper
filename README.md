# Run Clipper

A VHOLUME mod that cuts a clip of every run you finish out of the OBS recording that is already running.

[Download 0.3.2](https://github.com/juiceybgg/RunClipper/releases/download/v0.3.2/RunClipper-0.3.2.zip)

For VHOLUME Steam build <!-- build -->27187938<!-- /build -->, Windows. [Older versions](https://github.com/juiceybgg/RunClipper/releases)

This is a beta. It works for me, but there may still be issues. If something breaks, open an issue and say what you did. What changed in each version: [CHANGELOG](CHANGELOG.md). Known issues: [issues](https://github.com/juiceybgg/RunClipper/issues).

## What it does

You press record in OBS once and play. Every time you finish a run, a few seconds later that run is saved as its own clip, named after the map and your time, for example `mapname_xx.xxx_#03.mkv`. No stopping and starting the recording, no trimming afterwards. The recording itself is never changed.

The clip is the whole run plus a few seconds either side (3 by default). Clips go into a `Runs` folder inside the folder OBS records to, and every clip is also listed in `Runs\runs.csv`.

Settings in OBS (Tools > Scripts): on/off, seconds kept before and after, frame-exact cuts, also clipping restarted attempts over a length you pick, the clips folder and where ffmpeg is. The default cut is a fast copy that starts at the nearest keyframe before the run, so a clip can begin a moment early. Frame-exact cuts re-encode with an NVIDIA encoder.

## Install

Want this together with my other mods? Use the [VHOLUME Mod Loader](https://github.com/juiceybgg/VHOLUME-Mod-Loader): it installs, updates and removes them for you, and sets up the OBS side too.

1. Unzip it somewhere like your Desktop (not the game folder).
2. Close VHOLUME. Close OBS too if it is open: the installer adds the OBS script to OBS's settings, which only works while OBS is closed.
3. Run `INSTALL.cmd`. The game starts when it's done.

That is all. The installer builds the game part, puts the OBS script in `Documents\VHOLUME-RunClipper`, adds it to the OBS scene collection you are using, and points OBS at Python if it has none set. It tells you if something is still missing:

- Python for OBS scripts. If you have none, the installer says so, shows the command it would run (`winget install --id Python.Python.3.12 -e`) and asks Y/N.
- ffmpeg, which cuts the clips. If it is missing, the installer says so, shows the command (`winget install --id Gyan.FFmpeg -e`) and asks Y/N. If you say no, run it in a terminal later (or pick `ffmpeg.exe` in the script settings in OBS).

If OBS is open, the installer asks you to close it and press Enter. If you skip, the game part still installs; run the installer again later to add the script.

Then press Start Recording in OBS and play. Clips go into a `Runs` folder inside the folder OBS is recording to.

The game installer uses Python for one step. If your PC does not have it, the installer asks before downloading a portable copy.

To uninstall the game part, run `RESTORE.cmd` (or use the Mod Loader). To remove the OBS script, remove it in OBS under Tools > Scripts and delete the `VHOLUME-RunClipper` folder in Documents. Your clips are not touched.

Updating from an older version: run `INSTALL.cmd` from the new download; the OBS script is refreshed by the installer.

If anything goes wrong, you can always get the normal game back with Steam: right-click VHOLUME > Properties > Installed Files > Verify integrity of game files.

## How it works

The game part is internal: it runs inside the game as a script, the same way the game's own features do. It only watches the game's own run timer and writes a short log of starts, finishes and restarts (the last 400 events) to a save file. There's no injector, DLL or program running next to the game.

The OBS script reads that log while you record. When a finish shows up it works out where in the recording that moment is, waits a few seconds for the margin after the finish, and then runs ffmpeg to cut the clip out. The log only gets read, and the recording is only read, never written.

VHOLUME is built with a scripting language it compiles itself. The installer puts the mod's script files in the game's `Script` folder, lets the game compile them once, adds the result to the game's compiled script file, then removes its files again. A copy of the original file is kept so `RESTORE.cmd` can put it back exactly. The installer only touches its own files: if another mod has files there, it leaves them alone, and if something else has changed the game's script file, it stops without changing anything.

## Game updated?

Run `UPDATE.cmd`. If that doesn't fix it, check [releases](https://github.com/juiceybgg/RunClipper/releases) for a new version.

<details>
<summary>No new version yet? Go back to the matching game version</summary>

1. Press Win+R, enter `steam://open/console`.
2. Run the command for your Run Clipper version from the table and wait for *Depot download complete*. The download lands in `steamapps\content\app_4131730\depot_4131731` inside your Steam folder.
3. Copy the downloaded files over your VHOLUME folder, then run `INSTALL.cmd`.

Steam can update the game again later. Verify integrity of game files gets you back to the latest version.

<!-- versions -->
| Run Clipper | VHOLUME Steam build | Game updated | Steam console command for that game version |
|---|---|---|---|
| [0.3.2](https://github.com/juiceybgg/RunClipper/releases/tag/v0.3.2) | 27187938 | 2026-12-07 | `download_depot 4131730 4131731 2985679059996029881` |
| [0.3.1](https://github.com/juiceybgg/RunClipper/releases/tag/v0.3.1) | 27187938 | 2026-12-07 | `download_depot 4131730 4131731 2985679059996029881` |
| [0.3.0](https://github.com/juiceybgg/RunClipper/releases/tag/v0.3.0) | 27187938 | 2026-12-07 | `download_depot 4131730 4131731 2985679059996029881` |
| [0.2.0](https://github.com/juiceybgg/RunClipper/releases/tag/v0.2.0) | 27187938 | 2026-12-07 | `download_depot 4131730 4131731 2985679059996029881` |

<!-- /versions -->

</details>

## Notes

Run Clipper only reads. It never changes your times, the leaderboard or the game's own files other than adding itself to the compiled script file.

Tested on wherelings and other normal maps. Lap maps and very long sessions are not tested yet.

Unofficial, not affiliated with the VHOLUME devs.
