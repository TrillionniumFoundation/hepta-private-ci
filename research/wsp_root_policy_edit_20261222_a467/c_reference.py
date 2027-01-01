"""Development-only analytic C references, after neural selections are fixed."""
from fractions import Fraction as F
import resource
import time
import traceback
import common as c
import root_eval as re


def main():
    start, cpu = time.monotonic(), time.process_time()
    c.bounds(600, 1200)
    p = c.load(c.HERE/'PROTOCOL.json')
    ap = c.load(c.HERE/'AUDIT_PROTOCOL.json')
    for name, identity in ap['inputs'].items():
        c.check(c.HERE/name, identity)
    mc, core, graph, interface = c.source_modules(p)
    index = c.load(c.HERE/'AUDIT_INPUT_MANIFEST.json')
    out = c.HERE/'c_reference_v1'
    c.save(out/'START.json', dict(source=c.pin((c.HERE/'c_reference.py').read_bytes()),
        frozen_selection=c.pin((c.HERE/'SELECTED.json').read_bytes()),
        new_worlds=0, parameter_updates=0))
    reader, rows = None, []
    result = dict(completed=False, production_adoption=False, new_worlds=0,
        candidate_reselection=False, model_forward_rows=0, parameter_updates=0,
        scope='C_own full canonical own-law expected-utility DP; cross-law fixed policy. C_independent privileged oracle bound, not NDU optimum.')
    try:
        reader = mc.Reader(p['archive_path'], index)
        for case in index['cases']:
            reader.clear_world_cache()
            world = reader.json(case['world'])
            laws, posterior, cactions, opt = {}, {}, {}, {}
            for lname in ('learned', 'independent'):
                raw = world['raw_laws'][lname]
                posterior[lname] = [F(x) for x in raw['posterior']]
                laws[lname] = graph.posterior_canonical(core.parse_law(raw,
                    world['states'], world['masks']), posterior[lname])
                cactions[lname], info = graph.max_dp(laws[lname])
                opt[lname] = F(info['values'][0])
            old = c.load(c.HERE/'audit_v1/worlds'/(case['name']+'.json.gz'))
            record = dict(name=case['name'], split=case['split'], laws={})
            for lname in ('learned', 'independent'):
                policy = cactions['learned']
                values, hit, calls, cont = core.evaluate_policy(laws[lname], policy, set())
                pmf = graph.complete_pmf(laws[lname], posterior[lname], policy, set())
                assert pmf['mean'] == values[0] and pmf['calls'] == calls[0]
                if lname == 'learned':
                    assert values[0] == opt[lname]
                assert all(opt[lname] >= F(x['value']) for x in old['laws'][lname].values())
                record['laws'][lname] = dict(C_own_value=str(values[0]), C_own_calls=str(calls[0]),
                    C_own_CVaR95=str(pmf['cvar95']), per_law_oracle_value=str(opt[lname]),
                    C_own_minus_arm={arm: str(values[0]-F(value['value'])) for arm, value in old['laws'][lname].items()},
                    per_law_oracle_minus_arm={arm: str(opt[lname]-F(value['value'])) for arm, value in old['laws'][lname].items()})
            c.save(out/'worlds'/(case['name']+'.json.gz'), record)
            rows.append(record)
        reader.assert_stable()
        c.save(out/'READ_INPUTS.json', dict(archive=sorted(reader.read_files)))
        result['laws'] = {}
        for lname in ('learned', 'independent'):
            result['laws'][lname] = {}
            for metric in ('C_own_minus_arm', 'per_law_oracle_minus_arm'):
                result['laws'][lname][metric] = {}
                for arm in rows[0]['laws'][lname][metric]:
                    values = [F(row['laws'][lname][metric][arm]) for row in rows]
                    result['laws'][lname][metric][arm] = dict(mean=re.record_mean(values),
                        positive_roots=sum(x > 0 for x in values), negative_roots=sum(x < 0 for x in values),
                        zero_roots=sum(x == 0 for x in values), worst_exact=str(min(values)))
        result.update(completed=True, worlds=len(rows), optimal_DPs=2*len(rows),
                      C_own_cross_law_policy_DPs=2*len(rows), C_own_PMFs=2*len(rows))
    except BaseException as exc:
        result['error'], result['traceback'] = repr(exc), traceback.format_exc()
        raise
    finally:
        if reader:
            reader.close()
        result.update(CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-start,
                      core_counts=dict(core.COUNTS), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(out/'RESULT.json', result)


if __name__ == '__main__':
    main()
