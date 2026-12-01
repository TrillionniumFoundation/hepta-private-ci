"""Create the sole new seed draw after source commit; seal all private inputs."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile

from run_batch import EXPERIMENT, transform


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def run(repo, original, candidates, programs, prior, destination, commit):
    assert len(commit) == 40 and all(c in '0123456789abcdef' for c in commit)
    destination.mkdir(exist_ok=False)
    root = destination / 'input'; root.mkdir()
    dirs = ('wsp_analytic_belief_confirm_20261201', 'wsp_analytic_belief_cloud_confirm_20261201')
    for directory in dirs:
        for path in (repo / 'qualification' / directory).iterdir():
            if path.suffix in ('.py','.json','.md'):
                target = root / 'source' / directory / path.name
                target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(path,target)
    for directory, name in (('wsp_robust_actual_replay_20261201','validate.py'),
                            ('wsp_repair_capacity_20261201','diagnose.py')):
        target = root / 'source' / directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / 'qualification' / directory / name,target)
    for section in ('reference','semantic'):
        source = original / 'authenticated_v1/044/outer/source' / section
        for path in source.glob('*.py'):
            target = root / 'original/authenticated_v1/044/outer/source' / section / path.name
            target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(path,target)
    pins = json.loads((root / 'source/wsp_analytic_belief_confirm_20261201/CANDIDATE_PINS.json').read_text())
    for name, expected in pins.items():
        parent = candidates if name in {a+'.MODEL.json.gz' for a in ('KEEP','EDIT','GD128_FULL','GD128_EIGHTH','REPAIR_EDIT','REPAIR_GD128_EIGHTH')} else programs
        raw = (parent / name).read_bytes(); assert pin(raw) == expected
        target = root / ('candidates' if parent == candidates else 'programs') / name
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
    target = root / 'prior_confirmation/OBSERVATIONS.jsonl'
    target.parent.mkdir(); shutil.copyfile(prior / 'OBSERVATIONS.jsonl',target)
    prior_rows = [json.loads(line) for line in target.read_text().splitlines()]
    assert len(prior_rows) == 128
    frozen = (root / 'source/wsp_analytic_belief_confirm_20261201/confirm.py').read_text()
    manifest = json.loads((root / 'source/wsp_analytic_belief_confirm_20261201/SOURCE_MANIFEST.json').read_text())
    assert pin(frozen.encode()) == manifest['confirm.py']
    adapted, patch = transform(frozen)
    # Source-level equivalence check of the entire per-world scientific loop.
    begin, end = '            batch_worlds=[];batch_context=[]\n', '        statistics={};events={}\n'
    old_body = frozen[frozen.index(begin):frozen.index(end)]
    new_body = adapted[adapted.index(begin):adapted.index("        result={'status':'COMPLETE_FROZEN_CLOUD_BATCH'")]
    assert new_body.replace(EXPERIMENT, 'hepta-native-belief-confirm-20261201-3fa9') == old_body
    compile(adapted, '<cloud controller>', 'exec')
    # No random operation occurs above this line. This is the sole new draw.
    seed = os.urandom(512*32)
    with (root / 'SEEDS.private.bin').open('xb') as out:
        out.write(seed); out.flush(); os.fsync(out.fileno())
    members = {str(p.relative_to(root)):pin(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}
    seal = {'schema':'hepta-cloud-input-seal-v1','experiment_id':EXPERIMENT,
        'protocol_commit':commit,'entropy_calls':1,'worlds':512,'batches':8,'worlds_per_batch':64,
        'seeds_sha256':hashlib.sha256(seed).hexdigest(),'candidate_pins':pins,'members':members,
        'scientific_loop_unchanged_modulo_experiment_id':True,'controller_patch':pin(patch.encode()),
        'no_world_generation_before_remote_durability_receipt':True}
    raw = (json.dumps(seal,indent=2)+'\n').encode()
    with (root / 'DURABLE_INPUT_SEAL.json').open('xb') as out:
        out.write(raw); out.flush(); os.fsync(out.fileno())
    archive = destination / 'Hepta_Analytic_Belief_Cloud_Confirmation_Inputs_20261201.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(root.rglob('*')):
            if path.is_file():z.write(path,str(path.relative_to(root)))
    with zipfile.ZipFile(archive) as z:
        for name, expected in members.items():assert pin(z.read(name)) == expected
        assert z.read('DURABLE_INPUT_SEAL.json') == raw
    receipt = {'archive':dict(path=str(archive),**pin(archive.read_bytes())),
               'input_seal':pin(raw),'seeds_sha256':seal['seeds_sha256'],'members':len(members)+1,
               'new_worlds_generated':0,'must_persist_archive_and_seeds_remotely_before_execution':True}
    (destination / 'PREPARATION_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:7]),sys.argv[7])
