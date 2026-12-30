"""Check stored evidence, and optionally verify non-timing output from a fresh pair of runs."""
from pathlib import Path
import statistics,json,hashlib,sys
D=Path(__file__).resolve().parent
def read(name):return json.loads((D/name).read_bytes())
def check(x,n):
    for metric in ('wall','cpu'):
        row=x[metric]
        seq=row['samples']
        assert len(seq)==n and min(seq)==row['min'] and max(seq)==row['max']
        assert statistics.median(seq)==row['median'] and min(seq)>0
def audit(main,cache):
    m=read('BUILD.json')
    assert hashlib.sha256((D/'pages.hepta').read_bytes()).hexdigest()==m['source']
    assert read('CHECK.json')['build']==main['build']==cache['paged']==m
    assert main['control']==cache['control']==read('../field_matrix/BUILD.json')
    assert main['control']['compiler']==main['build']['compiler']
    ref=read('../field_rows/BENCH.json')
    assert ref['reference']==main['reference']
    assert main['counts']['after_undo']==ref['counts']['sibling_rechecks']
    for key in ('matched','members','nonempty_plan'):assert main['counts'][key]==ref['counts'][key]
    assert main['sample_prefix']==4096
    total=sum(ref['root']['bytes'])
    for tag,row in main['cases'].items():
        shared=cache['worlds'][tag]
        assert len(row['shard_sizes'])==4 and row['shard_sizes']==shared['shared_segments']
        assert row['contiguous_graph_bytes']==shared['contiguous_payload']
        assert shared['reads_per_arm']==436
        assert row['borrowed_base_bytes']==total
        if tag=='parent':
            assert row['live_override_count']==0 and row['shard_sizes']==[14]*4
        else:
            old=ref['measurement'][tag]
            d=row['changes']
            for attr in ('changed_rows','old_arcs','expected_arcs'):assert d[attr]==old[attr]
            assert row['live_override_count']==d['override_count']==old['changed_rows']
            assert d['directory_bytes']==8*(d['override_count']+4)
            assert d['borrowed_patch_bytes']==sum(row['shard_sizes'])==d['directory_bytes']+24+2*d['expected_arcs']
            assert row['contiguous_graph_bytes']==old['bytes_compiled']
        for kind in ('contiguous','shards'):
            check(row['bind_us'][kind],101)
            check(row['lookup_us'][kind],7)
            for test in ('first_us','additional_us'):check(shared[test][kind],101)
            if tag!='parent':
                measurements=row['edit_ms'][kind]
                for field in measurements.values():check(field,7)
                for clock in ('cpu','wall'):
                    for i,x in enumerate(measurements['edit_and_bind'][clock]['samples']):
                        assert abs(x-sum(measurements[q][clock]['samples'][i] for q in
                            ('propose','verify_and_write','bind')))<1e-5
    assert len(main['sequence'])==10
    for j,h in enumerate(main['sequence']):
        assert h['generation']==j+1
        assert h['override_count']==(1693,0)[j%2]
        assert h['borrowed_patch_bytes']==(40490,56)[j%2]
        assert h['cpu_ms']>0 and h['wall_ms']>0
def invariant(obj):
    if isinstance(obj,list):return list(map(invariant,obj))
    if isinstance(obj,dict):return {key:invariant(v) for key,v in obj.items() if key not in
         ('cpu','wall','cpu_ms','wall_ms')}
    return obj
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv) not in (1,3):raise ValueError('expected optional results and cache')
    stored=[read('RESULTS.json'),read('CACHE.json')]
    audit(*stored)
    if len(sys.argv)==3:
        now=[json.loads(Path(n).read_bytes()) for n in sys.argv[1:]]
        audit(*now)
        assert invariant(stored)==invariant(now)
    print('aggregate arithmetic and pins passed')
