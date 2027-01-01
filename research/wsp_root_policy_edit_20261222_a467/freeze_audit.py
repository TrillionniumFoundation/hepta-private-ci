"""Retain own-only selections, then whitelist development-only audit inputs."""
import common as c


def main():
    assert not (c.HERE/'audit_v1').exists()
    p = c.load(c.HERE/'PROTOCOL.json')
    result = c.load(c.HERE/'own_eval_v1/RESULT.json')
    assert result['completed'] and result['primary_development_progress']
    selection = dict(schema='hepta.root-policy-edit.frozen-selection.v1',
                     criterion='own development177 exact mean utility; E6 always available',
                     selections=result['group_selection'],
                     source=c.pin((c.HERE/'own_eval_v1/RESULT.json').read_bytes()),
                     independent_numbers_used=False, candidate_reselection_allowed=False)
    c.save(c.HERE/'SELECTED.json', selection)
    prior = c.load(p['prior_root']+'/margin_repair/INPUT_MANIFEST.json')
    cases, files = [], {}
    wanted = [x['case_id'] for x in c.load(c.HERE/'INPUT_MANIFEST.json')['cases']]
    for item in prior['cases']:
        if item['case_id'] not in wanted:
            continue
        assert item['fit'] and item['group'] == 'development177'
        baselines = {}
        keys = [item['full_world'], item['teacher_graph'], item['world']]
        for name in ('e6', 'r3'):
            original = item['baselines'][name]
            baselines[name] = {key: original[key] for key in ('actions', 'canonical', 'pmf')}
            keys += [original['actions']]+list(original['canonical'].values())+list(original['pmf'].values())
        cases.append(dict(case_id=item['case_id'], name=item['output_name'],
                          states=item['states'], split=item['split'],
                          world=item['full_world'], own_graph=item['teacher_graph'],
                          public_world=item['world'], baselines=baselines))
        for key in keys:
            files[key] = prior['files'][key]
    assert [x['case_id'] for x in cases] == wanted and len(cases) == 177
    c.save(c.HERE/'AUDIT_INPUT_MANIFEST.json', dict(schema='hepta.development-audit-inputs.v1',
        archive=prior['archive'], cases=cases, files=files))
    names = ['PROTOCOL.json', 'EVAL_PROTOCOL.json', 'INPUT_MANIFEST.json',
             'SELECTED.json', 'AUDIT_INPUT_MANIFEST.json', 'AUDIT_METHOD.zh.md',
             'audit.py', 'audit_summary.py', 'freeze_audit.py', 'root_eval.py',
             'own_eval_v1/RESULT.json']
    names += ['own_eval_v1/worlds/'+case['name']+'.json.gz' for case in cases]
    c.save(c.HERE/'AUDIT_PROTOCOL.json', dict(schema='hepta.root-policy-edit.audit.v1',
        inputs={name: c.pin((c.HERE/name).read_bytes()) for name in names},
        laws=['learned', 'independent'], worlds=177, new_worlds=0,
        CPU_seconds=600, wall_seconds=1200, memory_bytes=2*1024**3,
        candidate_reselection_allowed=False, production_adoption=False))
    print(c.pin((c.HERE/'AUDIT_PROTOCOL.json').read_bytes()))


if __name__ == '__main__':
    main()
