"""Compare the Rust transcript to archived observations and independently re-encode HPTC."""
import json
import sys
import tempfile
import bridge as b
from reference import HERE, canonical, digest, require, reference, calendar

JAVA = HERE.parent / 'android_calendar'
CAL = HERE.parent / 'calendar_eval'


def upstream_vectors():
    # These two constants are from role_profile_and_definition_have_stable_digests in
    # the pinned cell_role.rs. Their inputs differ from the calendar profile.
    def d(i):
        return digest(bytes([i]))
    profile = canonical('cell-capability-profile-v1',1,{
        'role':0, 'observation-schema':d(1), 'output-schema':d(2), 'state-schema':d(3),
        'input-port':d(4), 'output-port':d(5), 'termination-port':d(6),
        'owner-module':'hepta.neuron', 'persistence':1, 'update-mode':0, 'fallback-role':5,
        'objective':d(7), 'resource-budget':d(8), 'evaluation-profile':d(9)})
    definition = canonical('cell-definition-v2',2,{
        'cell':'cell.representation.1', 'generation':1, 'scope':d(10), 'lineage':d(11),
        'role':0, 'capability':profile, 'parameter-bundle':d(12), 'state-schema':d(3),
        'port-abi':d(13), 'owner-module':'hepta.neuron', 'objective':d(14),
        'fallback-role':5, 'evidence-owner':'hepta.learning.eval'})
    require(profile.hex() == '83d1f394b0996fdf07de9d7a1e141f8f1f489b8a0bb58a73ebaa9396c581e5ab')
    require(definition.hex() == '0d16969ec7f6d655496f68bedfdd2bd9c6f71b8dee66001407dff261ac0a829d')


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return 1
    raise AssertionError('alteration accepted')


def check(include_rust):
    upstream_vectors()
    packet, table, trace, reference_record = reference()
    require(reference_record == json.loads((HERE/'REFERENCE.json').read_bytes()))
    require(b.checksum(trace) == b.TRACE)
    rows = calendar.requests(CAL/'LAB_INPUT.json')
    expected = reference_record['expected_trace']
    effects = [(x['request'],x['outcome'],x['visible_ids']) for x in expected[:11]]
    archived = json.loads((CAL/'LAB_RECEIPTS.json').read_bytes(),object_pairs_hook=b.unique)
    require(set(archived) == {'desktop','pocket4'})
    for name, record in archived.items():
        require(record['authority']=='DENY_ALL' and record['executed'] is False
                and record['external_actions']==0 and record['undo_count']==6)
        require(effects == [(x['index'],x['outcome'],x['visible_ids']) for x in record['observations']])
    for name in ('ANDROID_LAB.json', 'JVM_LAB.json'):
        raw = (JAVA/name).read_bytes()
        calendar.verify(rows,raw)
        record = json.loads(raw)
        require(effects == [(x['index'],x['outcome'],x['visible_ids']) for x in record['observations']])
        require([x['after'] for x in expected] ==
                [x['state_sha256'] for x in record['observations']] + record['restored_sha256'])
    require(len(set(w for row in expected for w in row['witnesses']))==68)
    require(all(a['after']==z['before'] for a,z in zip(expected,expected[1:])))
    require(expected[0]['before']==expected[-1]['after'] and expected[-1]['visible_ids']==[])
    require([x['request'] for x in expected if x['reverse']] == [10,8,7,4,3,1])
    trace_mutations = 0
    for row in trace.splitlines(keepends=True):
        for j in range(17):
            fields = row.split()
            fields[j] = b'bad'
            trace_mutations += reject(b.summary, trace.replace(row,b' '.join(fields)+b'\n'))
    pins = {p.name:b.checksum(p.read_bytes()) for p in
            [HERE/n for n in ('bridge.py','reference.py','main.rs','state.rs','cells.rs')] +
            [JAVA/n for n in ('CalendarTrial.java','export.py','ANDROID_LAB.json','JVM_LAB.json')] +
            [CAL/'LAB_INPUT.json',CAL/'LAB_RECEIPTS.json']}
    result = dict(schema='hepta.organ-bridge.check.v1',source_pins=pins,
                  checked_rust=include_rust,authority='DENY_ALL',executed=False,external_actions=0,
                  input_count=11, java_snapshot_comparisons=34, linux_effect_comparisons=22,
                  hptc_golden_vectors=2, independent_expected_trace_sha256=b.checksum(trace),
                  distinct_expected_typed_receipts=68, trace_mutations_rejected=trace_mutations,
                  hia_native_calls=reference_record['hia_calls'], hia_table_sha256=b.checksum(table),
                  wire_sha256=b.checksum(packet))
    if include_rust:
        result['rust_match'] = b.verify(HERE/'RUST.json')['status']
        source = json.loads((HERE/'RUST.json').read_bytes(),object_pairs_hook=b.unique)
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            path = b.Path(directory)/'mutated.json'
            changes = {'executed':0,'authority':'external','positive_forwards':68,
                       'final_chain':'0'*64,'typed_receipts':67,'external_actions':1}
            count = 0
            for key,value in changes.items():
                path.write_text(json.dumps({**source,key:value}))
                count += reject(b.verify,path)
            result['altered_rust_receipts_rejected']=count
    return result


if __name__ == '__main__':
    require(sys.argv[1:] in ([],['--reference-only']))
    print(json.dumps(check(len(sys.argv)==1),sort_keys=True,indent=2))
