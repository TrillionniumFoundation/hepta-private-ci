"""Verify a fixed Git advertisement's complete tip-tree and content ledger.

The incremental run can reuse a verified baseline ledger, commit map and raw
tree cache. A complete local Git object database works without either cache.
A partial clone fetches missing blobs. All supplied object bytes are hashed.
"""

import argparse
import collections
import gzip
import hashlib
import json
import re
import sqlite3
import subprocess
import zlib
from pathlib import Path


def git(repo, *args, input=None):
    return subprocess.check_output(['git', '-C', str(repo), *args], input=input)


def git_hash(kind, data):
    return hashlib.sha1(kind.encode() + b' ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def read_refs(path):
    refs = {}
    for row in path.read_text().splitlines():
        oid, name = row.split('\t')
        if name in refs:
            raise ValueError(name)
        refs[name] = oid
    return refs


def tree_objects(raw):
    pos = 0
    while pos < len(raw):
        space = raw.index(b' ',pos)
        end = raw.index(b'\0',space+1)
        yield raw[pos:space], raw[end+1:end+21].hex()
        pos = end+21


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, required=True)
    p.add_argument('--advertisement', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--baseline', type=Path)
    args = p.parse_args()
    root, prev, out = args.repo, args.baseline, args.out
    out.mkdir(parents=True,exist_ok=True)
    refs = read_refs(args.advertisement)
    targets = {oid for name,oid in refs.items() if name+'^{}' not in refs}
    roots_map, baseline_rows, prior_refs = {}, {}, {}
    db = None
    if prev:
        source = gzip.decompress((prev/'current-blobs-identity.tsv.gz').read_bytes())
        if hashlib.sha256(source).hexdigest() != '7f6b548b044f778dc46091a239a90b5675c9c13955770d5be3b4ef389e0b7ffe':
            raise ValueError('unexpected baseline ledger')
        baseline_rows = {row[:40].decode():row for row in source.splitlines(keepends=True)}
        roots_map = json.loads((prev/'baseline-0803-commit-roots.json').read_text())
        roots_map.update(json.loads((prev/'github-commit-trees.json').read_text()))
        prior_refs = read_refs(prev/'atomic-refs.tsv')
        db = sqlite3.connect('file:'+str(prev/'snapshot_dir.db')+'?mode=ro',uri=True)
    for oid in sorted(targets - roots_map.keys()):
        raw = git(root,'cat-file','commit',oid)
        if git_hash('commit',raw) != oid:
            raise ValueError(oid)
        k, tree = raw.splitlines()[0].split()
        if k != b'tree':
            raise ValueError('invalid commit header')
        roots_map[oid] = tree.decode()
    roots={roots_map[oid] for oid in targets}
    todo=list(roots); visited=set(); blobs=set(); links=set(); downloaded_trees=0
    while todo:
        oid=todo.pop()
        if oid in visited:
            continue
        from_db = db.execute('select raw from trees where oid=?',(oid,)).fetchone() if db else None
        if from_db:
            raw=zlib.decompress(from_db[0])
        else:
            raw=git(root,'cat-file','tree',oid)
            downloaded_trees+=1
        if git_hash('tree',raw)!=oid:
            raise ValueError(oid)
        visited.add(oid)
        for mode,child in tree_objects(raw):
            if mode==b'40000':
                todo.append(child)
            elif mode==b'160000':
                links.add(child)
            else:
                blobs.add(child)
    marker=re.compile(rb'hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk',re.I)
    rows={oid:baseline_rows[oid] for oid in blobs & baseline_rows.keys()}
    missing=sorted(blobs-rows.keys())
    (out/'new-blob-oids.txt').write_text(''.join(v+'\n' for v in missing))
    remote = subprocess.run(['git','-C',str(root),'config','--bool','--get','remote.origin.promisor'],capture_output=True,check=False)
    if missing and remote.stdout.strip()==b'true':
        subprocess.run(['git','-C',str(root),'fetch','--no-write-fetch-head','--no-tags','--recurse-submodules=no','--stdin','origin'],input=('\n'.join(missing)+'\n').encode(),check=True)
    for oid in missing:
        raw=git(root,'cat-file','blob',oid)
        if git_hash('blob',raw)!=oid:
            raise ValueError(oid)
        text=b'\0' not in raw
        row=f'{oid}\t{len(raw)}\t{hashlib.sha256(raw).hexdigest()}\t{int(text)}\t{int(text and bool(marker.search(raw)))}\n'
        rows[oid]=row.encode()
    ledger=b''.join(rows[oid] for oid in sorted(rows))
    (out/'current-blobs-identity.tsv.gz').write_bytes(gzip.compress(ledger,mtime=0))
    (out/'new-blob-rows.tsv').write_bytes(b''.join(rows[oid] for oid in missing))
    (out/'removed-blob-oids.txt').write_text(''.join(oid+'\n' for oid in sorted(baseline_rows.keys()-blobs)))
    (out/'tip-root-map.tsv.gz').write_bytes(gzip.compress(''.join(f'{oid}\t{roots_map[oid]}\n' for oid in sorted(targets)).encode(),mtime=0))
    delta=sorted(k for k in refs.keys()|prior_refs.keys() if refs.get(k)!=prior_refs.get(k))
    (out/'ref_changes.tsv').write_text('ref\told\tnew\n'+''.join(f"{k}\t{prior_refs.get(k,'-')}\t{refs.get(k,'-')}\n" for k in delta))
    stats={'scope':'all advertised tip trees; annotated tags peeled; shared raw Git object bytes counted once','main':refs['refs/heads/main'],'advertisement_sha256':hashlib.sha256(args.advertisement.read_bytes()).hexdigest(),'refs':len(refs),'branches':sum(k.startswith('refs/heads/') for k in refs),'hcsn_named_branches':sum(k.startswith('refs/heads/') and 'hcsn' in k.lower() for k in refs),'pull_heads':sum(k.startswith('refs/pull/') and k.endswith('/head') for k in refs),'pull_merges':sum(k.startswith('refs/pull/') and k.endswith('/merge') for k in refs),'tags':sum(k.startswith('refs/tags/') and not k.endswith('^{}') for k in refs),'peeled_tag_rows':sum(k.endswith('^{}') for k in refs),'changed_ref_rows':len(delta),'added_refs':len(refs.keys()-prior_refs.keys()),'removed_refs':len(prior_refs.keys()-refs.keys()),'distinct_tip_commits':len(targets),'unique_root_trees':len(roots),'verified_tree_objects':len(visited),'fresh_trees':downloaded_trees,'gitlinks':len(links),'distinct_blobs':len(blobs),'distinct_blob_bytes':sum(int(r.split(b'\t')[1]) for r in rows.values()),'reused_baseline_hash_rows':len(rows)-len(missing),'rehash_new_blobs':len(missing),'rehash_new_bytes':sum(int(rows[oid].split(b'\t')[1]) for oid in missing),'unreachable_prior_blobs':len(baseline_rows.keys()-blobs),'nul_free':sum(int(r.split(b'\t')[3]) for r in rows.values()),'hcsn_marker_matches':sum(int(r.split(b'\t')[4]) for r in rows.values()),'hcsn_matches_in_new':sum(int(rows[k].split(b'\t')[4]) for k in missing),'ledger_sha256':hashlib.sha256(ledger).hexdigest()}
    (out/'counts.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(json.dumps(stats,indent=2))

if __name__=='__main__':
    main()
