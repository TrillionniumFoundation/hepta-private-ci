"""Freeze evaluation-only strengthening before any new root result is read."""
import common as c


def main():
    assert not (c.HERE/'own_eval_v1').exists(), 'must freeze before root evaluation'
    fit = c.load(c.HERE/'fit_v1/RESULT.json')
    assert fit['completed'] and len(fit['candidates']) == 48
    inputs = {}
    names = ['PROTOCOL.json', 'INPUT_MANIFEST.json', 'EVAL_METHOD.zh.md',
             'root_eval.py', 'evaluate_own.py', 'freeze_eval.py',
             'BELIEF_PRODUCER_CHECK.json', 'fit_v1/RESULT.json',
             'fit_v1/PARENT_ACTIONS.u8.gz', 'fit_v1/PARENT_THETA147.f64le',
             'fit_v1/PARENT_MODEL.json.gz']
    for name, meta in fit['candidates'].items():
        base = 'fit_v1/'+name+'/'
        c.check(c.HERE/(base+'ACTIONS.u8.gz'), meta['actions'])
        c.check(c.HERE/(base+'THETA147.f64le'), meta['theta'])
        assert c.load(c.HERE/(base+'RESULT.json')) == meta
        names.extend(base+leaf for leaf in ('ACTIONS.u8.gz', 'THETA147.f64le', 'RESULT.json'))
    for name in names:
        inputs[name] = c.pin((c.HERE/name).read_bytes())
    protocol = dict(schema='hepta.root-policy-edit.exact-development-evaluation.v1',
                    revision='all candidates exact root DP; no float screening',
                    candidates=48, original_development_worlds=177,
                    CPU_seconds=600, wall_seconds=1200, memory_bytes=2*1024**3,
                    new_worlds=0, independent_law_used=False,
                    production_adoption=False, inputs=inputs,
                    frozen_before_new_candidate_root_evaluation=True)
    print(c.save(c.HERE/'EVAL_PROTOCOL.json', protocol))


if __name__ == '__main__':
    main()
