#!/usr/bin/env python3
"""Build the M6 crop & weather dashboard content (images, reports, manifest).

Usage:
  python3 build_dashboard.py REPO_DIR [--stamped DIR] [--sm DIR] [--wx DIR] [--keep-days N]

Reads the logo-stamped outputs of the Crop Maps project and writes web-sized
WebP copies plus site/data/manifest.json into REPO_DIR/site. Only changed
images are re-encoded (source size+mtime is remembered in site/data/cache.json).
Daily items (soil moisture, crop watch, daily weather) older than --keep-days
are removed from the site.
"""
import argparse, json, os, re, shutil, sys, datetime as dt
from pathlib import Path
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
PF = Path('/mnt/project-files')
FC = PF / 'forecast-concerns'

# --------------------------------------------------------------------------- labels
COUNTRY_LABEL = {
    'United_States': 'United States', 'United_Kingdom': 'United Kingdom', 'South_Africa': 'South Africa',
    'North_Africa': 'North Africa', 'South_America': 'South America', 'Southeast_Asia': 'Southeast Asia',
    'EU': 'European Union',
}
# book order (Chris 2026-12-05) plus regions
ORDER = ['Global', 'United States', 'Canada', 'Mexico', 'Argentina', 'Brazil', 'Paraguay', 'Uruguay', 'Bolivia',
         'South America', 'European Union', 'United Kingdom', 'Ukraine', 'Russia', 'North Africa', 'South Africa',
         'China', 'India', 'Australia', 'Malaysia', 'Indonesia', 'Southeast Asia']
# which soil-moisture region map covers each country
SM_REGION = {
    'global': ORDER,
    'north_america': ['United States', 'Canada', 'Mexico'],
    'south_america': ['Argentina', 'Brazil', 'Paraguay', 'Uruguay', 'Bolivia', 'South America'],
    'europe_black_sea': ['European Union', 'United Kingdom', 'Ukraine', 'Russia'],
    'russia_kazakhstan': ['Russia'],
    'north_africa': ['North Africa'],
    'south_africa': ['South Africa'],
    'china': ['China'],
    'india': ['India'],
    'australia': ['Australia'],
}
SM_LABEL = {'global': 'World', 'north_america': 'North America', 'south_america': 'South America',
            'europe_black_sea': 'Europe and Black Sea', 'russia_kazakhstan': 'Russia and Kazakhstan',
            'north_africa': 'North Africa', 'south_africa': 'South Africa', 'china': 'China', 'india': 'India',
            'australia': 'Australia'}
CROP_LABEL = {'wheat': 'Wheat', 'corn': 'Corn', 'soybeans': 'Soybeans', 'oil_palm': 'Oil palm'}


def crops_of(name):
    n = name.lower()
    out = []
    if 'wheat' in n or 'durum' in n: out.append('wheat')
    if 'corn' in n or 'maize' in n: out.append('corn')
    if 'soy' in n: out.append('soybeans')
    if 'palm' in n: out.append('oil_palm')
    if 'all_crops' in n: out = ['wheat', 'corn', 'soybeans']
    return out


def kind_of(name):
    if 'calendar' in name: return 'calendar'
    if 'climograph' in name: return 'climograph'
    if 'weather_stations' in name: return 'stations'
    return 'area'


def title_of(stem, country):
    t = stem
    pre = country.lower().replace(' ', '_') + '_'
    for p in (pre, 'eu_', 'global_'):
        if t.startswith(p):
            t = t[len(p):]
    t = t.replace('_', ' ')
    t = re.sub(r'\bnuts2\b', 'NUTS-2 regions', t)
    t = re.sub(r'\bsa2\b', 'SA2 regions', t)
    t = re.sub(r'\b1st\b', '1st', t)
    t = t[0].upper() + t[1:] if t else stem
    return f'{country}: {t}'


# --------------------------------------------------------------------------- images
class Encoder:
    def __init__(self, site):
        self.site = site
        self.cache_f = site / 'data' / 'cache.json'
        self.cache = json.loads(self.cache_f.read_text()) if self.cache_f.exists() else {}
        self.used = set()
        self.n_new = 0

    def webp(self, src: Path, rel: str, full=2000, thumb=520):
        """rel like 'img/maps/Argentina/x' (no extension). Returns (full_rel, thumb_rel, w, h)."""
        st = src.stat()
        key = f'{st.st_size}:{int(st.st_mtime)}'
        f_rel, t_rel = rel + '.webp', rel + '.thumb.webp'
        self.used.update([f_rel, t_rel])
        c = self.cache.get(rel)
        if c and c['key'] == key and (self.site / f_rel).exists() and (self.site / t_rel).exists():
            return f_rel, t_rel, c['w'], c['h']
        im = Image.open(src)
        im = im.convert('RGBA') if im.mode in ('P', 'LA') else im
        if im.mode == 'RGBA':
            bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.split()[3]); im = bg
        else:
            im = im.convert('RGB')
        s = min(1.0, full / max(im.size))
        big = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS) if s < 1 else im
        ts = thumb / big.width
        th = big.resize((thumb, round(big.height * ts)), Image.LANCZOS)
        (self.site / f_rel).parent.mkdir(parents=True, exist_ok=True)
        big.save(self.site / f_rel, 'WEBP', quality=85, method=6)
        th.save(self.site / t_rel, 'WEBP', quality=75, method=6)
        self.cache[rel] = {'key': key, 'w': big.width, 'h': big.height}
        self.n_new += 1
        return f_rel, t_rel, big.width, big.height

    def save(self):
        self.cache = {k: v for k, v in self.cache.items() if k + '.webp' in self.used}
        self.cache_f.write_text(json.dumps(self.cache, indent=0, sort_keys=True))


