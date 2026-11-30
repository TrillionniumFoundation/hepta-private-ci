"""Reproduce main's byte ledger and diff two captured Git advertisements."""
import argparse
import collections
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

MARKER = re.compile(rb'hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk', re.I)
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def advertisement(raw):
    mappings = {}
    for row in raw.splitlines():
        oid, ref = row.decode().split('\t')
        if ref in mappings:
            raise ValueError(f'duplicate reference {ref}')
        mappings[ref] = oid
    return mappings
def refkind(ref):
    if ref == 'HEAD': return 'HEAD'
    if ref.endswith('^{}'): return 'peeled'
    if ref.startswith('refs/heads/'): return 'branch'
    if ref.startswith('refs/tags/'): return 'tag'
    if ref.startswith('refs/pull/') and ref.endswith('/head'): return 'pr_head'
    if ref.startswith('refs/pull/') and ref.endswith('/merge'): return 'pr_merge'
    return 'other'
def verify_main(repo, sha):
    listing = subprocess.check_output(['git','-C',repo,'ls-tree','-rz',sha]).rstrip(b'\0')
    paths = collections.defaultdict(list)
    for line in listing.split(b'\0'):
        head,path = line.split(b'\t',1)
        _, typ, oid = head.split()
        if typ != b'blob': raise ValueError((path,typ))
        paths[oid].append(path.decode('utf8'))
    ledger = hashlib.sha256()
    markers, total = [], 0
    with tempfile.TemporaryFile() as request:
        request.write(b''.join(oid+b'\n' for oid in sorted(paths)))
        request.seek(0)
        with subprocess.Popen(['git','-C',repo,'cat-file','--batch'],stdin=request,stdout=subprocess.PIPE) as proc:
            for oid in sorted(paths):
                actual,kind,n = proc.stdout.readline().split()
                if actual != oid or kind != b'blob': raise ValueError((actual,kind,oid))
                raw = proc.stdout.read(int(n))
                if len(raw) != int(n) or proc.stdout.read(1)!=b'\n': raise ValueError('truncated object')
                expected = hashlib.sha1(b'blob '+n+b'\0'+raw).hexdigest().encode()
                if expected != oid: raise ValueError('Git object hash mismatch')
                total += len(raw)
                istext = b'\0' not in raw
                hit = istext and MARKER.search(raw) is not None
                if hit: markers.extend(paths[oid])
                ledger.update(b'\t'.join([oid,n,digest(raw).encode(),str(int(istext)).encode(),str(int(hit)).encode()])+b'\n')
        if proc.returncode != 0: raise ValueError('Git failed')
    return dict(main=sha, blob_paths=sum(map(len,paths.values())), distinct_blobs=len(paths), distinct_bytes=total, ledger_sha256=ledger.hexdigest(), hits=sorted(markers))
def main():
    parse = argparse.ArgumentParser()
    for name in ('git','prior','capture','output'): parse.add_argument(name,type=Path)
    args = parse.parse_args()
    prev_raw=gzip.decompress(args.prior.read_bytes()); cur_raw=args.capture.read_bytes()
    prev,cur = advertisement(prev_raw),advertisement(cur_raw)
    result = verify_main(str(args.git),cur['HEAD'])
    result['previous_advertisement_sha256']=digest(prev_raw)
    result['current_advertisement_sha256']=digest(cur_raw)
    result['advertised_current']=dict(collections.Counter(map(refkind,cur)))
    result['advertised_previous']=dict(collections.Counter(map(refkind,prev)))
    changes = {r: dict(previous=prev.get(r),current=cur.get(r)) for r in sorted(set(cur)|set(prev)) if prev.get(r)!=cur.get(r)}
    result['ref_changes'] = len(changes)
    result['ref_change_types'] = dict(collections.Counter('added' if not v['previous'] else 'removed' if not v['current'] else 'updated' for v in changes.values()))
    result['changed_ref_classes']=dict(collections.Counter(map(refkind,changes)))
    result['hcsn_named_branches']=len([r for r in cur if refkind(r)=='branch' and 'hcsn' in r.lower()])
    result['new_ref_oids']=sorted(set(cur.values())-set(prev.values()))
    result['removed_ref_oids']=sorted(set(prev.values())-set(cur.values()))
    args.output.mkdir(exist_ok=True,parents=True)
    (args.output/'refresh.json').write_text(json.dumps(result,indent=2)+'\n')
    (args.output/'ref_changes.json').write_text(json.dumps(changes,indent=2)+'\n')
    (args.output/'advertisement.tsv.gz').write_bytes(gzip.compress(cur_raw,compresslevel=6,mtime=0))
if __name__=='__main__':main()
