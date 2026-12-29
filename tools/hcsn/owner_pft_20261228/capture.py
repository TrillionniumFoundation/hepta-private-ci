"""Local physical checkpoint pass. Read-only except for the requested numeric report."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from field import SIZES, NATIVE, need, digest, read, solve, layouts, parent

HERE = Path(__file__).resolve().parent


def capture(repo, models, supplement, patches):
    h = repo/'tools/hcsn/standalone_20261228/hcsn.py'
    read(h, '796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c')
    module = importlib.util.spec_from_file_location('frozen_standalone', h)
    stem = importlib.util.module_from_spec(module)
    module.loader.exec_module(stem)
    fact = json.loads(read(repo/'research/hcsn_owner_tick_20261228/native.json', NATIVE))
    read(repo/'tools/hcsn/owner_tick_20261228/edit.hepta', fact['build']['source_sha256'])
    profiles = []
    for rec in fact['results']:
        size = rec['size']
        model = stem.Model(models, supplement, size, 'first')
        d = SIZES[size]
        need(d == model.width, 'width')
        cases = rec['rows']
        need([r['successes'] for r in cases] == list(range(5)), 'variants')
        proposals = [read(patches/f'{size}.s{j}.f32', r['patch']) for j, r in enumerate(cases)]
        base, held = sha256(), sha256()
        child = []
        actual = b''
        total = 0
        positions = []
        for name in model.tensors:
            raw = memoryview(model.tensor(name)).cast('B')
            count = {'heads.PRED.weight': d*4, 'heads.PRED.bias': 4}.get(name, 0)
            if count:
                positions.append(total)
                if not child:
                    child = [base.copy() for _ in cases]
                actual += bytes(raw[:count])
            if child:
                for result, proposal in zip(child, proposals):
                    if count:
                        result.update(proposal[:count] if name.endswith('weight') else proposal[-4:])
                    result.update(raw[count:])
            held.update(raw[count:])
            base.update(raw)
            total += len(raw)
        need(model.modified == {'blocks.0.drive.weight'} and len(model.used) == rec['tensors'], 'tensor read')
        need(actual == parent(d) and base.hexdigest() == rec['base'], 'frozen parent mismatch')
        for j,(proposal, result, row) in enumerate(zip(proposals, child, cases)):
            expected, _ = solve(actual, j)
            changed = sum(actual[k:k+4]!=proposal[k:k+4] for k in range(0, len(actual), 4))
            need(expected == proposal and changed == row['changed'], 'PRED local equation')
            need(result.hexdigest() == row['weight_sha256'], 'full child digest')
        profile = dict(size=size, elements=total//4, base=base.hexdigest(), prior=digest(actual),
                       held=held.hexdigest(), protected_bytes=total-len(actual), tensors=len(model.used),
                       model_manifest=stem.PINS[size][0], drive_manifest=stem.PINS[size][1])
        need(positions == [part['offset'] for part in layouts(profile)], 'disjoint regions')
        profiles.append(profile)
    need([p['size'] for p in profiles] == list(SIZES), 'all sizes')
    return dict(source=NATIVE, profiles=profiles)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('repo', 'models', 'supplement', 'patches'):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    print(json.dumps(capture(a.repo, a.models, a.supplement, a.patches), indent=2))