def item(enc, src, rel, **kw):
    f, t, w, h = enc.webp(src, rel)
    d = dict(src=f, thumb=t, w=w, h=h)
    d.update(kw)
    return d


# --------------------------------------------------------------------------- sections
def build_static(enc, stamped):
    out = []
    for cdir in sorted(Path(stamped).iterdir()):
        if not (cdir / 'maps').is_dir():
            continue
        country = COUNTRY_LABEL.get(cdir.name, cdir.name.replace('_', ' '))
        for png in sorted((cdir / 'maps').glob('*.png')):
            stem = png.stem
            if 'BCBA_zones' in stem:  # dropped from the book (Chris 2026-12-07)
                continue
            kind = kind_of(stem)
            crops = crops_of(stem)
            if kind == 'climograph' and not crops:
                crops = []  # climographs apply to every crop
            out.append(item(enc, png, f'img/maps/{cdir.name}/{stem}', kind=kind, country=country,
                            crops=crops, title=title_of(stem, country), file=png.name))
    out.sort(key=lambda d: (ORDER.index(d['country']) if d['country'] in ORDER else 99, d['title']))
    return out


DATE_RE = re.compile(r'(\d{4}-\d{2}-\d{2})')


def recent_dates(paths, keep):
    ds = sorted({DATE_RE.search(p.name).group(1) for p in paths if DATE_RE.search(p.name)})
    return ds[-keep:]


def build_soil(enc, sm, keep):
    maps = list((sm / 'daily' / 'maps').glob('*_soil_moisture_*.png'))
    dates = recent_dates(maps, keep)
    out = {}
    for d in dates:
        lst = []
        for reg in SM_REGION:
            p = sm / 'daily' / 'maps' / f'{reg}_soil_moisture_{d}.png'
            if p.exists():
                lst.append(item(enc, p, f'img/soil/{d}/{reg}', region=reg, title=f'{SM_LABEL[reg]}: soil moisture vs normal, {d}',
                                countries=SM_REGION[reg]))
        out[d] = lst
    return out


def md_to_html(md_text, img_map):
    import markdown
    def img(m):
        p = Path(m.group(1).split('|')[0].strip())
        r = img_map.get(p.name)
        if not r:
            return ''
        return f'\n<figure><a href="{r["src"]}" data-lightbox><img src="{r["thumb"].replace(".thumb", "")}" alt="{r["title"]}" loading="lazy"></a></figure>\n'
    md_text = re.sub(r'\[\[IMG ([^\]]+)\]\]', img, md_text)
    md_text = re.sub(r'\[\[(PAGEBREAK|MAP [^\]]*)\]\]', '', md_text)
    return markdown.markdown(md_text, extensions=['tables'])


