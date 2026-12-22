"""Freeze a restricted development177 input view without copying data."""
from pathlib import Path
import argparse
import json
import common as c


def main(prior):
    prior = prior.resolve()
    manifest = c.load(prior / 'margin_repair/INPUT_MANIFEST.json')
    bp = c.load(prior / 'e6_improvement_v1/data/BP_INPUT_MANIFEST.json')
    byname = {x['world']: x for x in bp['cases']}
    cases, keys = [], {'v3/inputs/e6.json.gz'}
    for original in manifest['cases']:
        if not original['fit']:
            continue
        assert original['group'] == 'development177'
        name, n = original['output_name'], original['states']
        entry = dict(name=name, states=n, group=original['group'], split=original['split'],
                     case_id=original['case_id'], hidden=original['hidden'],
                     world=original['world'], own_graph=original['teacher_graph'],
                     parent_actions=original['baselines']['e6']['actions'],
                     own_values=original['baselines']['e6']['canonical']['learned'],
                     own_pmf=original['baselines']['e6']['pmf']['learned'], local={})
        keys.update(entry[k] for k in ('hidden','world','own_graph','parent_actions','own_values','own_pmf'))
        for role, filename, dtype, shape in [
            ('q', 'Q6_LEARNED.f64le', '<f8', [n,6]),
            ('out', 'E6_OUT4.f64le', '<f8', [n,4]),
            ('legal', 'LEGAL.u8', 'u1', [n,6]),
            ('occupancy', 'E6_OCCUPANCY_LEARNED.f64le', '<f8', [n])]:
            identity = byname[name]['files'][filename]
            path = prior / 'e6_improvement_v1/data' / identity['name']
            c.check(path, identity)
            entry['local'][role] = dict(path=str(path), dtype=dtype, shape=shape,
                                       **{k: identity[k] for k in ('bytes','sha256')})
        cases.append(entry)
    assert len(cases) == 177 and sum(x['states'] for x in cases) == 76984
    restricted = dict(schema='hepta.root-policy-development-own-only.v1',
                      archive=manifest['archive'], model='v3/inputs/e6.json.gz',
                      cases=cases, files={k: manifest['files'][k] for k in sorted(keys)})
    c.save(c.HERE / 'INPUT_MANIFEST.json', restricted)
    paths = [prior/'margin_repair/margin_common.py', prior/'src/pinned_io.py',
             prior/'src/bounded_arithmetic.py']
    paths += sorted((prior/'margin_repair/pinned_source').glob('*.py'))
    paths += sorted((prior/'margin_repair/pinned_source/pinned').glob('*.py'))
    p = dict(schema='hepta.root-policy-edit.development.v1',
             prior_root=str(prior), archive_path=str(prior/'materialized/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip'),
             input_manifest=c.pin((c.HERE/'INPUT_MANIFEST.json').read_bytes()),
             dependency_sources={str(p):c.pin(p.read_bytes()) for p in paths},
             source_files={str(p.relative_to(c.HERE)):c.pin(p.read_bytes()) for p in sorted(c.HERE.glob('*.py'))},
             method=c.pin((c.HERE/'METHOD.zh.md').read_bytes()),
             states=76984, worlds=177, law='own/learned only for construction and selection',
             forbidden_inputs=['independent numerical arrays','historical confirmation cohorts','Pocket4 future226'],
             targets=['anchor','absolute'], weights=['occupancy','uniform'], ridges=[1e-4,1e-2],
             alphas=[0.25,0.5,1.0], radius=0.6290078693833516,
             adam=dict(learning_rates=[1e-3,1e-2],ridges=[1e-4,1e-2],batch=256,steps=5000,
                       checkpoints=[1000,5000],seed=20261222),
             primary='anchor_occupancy', baseline_always_available=True,
             production_adoption=False, fresh_worlds_before_root_review=0,
             fit_CPU_seconds=600,fit_wall_seconds=1200,memory_bytes=2*1024**3,
             new_output_bytes=32*1024**2,threads=1)
    c.save(c.HERE/'PROTOCOL.json',p)
    print(json.dumps(c.pin((c.HERE/'PROTOCOL.json').read_bytes())))


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--prior-root',type=Path,required=True)
    main(parser.parse_args().prior_root)
