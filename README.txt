Run Clipper for VHOLUME

Cuts a clip of every run you finish out of the OBS recording that is already running. You never stop or
start recording: press record once, play, and each finished run ends up as its own file.

Two parts, one installer
  1. The game part. It only watches the game's own timer and writes a small log of starts, finishes and
     restarts. It never touches your times, the leaderboard or ghosts.
  2. The OBS part. A script that reads that log and cuts the clips with ffmpeg while you record.
  INSTALL.cmd (or the VHOLUME Mod Loader) sets up both.

Install
  1. Close VHOLUME. Close OBS too if it is open (the installer can only add its script while OBS is closed;
     the game part installs either way, and you can just run the installer again later).
  2. Run INSTALL.cmd. It builds the mod with the game's own script compiler, puts the OBS script in
     Documents\VHOLUME-RunClipper, adds it to the OBS scene collection you use, points OBS at Python if it
     has none, and starts the game. It tells you what is still missing:
       - Python for OBS scripts (Python 3.12): the installer shows the winget command and asks Y/N, if you have none
       - ffmpeg: the installer shows the winget command and asks Y/N
         (or later run  winget install Gyan.FFmpeg  yourself, or pick ffmpeg.exe in the script settings)
  RESTORE.cmd takes the game part out again (remove the script in OBS under Tools > Scripts if you want it gone).
  After a game update run UPDATE.cmd.
  If anything goes wrong: Steam > right-click VHOLUME > Properties > Installed Files >
  Verify integrity of game files puts the normal game back.

Using it
  Press Start Recording in OBS and play. When you finish a run, a few seconds later its clip is saved to
  <your recordings folder>\Runs\<map>_<time>.mkv (for example mapname_xx.xxx_#03.mkv) and added to
  Runs\runs.csv. The clip is the whole run plus a few seconds before and after. The recording itself is
  never changed. The folder is the one OBS is recording into; you can pick another in the script settings.

  Settings (in the script): on/off, seconds kept before and after (default 3), frame-exact cuts
  (re-encodes with an NVIDIA encoder; the default is a fast copy that starts at the nearest keyframe),
  also clip restarted attempts longer than N seconds, clips folder, ffmpeg path.

Notes
  Needs OBS recording to a folder with the default file name format.
  Tested on wherelings (long recordings too) and racetrack. Other maps should work the same.
  If anything goes wrong with the game: Steam > right-click VHOLUME > Properties > Installed Files >
  Verify integrity of game files puts the normal game back.

Your data
  The log: %LOCALAPPDATA%\VHOLUME\Saved\SaveGames\RunClipperLog.sav (the last 400 events). RESTORE.cmd
  leaves it alone; delete the file if you want it gone. Clips are only ever in your own folders.
