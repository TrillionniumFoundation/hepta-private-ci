"""Read-only state-alias audit of one already frozen v1 training world."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
from collections import defaultdict
from fractions import Fraction as F
import gzip,hashlib,json,sys,time
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE/'head147_v3'),str(HERE/'head147_v3/source')]
import terminal_teacher as teacher
import risk_graph as risk

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def main():
    cpu=time.process_time();protocol=json.loads((HERE/'head147/QUALIFICATION_PROTOCOL.json').read_text())
    raw=Path(protocol['world_path']).read_bytes();assert pin(raw)==protocol['world']
    r=json.loads(gzip.decompress(raw));keys=[(i,F(f)) for i,f in r['augmented_keys']]
    law={'n':len(r['states']),'masks':r['masks'],'edges':[[None if row is None else [(F(p),j,F(c)) for p,j,c in row] for row in state] for state in r['edges']]}
    index={key:i for i,key in enumerate(keys)}
    world={'law':law,'posterior':list(map(F,r['posterior'])),'augmented':{'keys':keys,'index':index,'edges':risk.rebind(law,keys,index)},'out':np.asarray(r['out'])}
    groups=defaultdict(list)
    for n,(i,fee) in enumerate(keys):
        row=np.asarray(r['phi'][n][:49],dtype='<f8');assert row.shape==(49,) and row[-1]==1
        groups[(row.tobytes(),tuple(law['masks'][i]))].append(n)
    aliases=[nodes for nodes in groups.values() if len(nodes)>1]
    sigmoid=lambda value:1/(1+np.exp(-np.clip(value,-700,700)))
    rows=[]
    for price in (F(0),F(1,64),F(1,16),F(1,4)):
        compiled=teacher.compile_teacher(world,sigmoid,F(1),price);conflicts=[];different_targets=0;different_actions=0
        for nodes in aliases:
            sets=[];target_rows=[]
            for n in nodes:
                i,fee=keys[n];t=compiled['terminal_actions'][i];scores={t:F(float(teacher.original_scores(world['out'][i],sigmoid)[t]))}
                scores.update({a:compiled['targets'][n][a-1] for a in (1,2,3) if law['masks'][i][a]})
                best=max(scores.values());sets.append({a for a,v in scores.items() if v==best});target_rows.append(tuple(compiled['targets'][n]))
            different_targets+=len(set(target_rows))>1
            different_actions+=len({compiled['actions'][n] for n in nodes})>1
            if not set.intersection(*sets):
                conflicts.append({'nodes':nodes,'physical_states':[keys[n][0] for n in nodes],'fees':[str(keys[n][1]) for n in nodes],'optimal_action_sets':[sorted(s) for s in sets]})
        rows.append({'price':str(price),'alias_groups_with_unequal_target_vectors':different_targets,'alias_groups_with_different_first_argmax':different_actions,'strict_incompatible_optimal_action_groups':len(conflicts),'conflicts':conflicts})
    result={'schema':'hepta-head147-existing-train-alias-audit-v1','world':protocol['world'],'physical_states':len(r['states']),'augmented_states':len(keys),'equal_F64_hidden49_and_mask_groups':len(groups),'alias_groups':len(aliases),'alias_groups_spanning_multiple_physical_states':sum(len({keys[n][0] for n in nodes})>1 for nodes in aliases),'rows':rows,'sources':{name:pin((HERE/'head147_v3'/name).read_bytes()) for name in ('terminal_teacher.py','source/risk_graph.py')},'new_worlds':0,'Actor_calls':0,'fit_calls':0,'test_records_read':False,'quality_gain_claimed':False,'CPU_seconds':time.process_time()-cpu}
    with (HERE/'HEAD147_TRAIN_ALIAS_AUDIT.json').open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('sources','rows')}));print(json.dumps(rows))

if __name__=='__main__':main()
