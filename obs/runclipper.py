"""Run Clipper - cuts one clip per completed run out of the OBS recording that is running.

Reads the event log the RunClipper game mod writes (save slot RunClipperLog), works out where in the growing
recording each finished run is, waits a few seconds, and cuts  [finish - run time - 3 s, finish + 3 s]  with ffmpeg
(stream copy: no re-encode, so the cut starts at the keyframe just before the wanted start). The recording is never
touched or stopped. Clips go to <recordings>\\Runs\\<map>_<time>.mkv and every clip is added to Runs\\runs.csv.

  python runclipper.py                     watch forever (Ctrl+C to stop)
  python runclipper.py --once              process what is in the log now, then exit
  python runclipper.py --reencode          cut frame-exact with NVENC instead of stream copy
  python runclipper.py --save-resets 20    also clip dropped/restarted attempts longer than 20 s
Environment overrides for testing: RC_SAV, RC_REC, RC_OUT, RC_MARGIN, RC_WAIT.
"""
import argparse, calendar, csv, datetime as dt, os, re, shutil, struct, subprocess, sys, time

SAV = os.environ.get('RC_SAV') or os.path.join(os.environ.get('LOCALAPPDATA', ''), r'VHOLUME\Saved\SaveGames\RunClipperLog.sav')
REC = os.environ.get('RC_REC') or r'D:\VHOLUME\Recordings'   # the OBS script replaces this with the folder OBS is recording into
OUT = os.environ.get('RC_OUT') or os.path.join(REC, 'Runs')
MARGIN = float(os.environ.get('RC_MARGIN') or 3.0)       # seconds kept before the start and after the finish
WAIT = float(os.environ.get('RC_WAIT') or 5.0)           # seconds after the finish before cutting (margin + file flush)
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)         # no console flash when started from OBS / pythonw
_WINGET = os.path.join(os.environ.get('LOCALAPPDATA', ''), r'Microsoft\WinGet\Links')
FFMPEG = os.environ.get('RC_FFMPEG') or shutil.which('ffmpeg') or os.path.join(_WINGET, 'ffmpeg.exe')
FFPROBE = os.environ.get('RC_FFPROBE') or shutil.which('ffprobe') or os.path.join(_WINGET, 'ffprobe.exe')
LINE = re.compile(rb'RC1\|(START|FIN|RESET)\|([A-Za-z0-9_\-. ]*)\|(\d+)\|([0-9.\-: ]*)\|([0-9.]+)')


def event_wall(utc, fallback):
    """Wall-clock time of an event from the UTC stamp the game wrote into the log (fallback: the log file's mtime).
    The mtime is only right for the newest event; a backlog read in one go would all get the same time (#57)."""
    m = re.match(r'(\d{4})\.(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\.(\d{2})', utc or '')
    if not m:
        return fallback
    return calendar.timegm(tuple(map(int, m.groups())) + (0, 0, 0))


def log(msg):
    print(dt.datetime.now().strftime('%H:%M:%S'), msg, flush=True)


def read_events(path):
    try:
        data = open(path, 'rb').read()
    except OSError:
        return []
    return [(m.group(1).decode(), m.group(2).decode(), int(m.group(3)), m.group(4).decode(), float(m.group(5))) for m in LINE.finditer(data)]


def new_events(evs, last):
    """Events after `last` (the newest one already handled). Never count entries: the game caps the log
    (RC_MAX), so once it is full its length stays the same while the contents move on (#57)."""
    for i in range(len(evs) - 1, -1, -1):
        if evs[i] == last:
            return evs[i + 1:]
    return evs


def tail(evs):
    return evs[-1] if evs else None


def rec_start_from_name(path):
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})[ _](\d{2})-(\d{2})-(\d{2})', os.path.basename(path))
    if not m:
        return None
    return dt.datetime(*map(int, m.groups())).timestamp()          # OBS names files in local time


def active_recording(at):
    """The .mkv/.mp4 that was being written at wall-clock time `at` (modified after it, started before it)."""
    best = None
    try:
        names = os.listdir(REC)
    except OSError:
        return None
    for n in names:
        if not n.lower().endswith(('.mkv', '.mp4', '.flv', '.mov')):
            continue
        p = os.path.join(REC, n)
        try:
            mt = os.path.getmtime(p)
        except OSError:
            continue
        st = rec_start_from_name(p)
        if st is None or st > at + 2 or mt < at - 2:
            continue
        if best is None or st > best[0]:
            best = (st, p)
    return best


