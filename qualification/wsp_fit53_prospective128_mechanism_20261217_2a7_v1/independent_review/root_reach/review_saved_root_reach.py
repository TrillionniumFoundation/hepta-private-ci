"""Independent Boolean positive-edge reach audit for already saved policies."""
from pathlib import Path
from io import BytesIO
import gzip,hashlib,json,math,tarfile,time
import numpy as np
ROOT=Path('/tmp/hepta-prospective128-mechanism-2a7-v1')
SCIENCE=Path('/tmp/hepta-fresh-next-design-2a7-v1')
OUT=Path('/tmp/hepta-literature-postcutoff-20261217/root_reach_saved_review')
ARMS=('parent','robust_f32','raw_autograd_f32','robust_duallaw_gate')
LAWS=('independent','learned')
LEDGER={}
def read(p):
    b=p.read_bytes();LEDGER[str(p)]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};return b
def gz(p):return json.loads(gzip.decompress(read(p)))
def main():
    began=time.perf_counter();OUT.mkdir(exist_ok=False)
    result=json.loads(read(SCIENCE/'run/RESULT.json'));assert LEDGER[str(SCIENCE/'run/RESULT.json')]['sha256']=='409882e76318e02aaab035f1e2d327da94d0761c119468728c9af952bafc2006'
    claimed=json.loads(read(ROOT/'reach_output/SUMMARY.json'));details=json.loads(read(ROOT/'reach_output/DETAILS.private.json'))
    details={w['world']:w for w in details}
    cases=[]
    for row in gz(ROOT/'output/ENVELOPE_EMPTY_CASES.private.json.gz'):
        for law in LAWS:cases.append(('envelope_empty',row['world'],row['state_index'],law))
    for row in gz(ROOT/'output/GATE_LOSS_CASES.private.json.gz'):cases.append(('gate_loss',row['world'],row['state_index'],row['law']))
    assert len(cases)==61 and len(set(cases))==61
    targets={tag for _,tag,_,_ in cases};pins={Path(p['path']).name.removesuffix('.tar.gz'):p for p in result['world_archives']}
    support={};world_count=positive_edges=checks=0;visited_sizes=[]
    for tag in sorted(targets):
        pin=pins[tag];raw=read(SCIENCE/'run'/pin['path']);assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
        with tarfile.open(fileobj=BytesIO(raw),mode='r:gz') as tar:
            assert len(tar.getmembers())==6 and all(m.isfile() for m in tar.getmembers())
            data={m.name:tar.extractfile(m).read() for m in tar.getmembers()}
        for p in json.loads(data['WORLD_CONTENT_MANIFEST.json'])['files']:
            assert len(data[p['path']])==p['bytes'] and hashlib.sha256(data[p['path']]).hexdigest()==p['sha256']
        inputs=json.loads(gzip.decompress(data['INPUTS.private.json.gz']));n=len(inputs['states']);root=inputs['root']
        with np.load(BytesIO(data['FULL_FORWARD.private.npz']),allow_pickle=False) as z:actions={a:z[a+'__actions'].copy() for a in ARMS}
        for law in LAWS:
            raw_law=inputs['raw_laws'][law]
            for arm in ARMS:
                seen={root};stack=[root]
                while stack:
                    i=stack.pop();a=int(actions[arm][i]);assert inputs['masks'][i][a]
                    if a in (0,4,5):continue
                    edges=raw_law['edges'][i][a-1];assert edges and any(p>0 for p,ch,fee in edges)
                    for p,ch,fee in edges:
                        assert math.isfinite(p) and p>=0 and i<ch<n
                        assert inputs['states'][ch]['tick']==inputs['states'][i]['tick']+1
                        if p==0:continue
                        positive_edges+=1
                        if ch not in seen:seen.add(ch);stack.append(ch)
                support[(tag,law,arm)]=seen;visited_sizes.append(len(seen))
        world_count+=1
    totals={kind:{law:{arm:0 for arm in ARMS} for law in LAWS} for kind in ('envelope_empty','gate_loss')}
    for kind,tag,i,law in cases:
        for arm in ARMS:
            assert i not in support[(tag,law,arm)]
            value=details[tag]['target_states'][str(i)]['reach'][law][arm]
            assert int(value[0],16)==0 and int(value[1],16)>0
            totals[kind][law][arm]+=1;checks+=1
    for kind,by_law in totals.items():
        for law,by_arm in by_law.items():
            for arm,count in by_arm.items():
                c=claimed['reach_summary'][kind][law][arm]
                assert c['selected_states']==c['zero_root_reach_states']==count and c['positive_root_reach_states']==0
                assert int(c['sum_selected_state_visit_mass_across_worlds']['exact'][0],16)==0
    assert checks==244
    output={'status':'PASS','method':'Independent forward Boolean traversal of positive-probability edges under saved fixed actions; no occupancy probabilities and no policy values constructed.',
        'scope':'Only the target states and the four existing stored policies under the two stored laws. Zero current support does not imply no support for changed policies, other roots or changed laws.',
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'input_reach_summary_sha256':LEDGER[str(ROOT/'reach_output/SUMMARY.json')]['sha256'],
        'world_archives_read':world_count,'fixed_policy_graph_traversals':len(support),
        'positive_edges_traversed':positive_edges,'target_state_law_policy_zero_support_checks':checks,
        'minimum_reachable_state_count':min(visited_sizes),'maximum_reachable_state_count':max(visited_sizes),'totals':totals,
        'new_policy_selection':False,'new_policy_value_DP':0,'new_occupancy_probability_computations':0,
        'new_actor_calls':0,'new_worlds':0,'new_entropy_calls':0,'new_training':0,'new_solver_calls':0,
        'wall_seconds':time.perf_counter()-began}
    (OUT/'REVIEW.json').write_text(json.dumps(output,sort_keys=True,indent=2)+'\n')
    (OUT/'READ_LEDGER.json').write_text(json.dumps(LEDGER,sort_keys=True,indent=2)+'\n')
    print(json.dumps(output))
if __name__=='__main__':main()
