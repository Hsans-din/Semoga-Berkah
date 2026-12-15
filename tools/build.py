#!/usr/bin/env python3
"""
Membangun public/index.html dari source/original.html (file asli dari pemilik)
dengan menerapkan seluruh perbaikan hasil audit. Setiap patch harus cocok TEPAT
satu kali (kecuali ditandai), sehingga build gagal kalau sumber berubah.

Jalankan:  python3 tools/build.py
"""
import base64, hashlib, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'source', 'original.html')
OUT = os.path.join(ROOT, 'public', 'index.html')
VENDOR = os.path.join(ROOT, 'public', 'vendor', 'xlsx.full.min.js')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glob, importlib
from sync_client import SYNC_JS
from patches_html import PATCHES_HTML

def _load_groups():
    groups = [PATCHES_HTML]
    here = os.path.dirname(os.path.abspath(__file__))
    for path in sorted(glob.glob(os.path.join(here, 'patches_js*.py'))):
        mod = importlib.import_module(os.path.basename(path)[:-3])
        groups.append([v for k, v in vars(mod).items() if k.startswith('PATCHES_JS')][0])
    return groups


def main():
    s = open(SRC, encoding='utf-8').read().replace('\r\n', '\n')
    with open(VENDOR, 'rb') as f:
        sri = 'sha384-' + base64.b64encode(hashlib.sha384(f.read()).digest()).decode()
    s = s.replace('__SRI__', sri)
    applied = 0
    for group in _load_groups():
        for p in group:
            old, new = p[0], p[1]
            count = p[2] if len(p) > 2 else 1
            new = new.replace('__SRI__', sri)
            if old.startswith('re:'):
                pat = re.compile(old[3:], re.S)
                n = len(pat.findall(s))
                if (count == -1 and n < 1) or (count != -1 and n != count):
                    print('PATCH REGEX GAGAL (ditemukan %d, diharapkan %d):\n%s' % (n, count, old[:400]))
                    sys.exit(1)
                s = pat.sub(new[3:], s) if new.startswith('\x00T:') else pat.sub(lambda m: new, s)
            else:
                n = s.count(old)
                if (count == -1 and n < 1) or (count != -1 and n != count):
                    print('PATCH GAGAL (ditemukan %d, diharapkan %d):\n%s' % (n, count, old[:400]))
                    sys.exit(1)
                s = s.replace(old, new)
            applied += 1
    # Sisipkan modul sinkronisasi tepat sebelum </script> penutup skrip utama
    marker = "  document.getElementById('confirm-yes-btn').addEventListener('click', ()=>{"
    assert s.count(marker) == 1, 'marker confirm-yes-btn'
    s = s.replace(marker, SYNC_JS + '\n' + marker)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write(s)
    print('OK: %d patch diterapkan -> %s (%d byte)' % (applied, os.path.relpath(OUT, ROOT), len(s.encode())))


if __name__ == '__main__':
    main()
