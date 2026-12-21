"""Run Clipper as an OBS script (Tools > Scripts > +).

Enabled + you press Start Recording  ->  it watches the Run Clipper log the game writes (the RunClipper game mod) and, for every
run you finish, cuts  [finish - run time - margin, finish + margin]  out of the recording that is running into
<recordings>\\Runs\\<map>_<time>.mkv. Stop Recording ends it (a run finished just before stopping is cut right away).
The recording itself is never touched. All the cutting logic lives in ..\\tools\\runclipper.py (this file only wires it to OBS).
"""
import os, sys, threading, time
import obspython as obs

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'tools'))
import runclipper as rc

S = {'enabled': True, 'margin': 3.0, 'reencode': False, 'resets': 0.0, 'out': '', 'sav': rc.SAV, 'ffmpeg': '',
     'pb_only': False, 'pb_title': True}
st = {'recording': False, 'start': None, 'path': None, 'seen': None, 'mtime': 0.0, 'pending': [], 'busy': 0, 'cuts': 0,
      'last': 'waiting for a recording', 'best': {}, 'game': {}, 'game_mtime': 0.0}
SETTLE = 10.0                # seconds the game's save must be unchanged before it is read again (a finish must be judged first)


def say(msg):
    obs.script_log(obs.LOG_INFO, 'RunClipper: ' + str(msg))


def script_description():
    return ('<b>Run Clipper</b><br>Enabled: when you Start Recording, every finished VHOLUME run is cut out of the recording '
            '(run time + margin each side) into the Runs folder, named map_time. Needs the RunClipper game mod and ffmpeg.')


def script_defaults(settings):
    obs.obs_data_set_default_bool(settings, 'enabled', True)
    obs.obs_data_set_default_double(settings, 'margin', 3.0)
    obs.obs_data_set_default_bool(settings, 'reencode', False)
    obs.obs_data_set_default_double(settings, 'resets', 0.0)
    obs.obs_data_set_default_string(settings, 'out', '')
    obs.obs_data_set_default_string(settings, 'ffmpeg', '')
    obs.obs_data_set_default_bool(settings, 'pb_only', False)
    obs.obs_data_set_default_bool(settings, 'pb_title', True)


def script_properties():
    p = obs.obs_properties_create()
    obs.obs_properties_add_bool(p, 'enabled', 'Enabled (clip runs while recording)')
    obs.obs_properties_add_float(p, 'margin', 'Seconds kept before the start and after the finish', 0, 60, 0.5)
    obs.obs_properties_add_bool(p, 'reencode', 'Frame-exact cuts (re-encode with NVENC; default is a fast copy)')
    obs.obs_properties_add_float(p, 'resets', 'Also clip dropped attempts longer than N seconds (0 = off)', 0, 3600, 1)
    obs.obs_properties_add_path(p, 'out', 'Clips folder (empty = <recordings>\\Runs)', obs.OBS_PATH_DIRECTORY, '', None)
    obs.obs_properties_add_path(p, 'ffmpeg', 'ffmpeg.exe (empty = find it)', obs.OBS_PATH_FILE, 'ffmpeg (ffmpeg.exe)', None)
    obs.obs_properties_add_bool(p, 'pb_only', 'Only save clips that are a PB')
    obs.obs_properties_add_bool(p, 'pb_title', 'Add _PB to the clip name')
    obs.obs_properties_add_text(p, 'status', 'Status: ' + st['last'], obs.OBS_TEXT_INFO)
    return p


def script_update(settings):
    S['enabled'] = obs.obs_data_get_bool(settings, 'enabled')
    S['margin'] = obs.obs_data_get_double(settings, 'margin')
    S['reencode'] = obs.obs_data_get_bool(settings, 'reencode')
    S['resets'] = obs.obs_data_get_double(settings, 'resets')
    S['out'] = obs.obs_data_get_string(settings, 'out')
    S['pb_only'] = obs.obs_data_get_bool(settings, 'pb_only')
    S['pb_title'] = obs.obs_data_get_bool(settings, 'pb_title')
    ff = obs.obs_data_get_string(settings, 'ffmpeg')
    if ff:
        rc.FFMPEG = ff
        probe = os.path.join(os.path.dirname(ff), 'ffprobe.exe')
        if os.path.exists(probe):
            rc.FFPROBE = probe


def check_ffmpeg():
    import shutil
    if not (os.path.exists(rc.FFMPEG) or shutil.which(rc.FFMPEG)):
        st['last'] = 'ffmpeg not found: run "winget install Gyan.FFmpeg" in a terminal, or pick ffmpeg.exe in these settings'
        say(st['last'])


def current_recording_path():
    try:
        return obs.obs_frontend_get_last_recording() or None
    except Exception:
        return None


