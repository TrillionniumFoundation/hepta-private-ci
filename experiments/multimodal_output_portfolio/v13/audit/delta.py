"""Compare two ls-remote --heads snapshots. No checkout, hooks or code execution."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve()
sys.path.insert(0, str(here.parents[2] / 'v12/audit'))
from content import TERMS, EXTRA, SOURCE, SPECIAL, verify
from lineage import FOCUS


def snapshot(path):
    data = path.read_bytes()
    refs = {row.split()[1].removeprefix('refs/heads/'): row.split()[0]
            for row in data.decode().splitlines()}
    return refs, dict(count=len(refs), sha256=sha256(data).hexdigest())


def tree(repo, sha):
    result = subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects',
                                      '-C', str(repo), 'ls-tree', '-rz', sha])
    files = {}
    for line in result.split(b'\0')[:-1]:
        meta, path = line.split(b'\t',1)
        mode, kind, obj = meta.decode().split()
        files[path.decode()] = (mode, kind, obj)
    return files


def diff(repo, base, current, collect):
    old, a = snapshot(base)
    new, b = snapshot(current)
    main = old['main']
    touched = defaultdict(set)
    changed = {}
    for branch, tip in sorted(new.items()):
        if old.get(branch) == tip:
            continue
        left = old.get(branch,main)
        before = tree(repo, left)
        after = tree(repo, tip)
        paths = {p for p in after.keys() | before.keys() if before.get(p) != after.get(p)}
        follow = []
        for p in sorted(paths & after.keys()):
            _, kind, key = after[p]
            lower = p.lower()
            if kind == 'blob' and (lower.endswith(SOURCE + EXTRA) or lower.rsplit('/',1)[-1] in SPECIAL):
                touched[key].add(p)
            if FOCUS.search(p):
                follow.append(p)
        changed[branch] = dict(added_branch=branch not in old, old_or_main=left, head=tip,
            paths=len(paths), removed=len(before.keys()-after.keys()), focus_paths=len(follow),
            focus_examples=follow[:2], total_files=len(after))
    if collect:
        return sorted(touched)
    total = 0
    symbols = Counter()
    hits = defaultdict(list)
    with subprocess.Popen(['git','--no-lazy-fetch','--no-replace-objects','-C',str(repo),
                           'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as read:
        for key, paths in sorted(touched.items()):
            read.stdin.write((key+'\n').encode())
            read.stdin.flush()
            got, kind, size = read.stdout.readline().split()
            assert got.decode()==key and kind==b'blob'
            data = read.stdout.read(int(size))
            assert read.stdout.read(1)==b'\n'
            verify(key,kind,data)
            total += len(data)
            for term in TERMS:
                if term in data:
                    symbols[term.decode()] += 1
                    if not all(x.startswith('experiments/multimodal_output_portfolio/v12/') for x in paths):
                        hits[term.decode()].append(min(paths))
        read.stdin.close()
    return dict(old=a, new=b, main=new['main'], unchanged=sum(old.get(k)==v for k,v in new.items()),
        deleted=sorted(old.keys()-new.keys()), updated=changed, bytes=total, blobs=len(touched),
        symbols=symbols, examples_outside_v12={k:sorted(set(v))[:3] for k,v in hits.items()})


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for name in ('repo','base','current'):
        p.add_argument(name,type=Path)
    p.add_argument('--collect',action='store_true')
    args = p.parse_args()
    d = diff(**vars(args))
    print('\n'.join(d) if args.collect else json.dumps(d,indent=2,sort_keys=True))
