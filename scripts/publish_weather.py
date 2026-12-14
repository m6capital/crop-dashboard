#!/usr/bin/env python
"""Publish the Daily Weather project's maps to the dashboard (runs on Chris's PC).

Reads X:\\Weather_data\\maps\\<YYYY-MM-DD>\\<region>_<N>day_<precip_pct|tmax_anom|tmin_anom>.png
(and maps\\stations\\stations_<country>.png), writes web-sized WebP copies to
<repo>\\site\\img\\weather\\ plus <repo>\\site\\data\\weather.json, then commits and pushes.
Only the newest --keep dates stay on the site.

Usage:  python publish_weather.py [--maps X:\\Weather_data\\maps] [--repo %USERPROFILE%\\crop-dashboard-publish]
                                  [--keep 7] [--no-push]
Needs: git (with access to github.com/m6capital/crop-dashboard), Python 3 + Pillow.
"""
import argparse, json, os, re, shutil, subprocess, sys, datetime as dt
from pathlib import Path
from PIL import Image

REPO_URL = 'https://github.com/m6capital/crop-dashboard'
NAME_RE = re.compile(r'^(?P<region>[a-z_]+?)_(?P<win>\d+)day_(?P<var>precip_pct|tmax_anom|tmin_anom)$')
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
VAR = {'precip_pct': 'precip', 'tmax_anom': 'tmax', 'tmin_anom': 'tmin'}
VAR_LABEL = {'precip': 'Precipitation, % of normal', 'tmax': 'Max temperature vs normal (°F)',
             'tmin': 'Min temperature vs normal (°F)'}
REGION_LABEL = {
    'global': 'World', 'north_america': 'North America', 'united_states': 'United States', 'canada': 'Canada',
    'south_america': 'South America', 'argentina': 'Argentina', 'brazil': 'Brazil',
    'europe_black_sea': 'Europe and Black Sea', 'ukraine': 'Ukraine', 'russia_kazakhstan': 'Russia and Kazakhstan',
    'north_africa': 'North Africa', 'south_africa': 'South Africa', 'china': 'China', 'india': 'India',
    'australia': 'Australia', 'southeast_asia': 'Southeast Asia',
}


GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME='M6 dashboard bot', GIT_AUTHOR_EMAIL='noreply@anthropic.com',
               GIT_COMMITTER_NAME='M6 dashboard bot', GIT_COMMITTER_EMAIL='noreply@anthropic.com')


def git(repo, *args, check=True):
    print('+ git', ' '.join(args))
    return subprocess.run(['git', '-C', str(repo), *args], check=check, env=GIT_ENV)


def sync(repo):
    """Rebase local commits onto origin/main; abort and stop on any failure."""
    if git(repo, 'pull', '--rebase', 'origin', 'main', check=False).returncode != 0:
        git(repo, 'rebase', '--abort', check=False)
        sys.exit('git pull --rebase failed; nothing was published.')


def webp(src, dst_base, full=1600, thumb=420):
    f, t = Path(str(dst_base) + '.webp'), Path(str(dst_base) + '.thumb.webp')
    if f.exists() and t.exists() and f.stat().st_mtime >= src.stat().st_mtime:
        with Image.open(f) as im:
            return im.size
    im = Image.open(src)
    if im.mode in ('P', 'LA', 'RGBA'):
        im = im.convert('RGBA'); bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.split()[3]); im = bg
    else:
        im = im.convert('RGB')
    s = min(1.0, full / max(im.size))
    big = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS) if s < 1 else im
    th = big.resize((thumb, round(big.height * thumb / big.width)), Image.LANCZOS)
    f.parent.mkdir(parents=True, exist_ok=True)
    big.save(f, 'WEBP', quality=80, method=5)
    th.save(t, 'WEBP', quality=72, method=5)
    return big.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--maps', default=r'X:\Weather_data\maps')
    ap.add_argument('--repo', default=str(Path.home() / 'crop-dashboard-publish'))
    ap.add_argument('--keep', type=int, default=7)
    ap.add_argument('--no-push', action='store_true')
    a = ap.parse_args()
    maps, repo = Path(a.maps), Path(a.repo)

    if not (repo / '.git').exists():
        subprocess.run(['git', 'clone', '--depth', '1', REPO_URL, str(repo)], check=True)
    sync(repo)

    site = repo / 'site'
    out = site / 'img' / 'weather'
    dates = sorted(p.name for p in maps.iterdir() if p.is_dir() and DATE_RE.match(p.name))[-a.keep:]
    man = {'updated_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
           'regions': REGION_LABEL, 'dates': {}, 'stations': []}
    for d in dates:
        items = []
        for png in sorted((maps / d).glob('*.png')):
            m = NAME_RE.match(png.stem)
            if not m:
                continue
            reg, win, var = m['region'], int(m['win']), VAR[m['var']]
            rel = f'img/weather/{d}/{png.stem}'
            w, h = webp(png, site / rel)
            items.append(dict(src=rel + '.webp', thumb=rel + '.thumb.webp', w=w, h=h, region=reg, window=win, var=var,
                              title=f"{REGION_LABEL.get(reg, reg.replace('_', ' ').title())}: {VAR_LABEL[var]}, last {win} days to {d}"))
        man['dates'][d] = items
        print(d, len(items), 'maps')
    st = maps / 'stations'
    if st.is_dir():
        for png in sorted(st.glob('stations_*.png')):
            rel = f'img/weather/stations/{png.stem}'
            w, h = webp(png, site / rel)
            c = png.stem[len('stations_'):].replace('_', ' ').title()
            man['stations'].append(dict(src=rel + '.webp', thumb=rel + '.thumb.webp', w=w, h=h,
                                        title=f'{c}: weather stations reporting'))
    # drop dates no longer kept
    if out.exists():
        for p in out.iterdir():
            if p.is_dir() and DATE_RE.match(p.name) and p.name not in dates:
                shutil.rmtree(p)
    (site / 'data').mkdir(parents=True, exist_ok=True)
    (site / 'data' / 'weather.json').write_text(json.dumps(man, indent=1), encoding='utf-8')

    git(repo, 'add', '-A', 'site/img/weather', 'site/data/weather.json')
    if subprocess.run(['git', '-C', str(repo), 'diff', '--cached', '--quiet']).returncode == 0:
        print('No changes to publish.'); return
    git(repo, 'commit', '-q', '-m', f'Daily weather maps {dates[-1] if dates else ""}')
    if a.no_push:
        return
    for _ in range(3):
        sync(repo)
        if git(repo, 'push', 'origin', 'HEAD:main', check=False).returncode == 0:
            print('Published.'); return
    sys.exit('Push failed; nothing was published.')


if __name__ == '__main__':
    main()
