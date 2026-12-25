"""Evaluate every frozen candidate on original development own-law worlds."""
from collections import defaultdict
from fractions import Fraction as F
import argparse
import gzip
import resource
import time
import traceback
import numpy as np
import common as c
import root_eval as re


def main(expected):
    wall, cpu = time.monotonic(), time.process_time()
    raw = (c.HERE/'EVAL_PROTOCOL.json').read_bytes()
    assert c.pin(raw)['sha256'] == expected
    ep = c.load(c.HERE/'EVAL_PROTOCOL.json')
    c.bounds(ep['CPU_seconds'], ep['wall_seconds'])
    for name, identity in ep['inputs'].items():
        c.check(c.HERE/name, identity)
    p = c.load(c.HERE/'PROTOCOL.json')
    for name, identity in p['source_files'].items():
        c.check(c.HERE/name, identity)
    index = c.load(c.HERE/'INPUT_MANIFEST.json')
    assert c.pin((c.HERE/'INPUT_MANIFEST.json').read_bytes()) == p['input_manifest']
    mc, core, graph, interface = c.source_modules(p)
    fit = c.load(c.HERE/'fit_v1/RESULT.json')
    candidates = fit['candidates']
    assert len(candidates) == 48 and fit['completed']
    actions = {name: gzip.decompress((c.HERE/'fit_v1'/name/'ACTIONS.u8.gz').read_bytes())
               for name in candidates}
    actions['parent'] = gzip.decompress((c.HERE/'fit_v1/PARENT_ACTIONS.u8.gz').read_bytes())
    assert all(len(x) == p['states'] for x in actions.values())
    out = c.HERE/'own_eval_v1'
    c.save(out/'START.json', dict(eval_protocol_sha256=expected, status='STARTED'))
    reader, counts, rows = None, defaultdict(int), {name: [] for name in actions}
    result = dict(schema='hepta.root-policy-edit.own-evaluation.v1', completed=False,
                  eval_protocol_sha256=expected, fit_protocol_sha256=c.pin(
                      (c.HERE/'PROTOCOL.json').read_bytes())['sha256'],
                  model_forward_rows=0, BP_steps=0, new_worlds=0,
                  independent_law_used=False, production_adoption=False)
    try:
        reader = mc.Reader(p['archive_path'], index)
        offset, local_reads = 0, []
        for wi, case in enumerate(index['cases']):
            reader.clear_world_cache()
            n = case['states']
            world, rawlaw = reader.json(case['world']), reader.json(case['own_graph'])
            assert world['root'] == 0 and len(world['states']) == n
            law = core.parse_law(rawlaw, world['states'], world['masks'])
            law = graph.posterior_canonical(law, [F(x) for x in rawlaw['posterior']])
            old = list(map(F, reader.json(case['own_values'])['values_exact']))
            pmf = reader.json(case['own_pmf'])
            base = actions['parent'][offset:offset+n]
            assert base == reader.raw(case['parent_actions'])
            assert old[0] == F(pmf['mean']['exact'])
            qitem, litem = case['local']['q'], case['local']['legal']
            qstored = np.frombuffer(c.check(qitem['path'], qitem), dtype='<f8').reshape(n, 6)
            legal = np.frombuffer(c.check(litem['path'], litem), dtype='u1').reshape(n, 6)
            local_reads.extend([qitem['path'], litem['path']])
            assert np.array_equal(legal, np.asarray(world['masks'], dtype='u1'))
            qchecked = np.zeros((n, 6), dtype='<f8')
            for i in range(n):
                for a in range(6):
                    if not legal[i, a]:
                        continue
                    q = re.q_value(law, old, i, a, core.bounded)
                    qchecked[i, a] = float(q)
                    if a == base[i]:
                        assert q == old[i], 'parent Bellman identity'
                    counts['all_state_legal_Q_checks'] += 1
            assert np.array_equal(qchecked.view('u8'), qstored.view('u8')), case['name']
            counts['validated_worlds'] += 1
            cache, case_rows = {}, {}
            for name in ['parent']+sorted(candidates):
                policy = actions[name][offset:offset+n]
                counts['requested_policy_evaluations'] += 1
                if policy in cache:
                    row = cache[policy].copy()
                    counts['identical_complete_policy_reuses'] += 1
                else:
                    row = re.evaluate(law, policy, base, old, counts, core.bounded)
                    cache[policy] = row.copy()
                if name == 'parent':
                    assert F(row['gain']) == 0
                    base_calls = sum(map(F, pmf['occupancy_exact']), F(0))
                    assert F(row['calls']) == base_calls
                row['calls_delta'] = str(F(row['calls'])-base_calls)
                case_rows[name] = row
                rows[name].append(row)
            c.save(out/'worlds'/(case['name']+'.json.gz'), dict(
                case_id=case['case_id'], split=case['split'], rows=case_rows))
            offset += n
            if (wi+1) % 20 == 0:
                print('completed own development worlds', wi+1, flush=True)
        assert offset == p['states'] and len(index['cases']) == 177
        reader.assert_stable()
        c.save(out/'READ_INPUTS.json', dict(archive=sorted(reader.read_files),
                                          local=sorted(set(local_reads))))
        summarize(result, candidates, rows)
        result['completed'] = True
    except BaseException as exc:
        result['error'] = repr(exc)
        result['traceback'] = traceback.format_exc()
        raise
    finally:
        if reader:
            reader.close()
        result.update(counts=dict(counts), core_counts=dict(core.COUNTS),
                      CPU_seconds=time.process_time()-cpu,
                      wall_seconds=time.monotonic()-wall,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(out/'RESULT.json', result)


def summarize(result, candidates, rows):
    gains = {name: [F(row['gain']) for row in values] for name, values in rows.items()}
    norms = {name: F(meta['actual_delta_l2_squared_exact']) for name, meta in candidates.items()}
    norms['parent'] = F(0)
    summaries = {}
    for name, values in rows.items():
        mean_fields = ('gain', 'calls_delta', 'terminal_advantage',
                       'continuation_advantage', 'terminal_first', 'continuation_first', 'first_mass')
        summary = {key: re.record_mean([F(row[key]) for row in values]) for key in mean_fields}
        summary.update(positive_roots=sum(x > 0 for x in gains[name]),
                       negative_roots=sum(x < 0 for x in gains[name]),
                       zero_roots=sum(x == 0 for x in gains[name]))
        for key in ('reachable_states', 'reachable_changed_states',
                    'reachable_negative_advantage_states',
                    'reachable_negative_conditional_states', 'first_divergence_states'):
            summary[key] = sum(row[key] for row in values)
        summaries[name] = summary
    groups = sorted({meta['group'] for meta in candidates.values()})
    selection = {}
    for group in groups:
        ids = ['parent']+[name for name, meta in candidates.items() if meta['group'] == group]
        selection[group] = re.select(ids, gains, norms)
    primary = selection['anchor_occupancy']
    result.update(candidates=summaries, group_selection=selection,
                  primary_development_progress=primary['candidate'] != 'parent' and
                  primary['status'] != 'UNKNOWN' and
                  re.mean_interval(gains[primary['candidate']])[0] > 0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--eval-protocol-sha256', required=True)
    main(parser.parse_args().eval_protocol_sha256)