def build_watch(enc, sm, site, keep, keep_pdf):
    cw = sm / 'crop_watch'
    maps = list((cw / 'maps').glob('*_growing_now_soil_moisture_*.png'))
    dates = recent_dates(maps, keep)
    reports = {}
    for p in sorted((cw / 'report').glob('crop_moisture_watch_*_data_*.md')):  # later run date wins
        reports[DATE_RE.findall(p.name)[-1]] = p
    out = {}
    rep_dir = site / 'reports'
    rep_dir.mkdir(parents=True, exist_ok=True)
    keep_files = set()
    for i, d in enumerate(dates):
        lst, img_map = [], {}
        for crop in CROP_LABEL:
            p = cw / 'maps' / f'{crop}_growing_now_soil_moisture_{d}.png'
            if p.exists():
                it = item(enc, p, f'img/watch/{d}/{crop}', crop=crop,
                          title=f'{CROP_LABEL[crop]} growing now: soil moisture vs normal, {d}')
                lst.append(it)
                img_map[p.name] = it
        tp = cw / 'maps' / f'top_concerns_map_{d}.png'
        if tp.exists():
            it = item(enc, tp, f'img/watch/{d}/top_concerns', crop='',
                      title=f'Top concerns: crops growing now, soil moisture {d}')
            lst.insert(0, it)
            img_map[tp.name] = it
        entry = {'maps': lst}
        md = reports.get(d)
        if md:
            for ref in re.findall(r'\[\[IMG ([^\]]+)\]\]', md.read_text(encoding='utf-8')):
                rp = Path(ref.split('|')[0].strip())
                if rp.name in img_map:
                    continue
                cands = [rp, cw / 'maps' / rp.name, FC / 'maps' / rp.name]
                src = next((c for c in cands if c.exists()), None)
                if src:
                    it = item(enc, src, f'img/watch/{d}/{rp.stem}', crop='', title=rp.stem.replace('_', ' ').capitalize())
                    lst.append(it)
                    img_map[rp.name] = it
            html = md_to_html(md.read_text(encoding='utf-8'), img_map)
            # make image links relative to site root
            hf = rep_dir / f'crop_moisture_watch_data_{d}.html'
            hf.write_text(html, encoding='utf-8')
            keep_files.add(hf.name)
            entry['report_html'] = f'reports/{hf.name}'
            first = md.read_text(encoding='utf-8').splitlines()[0].lstrip('# ').strip()
            entry['title'] = first
            pdf = md.with_suffix('.pdf')
            if pdf.exists() and i >= len(dates) - keep_pdf:
                dst = rep_dir / pdf.name
                if not dst.exists() or dst.stat().st_size != pdf.stat().st_size:
                    shutil.copy2(pdf, dst)
                keep_files.add(pdf.name)
                entry['pdf'] = f'reports/{pdf.name}'
        csv = cw / 'data' / f'crop_watch_by_country_{d}.csv'
        if csv.exists():
            entry['countries'] = watch_table(csv)
        out[d] = entry
    for f in rep_dir.iterdir():
        if f.name not in keep_files:
            f.unlink()
    return out


def watch_table(csv):
    import csv as C
    rows = []
    with open(csv, newline='', encoding='utf-8') as fh:
        for r in C.DictReader(fh):
            if r.get('in_book') != 'True':
                continue
            st = r['stage']
            if st in ('Not in the field', 'Dormant') or not st:
                continue
            rows.append({k: r[k] for k in ('crop', 'country', 'stage', 'season', 'area_kha', 'share_of_national_pct',
                                           'percentile', 'dry_pct_of_national', 'wet_pct_of_national', 'change_7d',
                                           'problem', 'concern')})
    return rows


def build_weather(enc, wx, keep):
    """Daily Weather project maps: <wx>/<YYYY-MM-DD>/*.png (precip % of normal, Tmax/Tmin departures)."""
    out = {}
    if not wx or not Path(wx).is_dir():
        return out
    dirs = sorted([p for p in Path(wx).iterdir() if p.is_dir() and DATE_RE.fullmatch(p.name)])[-keep:]
    for d in dirs:
        lst = []
        for png in sorted(d.glob('*.png')):
            n = png.stem.lower()
            var = 'precip' if ('prec' in n or 'pct' in n or 'rain' in n) else 'tmax' if 'tmax' in n else 'tmin' if 'tmin' in n else 'other'
            lst.append(item(enc, png, f'img/weather/{d.name}/{png.stem}', var=var,
                            title=png.stem.replace('_', ' ').capitalize()))
        out[d.name] = lst
    return out


def prune(site, used):
    for p in (site / 'img').rglob('*.webp'):
        rel = str(p.relative_to(site))
        if rel.startswith('img/weather/'):  # published from Chris's PC by publish_weather.py
            continue
        if rel not in used:
            p.unlink()
    for p in sorted((site / 'img').rglob('*'), reverse=True):
        if p.is_dir() and not any(p.iterdir()):
            p.rmdir()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('repo')
    ap.add_argument('--stamped', default=str(PF / 'logo-stamp/stamped'))
    ap.add_argument('--sm', default=str(PF / 'soil-moisture/Soil_Moisture'))
    ap.add_argument('--wx', default=str(PF / 'dashboard-weather'))
    ap.add_argument('--keep-days', type=int, default=30)
    ap.add_argument('--keep-pdf-days', type=int, default=7)
    a = ap.parse_args()
    site = Path(a.repo) / 'site'
    (site / 'data').mkdir(parents=True, exist_ok=True)
    enc = Encoder(site)
    man = {
        'updated_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
        'order': ORDER,
        'crops': CROP_LABEL,
        'static': build_static(enc, a.stamped),
        'soil': build_soil(enc, Path(a.sm), a.keep_days),
        'watch': build_watch(enc, Path(a.sm), site, a.keep_days, a.keep_pdf_days),
    }
    (site / 'data' / 'manifest.json').write_text(json.dumps(man, indent=1))
    enc.save()
    prune(site, enc.used)
    print(f"static {len(man['static'])}, soil days {len(man['soil'])}, watch days {len(man['watch'])}, "
          f"re-encoded {enc.n_new}")


if __name__ == '__main__':
    main()
