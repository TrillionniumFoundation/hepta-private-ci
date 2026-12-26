"""No source archive required. Optionally verify the actual patches against both parents."""
from pathlib import Path
import json,sys,hashlib,base64
if not __debug__:raise RuntimeError('assertions required')
D=Path(__file__).resolve().parent
def read(name):return json.loads((D/(name+'.json')).read_bytes())
plain=read('plain')
assert plain['rows']=={'long':171,'training':191,'unique':216,'rows':831}
for name,n in [('parent',39),('candidate',59)]:
    rec=plain['results'][name]
    assert rec['results']['joint']['original']['clean']==n
    assert not rec['wrong_roundoff'] and not rec['legacy']['changed']
rank=read('rank')
assert rank['rank']==91 and rank['min_dimension']==273 and rank['residual']==140
assert rank['methods']['40']['observed']==169
for name,out,n in [('packed','replay',280),('purge','purge_replay',160)]:
    b=read(name)
    res=read(out)
    assert b['columns'][0]==512 and len(set(b['columns']))==len(b['columns'])==40
    for m in ('original','joint'):
        assert res[m]==b['controls']['selected40'][m] and res[m]['clean']==n
    assert res['cube']['differences']==0 and res['cube']['exhaustive']==2**21
    for key,v in b['trials'].items():
        assert v['legacy']['changed']==0 and v['distribution']['changed_scalars']==480
        assert v['proof']['minimum']>0 and v['proof']['checked']==3660
        assert v['domain_bound']<.25 and v['max_units']<.5 and v['unrecovered']==0
        assert v['probes'][-1]['mismatch']==0
        for measure in v['relative']:
            assert measure['changed']==0 and measure['original']==res['original']
        if key.endswith('_model'):
            assert len(base64.b64decode(v['changed_rows'],validate=True))==1920
            if len(sys.argv)>1:
                from replay import restore
                op,w,source=restore(sys.argv[1],key.split('_')[0],v)
                for k,x in [('device',op),('rows',w)]:
                    assert hashlib.sha256(x.astype('<i8').tobytes()).hexdigest()==res[k+'_sha256']
p=read('panels')
assert [r['score_dimension'] for r in p]==[273,210,174,153,144,141,135]
assert all(r['score_dimension']==r['test_dimension']==3*r['rank'] for r in p)
assert [p[-1][k] for k in ('win','loss','tie','range_leave_one_eval_task')]==[7,7,26,[-5,16]]
assert sum(p[-1]['delta'])==6 and min(p[-1]['delta'])==-10 and max(p[-1]['delta'])==11
q=read('purge')
assert [r['train']for r in q['trail']]==[191,150,136,124,120,119,115]
assert q['trail'][-1]['novel']==640 and q['trail'][-1]['deleted']==0
assert all(x['train']-x['deleted']==y['train'] for x,y in zip(q['trail'],q['trail'][1:]))
print('verified dual-task readouts, rank and simulator accounting', 'and four restored checkpoints' if len(sys.argv)>1 else '')
