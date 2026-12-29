"""Path and object inventory, masked deduplication and inert extraction only."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parent
TRANSFER = ROOT.parent/'causal_transfer_20261229'
ONLINE = ROOT.parent/'causal_online_20261229'
ROBUST = ROOT.parent/'causal_robust_20261229'
sys.path[:0] = [str(TRANSFER), str(ONLINE), str(ROBUST)]
from corpus import clean, events, masked, save, check
from public_sources import request, inventory, META, COHORTS

REPO = 'TrillionniumFoundation/hepta-runtime'
REF = '28bcc3cf2a51cd0614c21a414a2e81b784299f82'
LIMIT = 64


def load(path):
    return json.loads(path.read_bytes())


def register(native, earlier):
    runtime = load(TRANSFER/'sources.json')['runtime']
    check(runtime['repo']==REPO and runtime['commit']==REF, 'fixed repository')
    check(len(native)==373 and len({v[0] for v in native})==len(native), 'inventory')
    seen = {entry[1] for key in COHORTS for entry in earlier[key]}
    check([v for v in native if v[2]<=65536 and v[1] not in seen]==runtime['files'], 'previous slice')
    candidates = []
    objects = set()
    for name,blob,n in native:
        check(name.startswith('hia/native/') and name.endswith('.hepta') and '..' not in name, 'path')
        if n<=65536:
            continue
        status = 'prior' if blob in seen else ('duplicate' if blob in objects else 'unselected')
        objects.add(blob)
        candidates.append([name,blob,n,status])
    selected = set(sorted(objects-seen)[:LIMIT])
    for row in candidates:
        if row[-1]=='unselected' and row[1] in selected:
            row[-1]='selected'
    chosen = [r[:3] for r in candidates if r[-1]=='selected']
    check(len(chosen)==len(selected)==LIMIT, 'selection')
    return dict(repo=REPO,commit=REF,committer=runtime['committer'],all_native=len(native),
                candidates=candidates,files=chosen)


def verified(folder, path, blob, n):
    raw = (folder/(blob+'.hepta')).read_bytes()
    check(len(raw)==n and hashlib.sha1(b'blob '+str(n).encode()+b'\0'+raw).hexdigest()==blob, path)
    return raw


def prior_contexts(previous):
    # All previous parseable candidates count, even if rejected as near matches.
    known = {k:tuple(v) for k,v in load(TRANSFER/'masked.json').items()}
    for info in load(TRANSFER/'sources.json').values():
        for name,blob,n in info['files']:
            raw = verified(previous,name,blob,n)
            try:
                ids = masked(events(raw.decode()))
            except ValueError:
                continue
            known['transfer/'+name] = ids
    return known


def extract(folder,previous,dest):
    known = prior_contexts(previous)
    panel = {}
    for name,blob,n in load(ROOT/'sources.json')['files']:
        raw = verified(folder,name,blob,n)
        try:
            panel[name] = events(raw.decode('utf-8'))
        except ValueError:
            panel[name] = None
    kept,audit = clean(panel,known)
    dest.mkdir(exist_ok=False)
    save(dest/'audit.json',audit)
    save(dest/'events.json',kept)
    return kept,audit


def reproduce(folder,earlier_cache):
    from urllib.parse import quote
    folder.mkdir(exist_ok=True)
    earlier_cache.mkdir(exist_ok=True)
    earlier = {key:inventory(earlier_cache,key,META['cohorts'][key]['commit']) for key in COHORTS}
    def fetch(rev,recursive=False):
        url = f'https://api.github.com/repos/{REPO}/git/trees/{rev}'
        tree = json.loads(request(url+('?recursive=1' if recursive else '')))
        check(not tree.get('truncated',False),'incomplete tree')
        return tree['tree']
    hia = next(node for node in fetch(REF) if node['path']=='hia')
    native = [['hia/'+e['path'],e['sha'],e['size']] for e in fetch(hia['sha'],True)
              if e['path'].startswith('native/') and e['path'].endswith('.hepta')]
    meta = register(native,earlier)
    check(meta==load(ROOT/'sources.json'),'unmatched source selection')
    for name,blob,n in meta['files']:
        target = folder/(blob+'.hepta')
        if not target.exists():
            raw = request(f'https://raw.githubusercontent.com/{REPO}/{REF}/{quote(name)}')
            with target.open('xb') as f:
                f.write(raw)
        verified(folder,name,blob,n)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('earlier_cache',type=Path)
    args=ap.parse_args()
    reproduce(args.folder,args.earlier_cache)