def probe_duration(path):
    try:
        r = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', path],
                           capture_output=True, text=True, timeout=30, creationflags=NOWIN)
        return float(r.stdout.strip())
    except Exception:
        return None


def fmt_time(ms):
    s = ms / 1000.0
    if s >= 60:
        return f'{int(s // 60)}m{s - 60 * int(s // 60):06.3f}'
    return f'{s:.3f}'


def safe_name(s):
    return re.sub(r'[^A-Za-z0-9_.\-]+', '_', s).strip('_') or 'map'


def best_times(evs, out):
    """Fastest finished time per map, from the log events and the clips already cut (runs.csv)."""
    best = {}
    for kind, mapname, ms, utc, real in evs:
        if kind == 'FIN':
            best[mapname] = min(best.get(mapname, ms), ms)
    try:
        with open(os.path.join(out, 'runs.csv'), encoding='utf-8') as f:
            for r in csv.reader(f):
                if len(r) > 3 and r[1] == 'FIN' and r[3].isdigit():
                    best[r[2]] = min(best.get(r[2], int(r[3])), int(r[3]))
    except OSError:
        pass
    return best


def game_save(folder=None):
    """The game's own save (VHOLUME_Save<n>.sav, the newest one), or None."""
    folder = folder or os.path.dirname(SAV)
    try:
        names = [os.path.join(folder, n) for n in os.listdir(folder) if re.fullmatch(r'VHOLUME_Save\d+\.sav', n, re.I)]
        return max(names, key=os.path.getmtime) if names else None
    except OSError:
        return None


def game_bests(path):
    """Your best time per map in ms, as the game itself has it (its save is only read). {} when it cannot be read.
    On the campaign maps the game keeps its best in steps of 0.05 s, rounded down."""
    try:
        b = open(path, 'rb').read()
        p = [0]

        def num(fmt):
            v = struct.unpack_from('<' + fmt, b, p[0])[0]
            p[0] += struct.calcsize(fmt)
            return v

        def text():
            n = num('i')
            size = n if n >= 0 else -2 * n
            if size > len(b) - p[0]:
                raise ValueError('text past the end')
            raw = b[p[0]:p[0] + size]
            p[0] += size
            return raw[:-1].decode('utf-8', 'replace') if n >= 0 else raw[:-2].decode('utf-16-le', 'replace')

        def types():
            n = num('i')
            if not 0 <= n <= 64:
                raise ValueError('type list')
            for _ in range(n):
                text(); types()

        if b[:4] != b'GVAS':
            return {}
        p[0] = 4
        if num('i') >= 3:
            p[0] += 4
        p[0] += 4 + 6 + 4
        text()
        p[0] += 4
        n = num('i')
        p[0] += 20 * n
        text()
        p[0] += 1
        while p[0] < len(b):
            name = text()
            if name in ('', 'None'):
                break
            kind = text(); types()
            size, flags = num('i'), num('B')
            p[0] += (4 if flags & 1 else 0) + (16 if flags & 2 else 0)
            end = p[0] + size
            if size < 0 or end > len(b):
                raise ValueError('size')
            if name == 'BestTimes' and kind == 'MapProperty':
                p[0] += 4
                best = {}
                for _ in range(num('i')):
                    m = text()
                    ms = num('q') // 10000                      # stored in steps of 100 ns
                    if ms > 0 and not m.endswith('_Normal_Base'):
                        best[m.lower()] = ms
                return best if p[0] == end else {}
            p[0] = end
    except (OSError, TypeError, ValueError, struct.error):
        pass
    return {}


def cut(src, start, end, dest, reencode):
    cmd = [FFMPEG, '-hide_banner', '-loglevel', 'error', '-n', '-ss', f'{start:.3f}', '-to', f'{end:.3f}', '-i', src]
    cmd += (['-c:v', 'h264_nvenc', '-cq', '18', '-c:a', 'aac', '-b:a', '320k'] if reencode else ['-c', 'copy'])
    cmd += ['-avoid_negative_ts', 'make_zero', dest]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=NOWIN)
    return r.returncode == 0, r.stderr.strip()


