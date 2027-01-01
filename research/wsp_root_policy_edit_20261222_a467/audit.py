"""Frozen selected-policy audit on both laws of original development177."""
from collections import defaultdict
from fractions import Fraction as F
import argparse
import gzip
import resource
import sys
import time
import traceback
import common as c
import root_eval as re
import audit_summary


def main(expected):
    wall, cpu = time.monotonic(), time.process_time()
    sys.set_int_max_str_digits(200000)
    assert c.pin((c.HERE/'AUDIT_PROTOCOL.json').read_bytes())['sha256'] == expected
    ap = c.load(c.HERE/'AUDIT_PROTOCOL.json')
    c.bounds(ap['CPU_seconds'], ap['wall_seconds'])
    for protocol in (ap, c.load(c.HERE/'EVAL_PROTOCOL.json')):
        for name, identity in protocol['inputs'].items():
            c.check(c.HERE/name, identity)
    p = c.load(c.HERE/'PROTOCOL.json')
    for name, identity in p['source_files'].items():
        c.check(c.HERE/name, identity)
    mc, core, graph, interface = c.source_modules(p)
    index, selection = c.load(c.HERE/'AUDIT_INPUT_MANIFEST.json'), c.load(c.HERE/'SELECTED.json')
    chosen = sorted({x['candidate'] for x in selection['selections'].values()})
    assert len(chosen) == 5 and 'parent' not in chosen
    all_actions = {name: gzip.decompress((c.HERE/'fit_v1'/name/'ACTIONS.u8.gz').read_bytes())
                   for name in chosen}
    out = c.HERE/'audit_v1'
    c.save(out/'START.json', dict(audit_protocol_sha256=expected, status='STARTED'))
    reader, counts, rows = None, defaultdict(int), []
    mixtures = {law: {name: defaultdict(F) for name in ['e6', 'r3']+chosen}
                for law in ap['laws']}
    result = dict(schema='hepta.root-policy-edit.selected-development-audit.v1',
                  completed=False, audit_protocol_sha256=expected,
                  model_forward_rows=0, BP_steps=0, new_worlds=0,
                  candidate_reselection=False, production_adoption=False)
    try:
        reader = mc.Reader(p['archive_path'], index)
        offset = 0
        for wi, case in enumerate(index['cases']):
            reader.clear_world_cache()
            world = reader.json(case['world'])
            public = reader.json(case['public_world'])
            assert {k: world[k] for k in ('public', 'states', 'masks', 'root')} == public
            assert world['raw_laws']['learned'] == reader.json(case['own_graph'])
            n = case['states']
            assert world['root'] == 0 and len(world['states']) == n
            policies = {name: reader.raw(case['baselines'][name]['actions']) for name in ('e6', 'r3')}
            policies.update({name: act[offset:offset+n] for name, act in all_actions.items()})
            assert all(len(x) == n for x in policies.values())
            prior_rows = c.load(c.HERE/'own_eval_v1/worlds'/(case['name']+'.json.gz'))['rows']
            record = dict(case_id=case['case_id'], name=case['name'], split=case['split'], laws={})
            for lname in ap['laws']:
                rawlaw = world['raw_laws'][lname]
                law = core.parse_law(rawlaw, world['states'], world['masks'])
                posterior = [F(x) for x in rawlaw['posterior']]
                canonical = graph.posterior_canonical(law, posterior)
                old = {name: dict(values=list(map(F, reader.json(
                    case['baselines'][name]['canonical'][lname])['values_exact'])),
                    pmf=reader.json(case['baselines'][name]['pmf'][lname])) for name in ('e6', 'r3')}
                cache, record['laws'][lname] = {}, {}
                for name, actions in policies.items():
                    counts['requested_policy_audits'] += 1
                    if actions in cache:
                        values, pmf, diag = cache[actions]
                        counts['identical_policy_reuses'] += 1
                    else:
                        changed = {i for i, (a, b) in enumerate(zip(actions, policies['e6'])) if a != b}
                        values, hit, calls, continuation = core.evaluate_policy(canonical, actions, changed)
                        pmf = graph.complete_pmf(law, posterior, actions, changed)
                        diag = re.evaluate(canonical, actions, policies['e6'], old['e6']['values'],
                                           counts, core.bounded)
                        assert pmf['mean'] == values[0] == F(diag['value'])
                        assert pmf['calls'] == calls[0] == F(diag['calls'])
                        assert pmf['continuation'] == continuation[0]
                        assert hit[0] == sum(pmf['firsthit'].values(), F(0)) == F(diag['first_mass'])
                        cache[actions] = values, pmf, diag
                        counts['complete_canonical_DPs'] += 1
                        counts['complete_binary_PMFs'] += 1
                        counts['complete_vs_reachable_checks'] += 4
                    if name in old:
                        stored = old[name]['pmf']
                        assert values == old[name]['values']
                        assert pmf['mean'] == F(stored['mean']['exact'])
                        assert pmf['cvar95'] == F(stored['cvar95']['exact'])
                        assert pmf['occupancy'] == list(map(F, stored['occupancy_exact']))
                        counts['baseline_artifact_rechecks'] += 1
                    elif lname == 'learned':
                        assert values[0] == F(prior_rows[name]['value'])
                        assert pmf['calls'] == F(prior_rows[name]['calls'])
                        counts['own_prior_root_rechecks'] += 1
                    row = dict(diag, cvar95=str(pmf['cvar95']), fees=str(pmf['fees']),
                               bucket_entries=pmf['bucket_entries'], path_edges=pmf['path_edges'],
                               firsthit={str(i): str(v) for i, v in pmf['firsthit'].items() if v},
                               payoff=[dict(payoff=str(v), mass=str(m))
                                       for v, m in sorted(pmf['payoff'].items())])
                    record['laws'][lname][name] = row
                    for v, mass in pmf['payoff'].items():
                        mixtures[lname][name][v] += mass/F(177)
                counts['validated_laws'] += 1
            c.save(out/'worlds'/(case['name']+'.json.gz'), record)
            rows.append(record)
            offset += n
            if (wi+1) % 20 == 0:
                print('completed paired-law PMF audit worlds', wi+1, flush=True)
        assert offset == p['states'] and len(rows) == 177
        reader.assert_stable()
        c.save(out/'READ_INPUTS.json', dict(archive=sorted(reader.read_files)))
        result.update(audit_summary.summarize(rows, mixtures, selection, out))
        result['completed'] = True
    except BaseException as exc:
        result['error'], result['traceback'] = repr(exc), traceback.format_exc()
        raise
    finally:
        if reader:
            reader.close()
        result.update(counts=dict(counts), core_counts=dict(core.COUNTS),
                      CPU_seconds=time.process_time()-cpu,
                      wall_seconds=time.monotonic()-wall,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(out/'RESULT.json', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--audit-protocol-sha256', required=True)
    main(parser.parse_args().audit_protocol_sha256)
