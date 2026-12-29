"""Recompute the two index trees and compare selected working files. No build."""
import argparse
from pathlib import Path
import tomllib
import hashlib
import json
import os
import subprocess

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def object_id(kind, raw):
    framed = kind + b' ' + str(len(raw)).encode('ascii') + b'\0' + raw
    return hashlib.sha1(framed, usedforsecurity=False).hexdigest()


def listing(src):
    entries = {}
    raw = subprocess.check_output(['git', 'ls-files', '--stage', '-z'], cwd=src)
    for item in raw.split(b'\0'):
        if not item:
            continue
        header, path = item.split(b'\t', 1)
        mode, oid, stage = header.split()
        require(stage == b'0' and path not in entries, 'unmerged index')
        entries[path] = mode, oid.decode('ascii')
    return entries


def digest(entries):
    children = {}
    for path, record in entries.items():
        directory = children
        *parents, leaf = path.split(b'/')
        for parent in parents:
            directory = directory.setdefault(parent + b'/', {})
        directory[leaf] = record

    def visit(root):
        buf = bytearray()
        for name, node in sorted(root.items()):
            mode, oid = (b'40000', visit(node)) if isinstance(node, dict) else node
            buf += mode + b' ' + name.rstrip(b'/') + b'\0' + bytes.fromhex(oid)
        return object_id(b'tree', bytes(buf))

    return visit(children)


BASE='a0edb2a962e1ca9506d283ae407970624f29d17d'
TIP='02572ded0b3735ffd178161932c83fe4c7ed6b5d'
FLEET='878b8f9bbdd03b642ff9745283126232fa83210e'
AT='codex-rs/hepta-agentd/tests/'
FILES = [AT+'b04_ordinary.rs', AT+'support/b04_probe.rs']+[
    AT+'support/'+s+'.rs' for s in (
        'b04_history_read', 'b04_local_task_tests','b04_pon_stage_tests','b04_population',
        'b04_route','b04_observed_tests','fleet','terminal_cell_owner',
        'terminal_publication_owner','native_capture_effect',
    )
]+['codex-rs/hepta-agentd/src/native_terminal_owners_test_support.rs',
   'codex-rs/utils/cargo-bin/src/lib.rs','codex-rs/hepta-fleet/Cargo.toml','codex-rs/Cargo.toml','codex-rs/Cargo.lock']


def file_record(path, expected):
    data=path.read_bytes()
    require(object_id(b'blob',data)==expected, 'published blob mismatch')
    return dict(git_blob=expected,bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def inspect(base_checkout, candidate_checkout):
    os.environ.update(GIT_NO_LAZY_FETCH='1', GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='file')
    before=listing(base_checkout)
    after=listing(candidate_checkout)
    require((digest(before),digest(after)) == (BASE,TIP),'fixed index trees')
    require(before.keys()==after.keys() and {p.decode() for p in before if before[p]!=after[p]}==set(FILES[:2]),'only two files changed')
    pairs={}
    for path in FILES:
        old=file_record(base_checkout/path,before[path.encode()][1])
        current=file_record(candidate_checkout/path,after[path.encode()][1])
        pairs[path]=dict(parent=old,candidate=current) if current!=old else dict(shared=current)
    manifest=tomllib.loads((candidate_checkout/'codex-rs/hepta-fleet/Cargo.toml').read_text())
    lock=tomllib.loads((candidate_checkout/'codex-rs/Cargo.lock').read_text())
    direct=['trnm-protocol','trnm-release-bundle']
    for package in direct:
        require(manifest['dependencies'][package]['rev']==FLEET,'Fleet direct revision')
    resolved=sorted(direct+['trnm-crypto-primitives'])
    for name in resolved:
        records=[row['source'] for row in lock['package'] if row['name']==name]
        require(len(records)==1 and records[0].endswith('Trillionnium-Chain.git?rev='+FLEET+'#'+FLEET),'resolved Chain source')
    return dict(schema='b04-source-index-v1', direct=direct,resolved=resolved, parent_commit='9240a9bfd90a2b520fdf6e9a8b569d3a5ff82492',
        index_entries=len(before), parent_tree=BASE, candidate_tree=TIP, selected_files=len(pairs),
        changed=FILES[:2],files=pairs, fleet_dependency_revision=FLEET,
        exchange_cli_revision='660e56ddb933c9a30740599d86ea932d07dc6f5e')



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent',type=Path)
    parser.add_argument('candidate',type=Path)
    args=parser.parse_args()
    result=inspect(args.parent.resolve(strict=True),args.candidate.resolve(strict=True))
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=='__main__':
    main()
