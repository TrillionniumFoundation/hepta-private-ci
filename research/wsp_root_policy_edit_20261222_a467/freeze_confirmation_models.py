"""Serialize the five already selected models and two unchanged references."""
import copy
import gzip
import numpy as np
import common as c


def main():
    selected = c.load(c.HERE/'SELECTED.json')
    fit = c.load(c.HERE/'fit_v1/RESULT.json')
    base = c.load(c.HERE/'fit_v1/PARENT_MODEL.json.gz')
    parent = np.frombuffer((c.HERE/'fit_v1/PARENT_THETA147.f64le').read_bytes(), dtype='<f8').reshape(3, 49)
    names = sorted({x['candidate'] for x in selected['selections'].values()})
    records = {}
    for name in ['e6']+names:
        model = copy.deepcopy(base)
        if name != 'e6':
            theta = np.frombuffer(c.check(c.HERE/'fit_v1'/name/'THETA147.f64le',
                                          fit['candidates'][name]['theta']), dtype='<f8').reshape(3, 49)
            model['network']['w2'][:3] = theta[:, :48].tolist()
            model['network']['b2'][:3] = theta[:, 48].tolist()
            assert {k: v for k, v in model.items() if k != 'network'} == {k: v for k, v in base.items() if k != 'network'}
            for key in ('w1', 'b1'):
                assert model['network'][key] == base['network'][key]
            assert model['network']['w2'][3] == base['network']['w2'][3]
            assert model['network']['b2'][3] == base['network']['b2'][3]
        raw = gzip.compress(c.encoded(model), mtime=0)
        path = c.HERE/'confirmation_models'/(name+'.json.gz')
        identity = c.save(path, raw)
        records[name] = dict(file=str(path.relative_to(c.HERE)), **identity,
                             role='parent' if name == 'e6' else fit['candidates'][name]['group'])
    recovered = c.load(c.HERE.parent/'generator_recovery/R3_RECOVERY_RECEIPT.json')
    raw = c.check(recovered['path'], recovered)
    identity = c.save(c.HERE/'confirmation_models/r3.json.gz', raw)
    records['r3'] = dict(file='confirmation_models/r3.json.gz', **identity,
                         role='historical reference; different analytic-core checkpoint')
    family = dict(schema='hepta.root-policy-edit.confirmation-model-family.v1', models=records,
                  selection=c.pin((c.HERE/'SELECTED.json').read_bytes()),
                  new_worlds_seen=0, entropy_calls=0, candidate_reselection_allowed=False,
                  same_147_support_except_unchanged_references=True,
                  production_adoption=False,
                  analytic_references=['C_own expected-utility DP on learned law, evaluated on both laws',
                                       'C_independent per-law oracle expected-utility bound; privileged reference'])
    c.save(c.HERE/'CONFIRMATION_MODELS.json', family)
    print(dict(models=len(records), compressed_bytes=sum(v['bytes'] for v in records.values()), new_worlds=0))


if __name__ == '__main__':
    main()
