"""Verify the published native round capsules on the pinned scientific branch."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
from verify import fetch, git, read_objects, save_json, sha

HEAD = 'a7ad6810712de35bcfd9519b1f2fd9e0fd90af35'
PREFIX = 'qualification/hcsn_joint_flow_20261130/continuation/rounds'

def run(repo, dest, hydrate):
    paths = {}
    for entry in git(repo, 'ls-tree', '-r', '-z', HEAD, PREFIX).rstrip(b'\0').split(b'\0'):
        info, raw_name = entry.split(b'\t', 1)
        raw_round, name = raw_name.decode().rsplit('/', 2)[1:]
        paths.setdefault(int(raw_round), {})[name] = info.split()[2]
    if hydrate:
        fetch(repo, {oid for row in paths.values() for oid in row.values()})
    rows = []
    for number, files in sorted(paths.items()):
        objects = {oid: data for oid, kind, data in read_objects(repo, set(files.values()))}
        manifest = json.loads(objects[files['manifest.json']]); assert manifest['round'] == number
        parts = []
        for part in manifest['capsule_parts']:
            raw = objects[files[part['path']]]
            assert sha(raw) == part['sha256'] and len(raw) == part['bytes']; parts.append(raw)
        archive = b''.join(parts)
        assert sha(archive) == manifest['capsule_sha256']
        assert sha(objects[files['conclusion.md']]) == manifest['summary_sha256']
        public = {f['path']: f for f in manifest['files'] if f['in_repository_capsule']}
        nbytes = 0
        with zipfile.ZipFile(io.BytesIO(archive)) as zf:
            assert len(zf.infolist()) == len(public) and set(zf.namelist()) == set(public)
            for info in zf.infolist():
                m = public[info.filename]; assert info.file_size == m['bytes']
                data = zf.read(info); assert sha(data) == m['sha256']; nbytes += len(data)
        rows.append(dict(round=number, cumulative_accepted_ms=manifest['accepted_ms_including_history'], this_round_ms=manifest['round_ms'], published_members=len(public), listed_private_and_public=len(manifest['files']), uncompressed_published_bytes=nbytes, capsule_sha256=sha(archive), journal_prefix_sha256=manifest['index_prefix_sha256']))
    save_json(dest,dict(commit=HEAD,root=PREFIX,rounds=rows,published_member_instances=sum(r['published_members'] for r in rows),published_bytes=sum(r['uncompressed_published_bytes'] for r in rows),native_only_source_member_instances=sum(r['listed_private_and_public']-r['published_members'] for r in rows)))

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--graph',type=Path,required=True); parser.add_argument('--out',type=Path,required=True); parser.add_argument('--fetch',action='store_true'); args=parser.parse_args()
    run(args.graph,args.out,args.fetch)
