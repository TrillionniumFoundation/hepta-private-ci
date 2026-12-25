"""Project closed original gate evidence; no Git commands, policy run or scientific execution."""
import argparse
import collections
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
FIXED={
 'review':'4e08ea6c639746656c3d4e531c35a1b0a7ddf333a4c36b4264504e8c08446daa',
 'preparation':'c01b1abdbe1f74a7eab6be831f6e58b4ef244277a01d09e11bce04b85d412687',
 'run':'492b5d45dd0c5ad1579d6790b2c59738cb740c898942da79a1e3e3ee035f865c'}


def identity(p):
    b=p.read_bytes()
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())


def dump(name,value):
    with (HERE/name).open('x') as f:
        json.dump(value,f,indent=2,sort_keys=True)
        f.write('\n')


def verify(root,want):
    m=root/'MANIFEST.json'
    assert identity(m)['sha256']==want
    files=json.loads(m.read_bytes())['files']
    assert set(files)=={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=m}
    for name,expected in files.items():
        p=root/name
        assert not p.is_symlink() and p.resolve().is_relative_to(root.resolve()) and identity(p)==expected
    return identity(m)


def public_wait(root):
    path=root/'ACTUAL_WAIT.json'
    raw=json.loads(path.read_bytes())
    fields=('base','head','started_utc','ended_utc','wall_seconds','actual_exit_code','timed_out',
            'passed','source_before','source_after','source_unchanged','stdout','stderr','timeout_seconds')
    out={k:raw[k] for k in fields}
    out.update(command_projection=['python','-B','scripts/check_blob_size.py','--base',raw['base'],
        '--head',raw['head'],'--max-bytes','512000','--allowlist','.github/blob-size-allowlist.txt'],
        command_paths_are_relative_projection=True,raw_actual_wait_identity=identity(path))
    return raw,out


def main():
    p=argparse.ArgumentParser(__doc__)
    for name in ('review','preparation','run','original','gap-repair'):
        p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args()
    self_before=identity(Path(__file__))
    roots={name:getattr(args,name) for name in FIXED}
    manifests={name:verify(root,FIXED[name]) for name,root in roots.items()}
    old,old_public=public_wait(args.original)
    new,new_public=public_wait(args.run)
    assert old['actual_exit_code']==-15 and old['timed_out'] and not old['passed']
    assert new['actual_exit_code']==0 and not new['timed_out'] and new['passed']
    assert old['base']==new['base'] and old['head']==new['head']=='6bbb200946fc62dc32f817dbdbb80099738ac5ca'
    assert old['source_before']==old['source_after']==new['source_before']==new['source_after']
    assert identity(args.run/'stdout.log')==new['stdout'] and identity(args.run/'stderr.log')==new['stderr']
    stdout=(args.run/'stdout.log').read_bytes()
    lines=stdout.decode().splitlines()
    assert lines[0]=='Checked 2607 changed file(s) against the 512000-byte limit.' and len(lines)==2608
    categories=dict(collections.Counter(row.rsplit('[',1)[1].rstrip(']') for row in lines[1:]))
    assert categories=={'non-binary, ok':2496,'binary, ok':99,'non-binary, allowlisted':7,'binary, allowlisted':5}
    prep=json.loads((args.preparation/'RESULT.json').read_bytes())
    assert prep['passed'] and prep['actual_exit_code']==0 and prep['git_write_commands_completed']==187
    assert prep['needed_blobs_available']==2437 and prep['missing_blobs_after']==0
    repair=json.loads(args.gap_repair.read_bytes())
    assert repair['commit']=='209139ab376fc95bd1ce7f3871322ba553bdedae' and len(repair['summary'])==11
    assert all(x['fulfilled'] and not x['isError'] and x['blob_match'] and x['byte_match'] for x in repair['summary'])
    for name in ('stdout.log','stderr.log'):
        with (HERE/name).open('xb') as f:
            f.write((args.run/name).read_bytes())
    dump('ACTUAL_EXITS.json',dict(schema='hepta.blob-size-gate.public-exit-projection.v1',
        original=old_public,after_exact_preparation=new_public,
        private_host_paths_and_ephemeral_pid_omitted=True,actual_exits_unchanged=True))
    dump('RESULTS.json',dict(schema='hepta.blob-size-gate.public-results.v1',
        fixed_base=new['base'],fixed_head=new['head'],max_bytes=512000,checked_files=2607,categories=categories,
        actual_exit_code=0,wall_seconds=new['wall_seconds'],timeout_seconds=600,
        original_attempt=dict(actual_exit_code=-15,timed_out=True,wall_seconds=old['wall_seconds']),
        objects=dict(exact_insertions=187,canonical_bytes=2054258,needed_after=2437,missing_after=0,
            preparation_actual_exit_code=0,preparation_wall_seconds=prep['wall_seconds'],
            all_verified_before_first_write=True,fetches=0,index_and_worktree_unchanged=True),
        unchanged_sources=new['source_before'],input_manifests=manifests,
        local_fixed_range_gate_only=True,github_or_main_required_checks_claimed_pass=False,
        gate_reexecuted_by_projector=False,scientific_program_executed=False))
    dump('GAP_REPAIR_READBACK_SUMMARY.json',dict(commit=repair['commit'],files=repair['summary'],
        raw_readback_identity=identity(args.gap_repair),scientific_recomputation=False))
    with (HERE/'ORIGINAL_FIXED_HEAD_CSV_MISMATCH.json').open('xb') as f:
        f.write((args.run/'GAP_CSV_PUBLICATION_MISMATCH.json').read_bytes())
    for name,root in roots.items():
        with (HERE/(name.upper()+'_RAW_MANIFEST.json')).open('xb') as f:
            f.write((root/'MANIFEST.json').read_bytes())
    assert {name:verify(root,FIXED[name]) for name,root in roots.items()}==manifests
    assert identity(Path(__file__))==self_before
    files={p.name:identity(p) for p in sorted(HERE.iterdir()) if p.is_file()}
    dump('PUBLIC_MANIFEST.json',dict(schema='hepta.public-evidence.manifest.v1',files=files,
        file_count=len(files),total_bytes=sum(x['bytes'] for x in files.values())))
    print(json.dumps(dict(projected=True,payload_files=len(files),input_manifests_unchanged=True,
                         public_manifest=identity(HERE/'PUBLIC_MANIFEST.json')),indent=2))


if __name__=='__main__':
    main()
