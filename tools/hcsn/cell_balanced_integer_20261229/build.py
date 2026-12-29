"""Produce a reproducible static transport package from the pre-run manifest."""
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
DOC = HERE.parents[2]/'research/hcsn_cell_balanced_integer_20261229'
BASE = 'experiments/multimodal_output_portfolio/'
C = 'research/cell_system_review_20261229/conditional_replay_v1/run1/comparison/'
A = BASE+'residual_controller_20261229/'
F = BASE+'finite_ndu_hcsn_bridge_20261229/'
P = BASE+'residual_hcsn_replay_20261229/'
UP = 'tools/hcsn/direct_stem_20261227/upstream/'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def material(new,old):
    table = {
        'CONTINUOUS_SOLUTIONS.npz': new/(C+'CONTINUOUS_SOLUTIONS.npz'),
        'GRID_SCORES.npz': new/(C+'GRID_SCORES.npz'),
        'CONTINUOUS_SEAL.json': new/(C+'CONTINUOUS_SEAL.json'),
        'SCORED_POLICIES.npz': old/(A+'results_rog_v1/results/assess/SCORED_POLICIES.npz'),
        'OLD_PROTOCOL.json': old/(P+'PRE_RUN_PROTOCOL.json'),
        'PRE_RUN.json': DOC/'PRE_RUN.json',
        'balance.py': HERE/'balance.py',
        'ACTOR_EVALUATION.npz': old/(A+'results_rog_v1/results/assess/ACTOR_EVALUATION.npz'),
        'upstream/model.py':old/(UP+'model.py'),
        'upstream/config.py':old/(UP+'config.py')
    }
    for seed in range(291201,291205):
        label = 'final_%d.npz'%seed
        table[label] = old/(A+'results_rog_v1/results/train/'+label)
    control = BASE+'conditional_ndu_control_20261229/'
    for base,names in ((control,['conditional.py']),(A,['policy_residual.py','train.py','assess.py']),(F,['finite_control.py','torch_bridge.py']),(P,['replay.py'])):
        for k in names+['__init__.py']:
            table['policy/'+base[len(BASE):]+k] = old/(base+k)
    return {k:p.read_bytes() for k,p in sorted(table.items())}


def prepare(new,old):
    files = material(new,old)
    science = (HERE/'science.py').read_bytes()
    launcher = (HERE/'launch.py').read_bytes()
    lock = (DOC/'FREEZE.json').read_bytes()
    spec = json.loads(lock)
    if (spec['science_sha256'] != digest(science) or spec['launch_sha256'] != digest(launcher)
            or spec['builder_sha256'] != digest(Path(__file__).read_bytes())
            or spec['files'] != {k:{'bytes':len(v),'sha256':digest(v)} for k,v in files.items()}):
        raise ValueError('changed frozen package')
    files.update({'science.py':science,'FREEZE.json':lock,'policy/__init__.py':b''})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for k,b in sorted(files.items()):
            zi = zipfile.ZipInfo(k,(2026,12,29,0,0,0))
            zi.create_system = 3
            zi.external_attr = 0o100600 << 16
            z.writestr(zi,b,compress_type=zipfile.ZIP_STORED)
    blob = buf.getvalue()
    data = base64.b85encode(blob)
    return launcher+b'\nsys.exit(launch('+repr(data).encode()+b',"'+digest(blob).encode()+b'"))\n'


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('build.py COMPARISON_ROOT ORIGINAL_ROOT > job.py')
    sys.stdout.buffer.write(prepare(*map(Path,sys.argv[1:])))
