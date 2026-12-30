"""Verify aggregate arithmetic. Optional arguments are fresh BENCH and PRESSURE runs."""
from pathlib import Path
import json,statistics,sys
D=Path(__file__).resolve().parent
def read(name):return json.loads((D/name).read_bytes())
def inside(z,x):return z[0]<=x<=z[1]
def match_bench(x):
    y=read('BENCH.json')
    fp=read('../field_matrix/OUTPUT.json')
    limits=read('BOUNDS.json')
    assert x['native']==read('../field_matrix/BUILD.json')
    assert x['reference']==fp['recomputed']
    assert x['counts']==y['counts']
    assert x['counts']['matched']==fp['totals']['lines']*8
    assert x['counts']['sibling_rechecks']==fp['totals']['lines']*6
    assert x['root']=={k:v for k,v in fp['versions']['parent'].items() if k!='raw'}
    def fixed(p):return {k:v for k,v in p.items() if k not in ('cpu_ms','wall_ms','speedup')}
    for tag,interval in limits.items():
        z=x['measurement'][tag]
        assert fixed(z)==fixed(y['measurement'][tag])
        assert z['coordinates']==fp['versions'][tag]['coordinates']
        assert z['old_arcs']+fp['versions'][tag]['arcs']==z['expected_arcs']+x['root']['arcs']
        assert inside(interval['checked_old_targets'],z['old_arcs'])
        assert inside(interval['checked_new_targets'],z['expected_arcs'])
        assert inside(interval['new_contiguous_payload'],z['bytes_compiled'])
        assert inside(interval['directory_pages'],z['directory_pages'])
        assert z['unchanged_rows_referenced']>=interval['min_referenced_unchanged_rows']
        assert z['new_target_bytes']==2*z['expected_arcs']
        assert z['pages']==z['shared_pages']+z['directory_pages']
        assert z['inspected_rows']==z['changed_rows']==interval['changed_rows']
        assert z['new_payload']>=z['new_target_bytes']+z['new_index_bytes']
        for clock in ('cpu_ms','wall_ms'):
            m=z[clock]
            for v in m.values():
                a=v['samples']
                assert len(a)==7 and 0<=min(a)==v['min'] and max(a)==v['max'] and statistics.median(a)==v['median']
            for key,terms in [('new_end_to_end',['construct','verify_write','bind']),('old_end_to_end',['old_patch','old_bind_all'])]:
                assert m[key]['samples']==[round(sum(v),5) for v in zip(*(m[k]['samples'] for k in terms))]
        c=z['cpu_ms']
        assert z['speedup']==round(c['old_end_to_end']['median']/c['new_end_to_end']['median'],3)
def match_pressure(x):
    def normalized(z):
        y=json.loads(json.dumps(z))
        assert y['native']==read('../field_matrix/BUILD.json')
        for kind in ('real','boundary'):
            t=y[kind]
            assert len(t['series'])==t['undo_steps']==t['retained']
            total=sum(sum(item.pop('cpu_ms').values()) for item in t['series'])
            assert abs(total-t.pop('spent_cpu_ms'))<1e-4
        return y
    assert normalized(x)==normalized(read('PRESSURE.json'))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv) not in (1,3):raise ValueError('optional live run pair required')
    match_bench(read('BENCH.json'))
    match_pressure(read('PRESSURE.json'))
    if len(sys.argv)==3:
        match_bench(json.loads(Path(sys.argv[1]).read_bytes()))
        match_pressure(json.loads(Path(sys.argv[2]).read_bytes()))
    assert read('CHECK.json')['native']==read('../field_matrix/BUILD.json')
    assert read('CHECK.json')['finite']['queries']==read('FINITE.json')['ordered_reads']
    assert read('CHECK.json')['finite']['versions']==read('FINITE.json')['transitions']
    assert read('SCALE.json')['bytes']==read('BENCH.json')['root']['bytes']
    print('aggregate checks passed')
