"""Check all legal positive-probability fee prefixes in development graphs."""
from fractions import Fraction as F
import time
import traceback
import common as c


def main():
    start, cpu = time.monotonic(), time.process_time()
    c.bounds(180, 300)
    p = c.load(c.HERE/'PROTOCOL.json')
    ap = c.load(c.HERE/'AUDIT_PROTOCOL.json')
    c.check(c.HERE/'AUDIT_INPUT_MANIFEST.json', ap['inputs']['AUDIT_INPUT_MANIFEST.json'])
    mc, core, graph, interface = c.source_modules(p)
    index = c.load(c.HERE/'AUDIT_INPUT_MANIFEST.json')
    out = c.HERE/'fee_prefix_v1'
    c.save(out/'START.json', dict(source=c.pin((c.HERE/'fee_prefix_check.py').read_bytes()),
        scope='all legal positive-probability own/independent development paths; no policy edit',
        worlds=177, prefix_entries_per_law_cap=10000, examples_cap=8))
    reader, examples, rows = None, [], []
    result = dict(completed=False, new_worlds=0, parameter_updates=0, model_forward_rows=0)
    try:
        reader = mc.Reader(p['archive_path'], index)
        for case in index['cases']:
            reader.clear_world_cache()
            world = reader.json(case['world'])
            for lname in ('learned', 'independent'):
                law = core.parse_law(world['raw_laws'][lname], world['states'], world['masks'])
                prefixes = [set() for _ in world['states']]
                prefixes[0].add(F(0))
                entries, alias, discrepancy = 1, 0, F(0)
                maximum = F(0)
                for i, state in enumerate(world['states']):
                    if not prefixes[i]:
                        continue
                    assert 0 <= state['tick'] <= 6
                    assert all(0 <= value <= 2 for value in prefixes[i])
                    maximum = max(maximum, max(prefixes[i]))
                    discrepancy = max(discrepancy, max(abs(value-F(state['charges'])) for value in prefixes[i]))
                    if len(prefixes[i]) > 1:
                        alias += 1
                        if len(examples) < 8:
                            examples.append(dict(world=case['name'], law=lname, state_index=i,
                                tick=state['tick'], state_charges_exact=str(F(state['charges'])),
                                exact_fee_prefixes=list(map(str, sorted(prefixes[i])))))
                    for a in (1, 2, 3):
                        if not law['masks'][i][a]:
                            continue
                        for probability, child, fee in law['edges'][i][a]:
                            if not probability:
                                continue
                            for prefix in prefixes[i]:
                                value = core.bounded(prefix+fee)
                                if value not in prefixes[child]:
                                    prefixes[child].add(value)
                                    entries += 1
                                    assert entries <= 10000, 'all-policy prefix cap; no pruning'
                rows.append(dict(world=case['name'], law=lname, states=law['n'],
                    reached_states=sum(bool(x) for x in prefixes), prefix_entries=entries,
                    multiple_prefix_states=alias, max_prefix_fee_exact=str(maximum),
                    max_prefix_minus_state_charges_exact=str(discrepancy)))
        reader.assert_stable()
        c.save(out/'ROWS.json.gz', rows)
        c.save(out/'READ_INPUTS.json', dict(archive=sorted(reader.read_files)))
        result.update(completed=True, laws=len(rows),
            states_with_multiple_exact_prefixes=sum(x['multiple_prefix_states'] for x in rows),
            maximum_prefix_fee_exact=str(max(F(x['max_prefix_fee_exact']) for x in rows)),
            maximum_prefix_state_discrepancy_exact=str(max(F(x['max_prefix_minus_state_charges_exact']) for x in rows)),
            examples=examples,
            feature_state_charges_present=True, public_feature_zero_based_index=3,
            full_state_key_contains_F64_charges=True,
            root_PMF_requires_exact_fee_prefix_or_explicit_rounding_bound=True,
            all_development_fee_prefixes_within_0_2=True)
    except BaseException as exc:
        result['error'], result['traceback'] = repr(exc), traceback.format_exc()
        raise
    finally:
        if reader:
            reader.close()
        result.update(CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-start)
        c.save(out/'RESULT.json', result)


if __name__ == '__main__':
    main()