def make_clip(path, off, kind, mapname, ms, wall, reencode, margin=None, out=None, pb=False):
    """Cut one run out of `path`. `off` = seconds into the recording where the run finished."""
    margin = MARGIN if margin is None else margin
    out = out or OUT
    s = max(0.0, off - ms / 1000.0 - margin)
    e = off + margin
    os.makedirs(out, exist_ok=True)
    tag = '' if kind == 'FIN' else '_dropped'
    base = f'{safe_name(mapname)}_{fmt_time(ms)}{tag}{"_PB" if pb else ""}'
    if kind == 'FIN':                                   # _#N = which finished run on this map (name still sorts by time)
        n = 1
        try:
            with open(os.path.join(out, 'runs.csv'), encoding='utf-8') as f:
                n += sum(1 for r in csv.reader(f) if len(r) > 3 and r[1] == 'FIN' and r[2] == mapname)
        except OSError:
            pass
        base += f'_#{n:02d}'
    dest, k = os.path.join(out, base + '.mkv'), 2
    while os.path.exists(dest):
        dest = os.path.join(out, f'{base}_{k}.mkv'); k += 1
    ok, err = cut(path, s, e, dest, reencode)
    if not ok:
        log(f'  cut failed: {err}')
        return None
    log(f'{kind} {mapname} {fmt_time(ms)}  ->  {os.path.basename(dest)}  ({os.path.basename(path)} {s:.1f}s..{e:.1f}s)')
    csvp = os.path.join(out, 'runs.csv')
    new = not os.path.exists(csvp)
    with open(csvp, 'a', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['logged', 'kind', 'map', 'time_ms', 'clip', 'source', 'from_s', 'to_s'])
        w.writerow([dt.datetime.fromtimestamp(wall).isoformat(timespec='seconds'), kind, mapname, ms, os.path.basename(dest), os.path.basename(path), f'{s:.1f}', f'{e:.1f}'])
    return dest


def process(ev, now_unused, args):
    kind, mapname, ms, utc, real, wall = ev
    rec = active_recording(wall)
    if rec is None:
        log(f'{kind} {mapname} {fmt_time(ms)}: no recording was running, skipped')
        return True
    start_ts, path = rec
    off_name = wall - start_ts                                         # finish position by the file name's start time
    dur = probe_duration(path)
    off = off_name
    if dur is not None and time.time() - os.path.getmtime(path) < 4:    # still being written: container clock is exact
        off_probe = dur - (time.time() - wall)
        if abs(off_probe - off_name) <= 4:
            off = off_probe
        else:
            log(f'  note: name clock {off_name:.1f}s vs file clock {off_probe:.1f}s differ, using the name clock')
    return make_clip(path, off, kind, mapname, ms, wall, args.reencode) is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--reencode', action='store_true')
    ap.add_argument('--save-resets', type=float, default=0, help='also clip dropped attempts longer than N seconds (0 = off)')
    ap.add_argument('--from-start', action='store_true', help='also handle events already in the log (default: only new ones)')
    args = ap.parse_args()
    log(f'watching {SAV}\n          recordings {REC}  ->  {OUT}  (margin {MARGIN:g}s, cut {"re-encode" if args.reencode else "stream copy"})')
    seen = None if args.from_start else tail(read_events(SAV))
    last_mtime = 0.0
    pending = []
    while True:
        try:
            mt = os.path.getmtime(SAV)
        except OSError:
            mt = 0.0
        if mt != last_mtime:
            evs = read_events(SAV)
            for e in new_events(evs, seen):
                kind, mapname, ms, utc, real = e
                if kind == 'FIN' or (kind == 'RESET' and args.save_resets and ms / 1000.0 >= args.save_resets):
                    pending.append(e + (event_wall(utc, mt),))        # the UTC stamp in the log = the moment of the event
                    log(f'{kind} {mapname} {fmt_time(ms)} seen, cutting in {WAIT:g}s')
                elif kind == 'START':
                    log(f'START {mapname}')
            seen = tail(evs) or seen
            last_mtime = mt
        now = time.time()
        for ev in list(pending):
            if now >= ev[5] + WAIT:
                pending.remove(ev)
                try:
                    process(ev, now, args)
                except Exception as ex:
                    log(f'  error: {ex}')
        if args.once and not pending:
            return
        time.sleep(0.25)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
