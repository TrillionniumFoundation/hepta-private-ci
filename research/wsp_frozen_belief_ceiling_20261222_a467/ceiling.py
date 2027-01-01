"""Exact development ceiling for any continuation policy with frozen terminals."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import os
import resource
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'neuron_root_policy_r2_20261222_a467'
sys.path.insert(0,str(PRIOR))
import numpy as np
import common as c
import root_eval as re


def pin(p):
    b=Path(p).read_bytes()
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def save(name,value):
    raw=c.encoded(value)
    if name.endswith('.gz'):raw=gzip.compress(raw,mtime=0)
    p=HERE/name
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(p)


def main(expected):
    start,cpu=time.monotonic(),time.process_time()
    assert pin(HERE/'PROTOCOL.json')['sha256']==expected
    proto=c.load(HERE/'PROTOCOL.json')
    for path,identity in proto['inputs'].items():assert pin(path)==identity,path
    c.bounds(240,480)
    sys.set_int_max_str_digits(200000)
    save('run_v1/START.json',{'protocol_sha256':expected,'status':'started'})
    result={'completed':False,'schema':'hepta.frozen-terminal.ceiling.v1',
        'protocol_sha256':expected,'new_worlds':0,'model_forward_rows':0,
        'parameter_edits':0,'gradient_updates':0,'production_adoption':False,
        'scope':'development177, fixed H48 and Belief; arbitrary state-wise continuation scores'}
    counts=defaultdict(int)
    reader=None
    try:
        p=c.load(PRIOR/'PROTOCOL.json')
        mc,core,graph,interface=c.source_modules(p)
        index=c.load(PRIOR/'AUDIT_INPUT_MANIFEST.json')
        inputs={x['name']:x for x in c.load(PRIOR/'INPUT_MANIFEST.json')['cases']}
        reader=mc.Reader(p['archive_path'],index)
        rows=[]
        for case in index['cases']:
            reader.clear_world_cache()
            world=reader.json(case['world'])
            n=case['states']
            local=inputs[case['name']]['local']
            outitem,legalitem=local['out'],local['legal']
            out=np.frombuffer(c.check(outitem['path'],outitem),dtype=outitem['dtype']).reshape(outitem['shape'])
            legal=np.frombuffer(c.check(legalitem['path'],legalitem),dtype=legalitem['dtype']).reshape(legalitem['shape'])
            assert np.array_equal(legal,np.asarray(world['masks'],dtype='u1'))
            parent=reader.raw(case['baselines']['e6']['actions'])
            assert c.acts(out,legal).tobytes()==parent
            scores=c.scores(out)
            terminal_mask=legal.astype(bool).copy()
            terminal_mask[:,1:4]=False
            fixed_best=np.argmax(np.where(terminal_mask,scores,-np.inf),axis=1)
            assert np.all(terminal_mask[np.arange(n),fixed_best])
            allowed=legal.astype(bool).copy()
            allowed[:,[0,4,5]]=False
            allowed[np.arange(n),fixed_best]=True
            assert np.all(allowed[np.arange(n),np.frombuffer(parent,dtype='u1')])
            oldc=c.load(PRIOR/'c_reference_v1/worlds'/(case['name']+'.json.gz'))
            record={'name':case['name'],'split':case['split'],'states':n,'laws':{}}
            for lname in ('learned','independent'):
                raw=world['raw_laws'][lname]
                posterior=list(map(F,raw['posterior']))
                law=graph.posterior_canonical(core.parse_law(raw,world['states'],world['masks']),posterior)
                base=list(map(F,reader.json(case['baselines']['e6']['canonical'][lname])['values_exact']))
                full_policy,full=graph.max_dp(law)
                restricted_policy,restricted=graph.max_dp(dict(law,masks=allowed.tolist()))
                fv,rv=list(map(F,full['values'])),list(map(F,restricted['values']))
                assert fv[0]==F(oldc['laws'][lname]['per_law_oracle_value'])
                assert all(b<=r<=f for b,r,f in zip(base,rv,fv))
                counts['all_state_ceiling_checks']+=n
                counts['full_optimal_DPs']+=1
                counts['restricted_optimal_DPs']+=1
                pmf=graph.complete_pmf(law,posterior,restricted_policy,set())
                assert pmf['mean']==rv[0]
                counts['restricted_PMFs']+=1
                wrong_terminal=sum(law['rewards'][i][int(fixed_best[i])]<max(
                    law['rewards'][i][a] for a in (0,4,5) if legal[i,a]) for i in range(n))
                terminal_only=~np.any(legal[:,1:4],axis=1)
                wrong_terminal_only=sum(bool(terminal_only[i]) and law['rewards'][i][int(fixed_best[i])]<max(
                    law['rewards'][i][a] for a in (0,4,5) if legal[i,a]) for i in range(n))
                gap=fv[0]-base[0]
                unavoidable=fv[0]-rv[0]
                continuation_room=rv[0]-base[0]
                assert gap==unavoidable+continuation_room
                record['laws'][lname]={'base_value':str(base[0]),'full_oracle_value':str(fv[0]),
                    'frozen_terminal_oracle_value':str(rv[0]),'full_gap':str(gap),
                    'unavoidable_frozen_terminal_gap':str(unavoidable),
                    'remaining_continuation_oracle_room':str(continuation_room),
                    'terminal_ranking_suboptimal_states':wrong_terminal,
                    'terminal_only_suboptimal_states':wrong_terminal_only,
                    'restricted_calls':str(pmf['calls']),'restricted_loss_CVaR95':str(pmf['cvar95']),
                    'restricted_policy_sha256':hashlib.sha256(restricted_policy).hexdigest(),
                    'full_policy_sha256':hashlib.sha256(full_policy).hexdigest()}
            save('run_v1/worlds/'+case['name']+'.json.gz',record)
            rows.append(record)
        reader.assert_stable()
        save('run_v1/READ_INPUTS.json',sorted(reader.read_files))
        result['laws']={}
        for law in ('learned','independent'):
            values={k:[F(r['laws'][law][k]) for r in rows] for k in (
                'full_gap','unavoidable_frozen_terminal_gap','remaining_continuation_oracle_room')}
            total=sum(values['full_gap'],F(0))
            item={k:re.record_mean(v) for k,v in values.items()}
            item['frozen_terminal_fraction_of_total_gap']=str(sum(values['unavoidable_frozen_terminal_gap'],F(0))/total) if total else None
            item['positive_unavoidable_roots']=sum(v>0 for v in values['unavoidable_frozen_terminal_gap'])
            item['positive_continuation_room_roots']=sum(v>0 for v in values['remaining_continuation_oracle_room'])
            for k in ('terminal_ranking_suboptimal_states','terminal_only_suboptimal_states'):
                item[k]=sum(r['laws'][law][k] for r in rows)
            result['laws'][law]=item
        result['completed']=True
    except BaseException as exc:
        result['error'],result['traceback']=repr(exc),traceback.format_exc()
        raise
    finally:
        if reader:reader.close()
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-cpu,
            wall_seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save('run_v1/RESULT.json',result)


if __name__=='__main__':
    main(sys.argv[1])