def on_event(ev):
    if ev == obs.OBS_FRONTEND_EVENT_RECORDING_STARTED:
        st['recording'] = True
        st['start'] = time.time()
        st['path'] = current_recording_path()
        use_recording_folder()
        evs = rc.read_events(S['sav'])
        st['seen'] = rc.tail(evs)                           # only runs finished from now on
        st['best'] = rc.best_times(evs, S['out'] or os.path.join(rc.REC, 'Runs'))
        st['game_mtime'] = 0.0
        read_game(settle=0)
        st['pending'] = []
        st['last'] = 'recording: watching for finished runs'
        say(f'recording started, watching {S["sav"]} ({os.path.basename(st["path"]) if st["path"] else "file found by name"})')
    elif ev == obs.OBS_FRONTEND_EVENT_RECORDING_STOPPED:
        poll()                                                # pick up a finish right before stopping
        st['recording'] = False
        flush_all()
        st['last'] = f'stopped ({st["cuts"]} clips this session)'
        say('recording stopped')


def use_recording_folder():
    """Look for the recording, and put clips, in the folder OBS is recording into (no fixed path)."""
    if st['path']:
        rc.REC = os.path.dirname(st['path'])


def read_game(settle=SETTLE):
    """Your best times as the game has them. Read when a recording starts and again after the game saved."""
    path = rc.game_save(os.path.dirname(S['sav']))
    try:
        mt = os.path.getmtime(path) if path else 0.0
    except OSError:
        return
    if not mt or mt == st['game_mtime'] or time.time() - mt < settle:
        return
    best = rc.game_bests(path)
    if best:
        st['game'], st['game_mtime'] = best, mt
    elif not st['game']:
        say("could not read the game's best times; a PB is judged from the earlier clips instead")
        st['game_mtime'] = mt


def is_pb(mapname, ms):
    """Faster than the best time in the game. Clips made earlier only count for a map the game has no time for."""
    key = mapname.lower()
    before = st['game'].get(key, st['best'].get(mapname, float('inf')))
    if ms >= before:
        return False
    st['best'][mapname] = ms
    if st['game']:
        st['game'][key] = ms
    return True


def recording_file():
    p = st['path']
    if p and os.path.exists(p):
        return p
    rec = rc.active_recording(time.time())
    return rec[1] if rec else None


def cut_job(e):
    kind, mapname, ms, utc, real, wall, pb = e
    try:
        path = recording_file()
        if not path:
            say(f'{kind} {mapname} {rc.fmt_time(ms)}: recording file not found, skipped')
            return
        start_ts = st['start'] if st['start'] else (rc.rec_start_from_name(path) or wall)
        off = wall - start_ts
        out = S['out'] or os.path.join(rc.REC, 'Runs')
        dest = rc.make_clip(path, off, kind, mapname, ms, wall, S['reencode'], S['margin'], out, pb and S['pb_title'])
        if dest:
            st['cuts'] += 1
            st['last'] = f'saved {os.path.basename(dest)}'
    except Exception as ex:
        say(f'cut error: {ex}')
    finally:
        st['busy'] -= 1


def start_cut(e):
    st['busy'] += 1
    threading.Thread(target=cut_job, args=(e,), daemon=True).start()


def flush_all():
    for e in list(st['pending']):
        st['pending'].remove(e)
        start_cut(e)


def poll():
    try:
        mt = os.path.getmtime(S['sav'])
    except OSError:
        return
    if mt == st['mtime']:
        return
    st['mtime'] = mt
    evs = rc.read_events(S['sav'])
    for kind, mapname, ms, utc, real in rc.new_events(evs, st['seen']):
        pb = False
        if kind == 'FIN':
            pb = is_pb(mapname, ms)
            if S['pb_only'] and not pb:
                st['last'] = f'{mapname} {rc.fmt_time(ms)}: not a PB, skipped'
                say(st['last'])
                continue
        if kind == 'FIN' or (kind == 'RESET' and S['resets'] > 0 and ms / 1000.0 >= S['resets']):
            w = rc.event_wall(utc, mt)                                    # UTC stamp in the log = moment of the event
            if st['start'] and w < st['start'] - 2:                       # older than this recording: never cut it from the wrong file
                continue
            st['pending'].append((kind, mapname, ms, utc, real, w, pb))
            st['last'] = f'{kind} {mapname} {rc.fmt_time(ms)}: cutting in a few seconds'
            say(st['last'])
    st['seen'] = rc.tail(evs) or st['seen']


def tick():
    if not (S['enabled'] and st['recording']):
        return
    poll()
    read_game()
    now = time.time()
    for e in list(st['pending']):
        if now >= e[5] + S['margin'] + 2.0:                  # margin after the finish + a moment for the file to flush
            st['pending'].remove(e)
            start_cut(e)


def script_load(settings):
    obs.obs_frontend_add_event_callback(on_event)
    obs.timer_add(tick, 250)
    if obs.obs_frontend_recording_active():                    # script enabled while already recording
        on_event(obs.OBS_FRONTEND_EVENT_RECORDING_STARTED)
        st['start'] = None                                     # unknown: the file name's start time is used
        st['path'] = current_recording_path()
        use_recording_folder()
    check_ffmpeg()
    say('loaded')


def script_unload():
    obs.timer_remove(tick)
    obs.obs_frontend_remove_event_callback(on_event)
