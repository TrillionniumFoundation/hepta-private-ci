"""Saved values, exact occupancies and first-divergence paths; no new policy DP."""
from pathlib import Path
from fractions import Fraction as F
import gzip,io,json,sys,tarfile,time
import numpy as np
ROOT=Path(__file__).resolve().parents[1];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'source'))
from evidence_io import canonical,sha,save,unpack,arrays,LAWS,exact,action_value
from fixed_value_core import prepare_law,verify_baseline
LEDGER=[];COST={}
def rb(p):
    b=p.read_bytes();LEDGER.append({'path':str(p),'bytes':len(b),'sha256':sha(b)});return b
def rj(p):
    b=rb(p);return json.loads(gzip.decompress(b) if str(p).endswith('.gz') else b)
def rn(p):return arrays(rb(p))
def stored_values(p):
    d=rj(p);t=list(map(unpack,d['table']));return {l:[t[i] for i in ids] for l,ids in d['indices'].items()}
def occupancy(law,actions,root):
    d=[F(0)]*law['n'];d[root]=F(1);COST['saved_policy_occupancy_passes']=COST.get('saved_policy_occupancy_passes',0)+1
    for i in range(root,law['n']):
        if not d[i] or actions[i] in (0,4,5):continue
        for p,ch,_ in law['edges'][i][actions[i]]:d[ch]+=d[i]*p;COST['occupancy_edge_updates']=COST.get('occupancy_edge_updates',0)+1
    return d
def behavior(law,a,root,V):
    d=occupancy(law,a,root);counts=[F(0)]*6;reward=F(0);fees=F(0)
    for i,m in enumerate(d):
        if not m:continue
        counts[a[i]]+=m
        if a[i] in (0,4,5):reward+=m*law['rewards'][i][a[i]]
        else:fees+=m*sum((p*f for p,_ch,f in law['edges'][i][a[i]]),F(0))
    assert reward-fees==V[root]
    return {'expected_action_counts':counts,'expected_terminal_reward':reward,'expected_actual_fee':fees,
        'root_value':V[root],'positive_reach_states':[i for i,m in enumerate(d) if m]},d
def divergence(law,old,new,root,states):
    d=[F(0)]*law['n'];d[root]=F(1);front=[];COST['shared_prefix_passes']=COST.get('shared_prefix_passes',0)+1
    for i,m in enumerate(d):
        if not m:continue
        if old[i]!=new[i]:front.append({'state':i,'tick':states[i]['tick'],'probability':m,'baseline_action':old[i],'candidate_action':new[i]});continue
        if old[i] not in (0,4,5):
            for p,ch,_ in law['edges'][i][old[i]]:d[ch]+=m*p
    return {'first_difference_frontier':front,'probability_of_any_action_divergence':sum((x['probability'] for x in front),F(0))}
def load(item):
    key=item['key'];st=item['stratum']
    if st=='new128':
        with tarfile.open(fileobj=io.BytesIO(rb(ROOT/'inputs/new128'/(key+'.tar.gz'))),mode='r:gz') as t:data={m.name:t.extractfile(m).read() for m in t.getmembers()}
        w=json.loads(gzip.decompress(data['INPUTS.private.json.gz']));fw=arrays(data['FULL_FORWARD.private.npz'])
        tab=list(map(unpack,json.loads(gzip.decompress(data['EXACT_VALUE_TABLE.private.json.gz']))['table']));ix=arrays(data['EXACT_VALUE_INDICES.private.npz'])
        names={'parent':'parent','robust':'robust_f32','bp':'raw_autograd_f32','gate':'robust_duallaw_gate'}
        acts={a:fw[b+'__actions'].astype(int).tolist() for a,b in names.items()}
        vals={l:{a:[tab[int(i)] for i in ix[b+'__'+l]] for a,b in names.items()} for l in LAWS}
    else:
        w=rj(ROOT/'inputs/old33/worlds'/(key+'.json.gz'));f=rn(ROOT/'inputs/old33/forward'/(key+'.npz'));old=rn(ROOT/'inputs/old33/prior'/(key+'.npz'))
        bpf=rn(HERE/'inputs/bp_fp64'/(key+'_forward.private.npz'));bpv=rj(HERE/'inputs/bp_fp64'/(key+'_values.private.json.gz'))
        oldv=rj(ROOT/'inputs/old33/values'/(key+'.values.json.gz'))
        acts={'parent':old['parent_f32_actions'].astype(int).tolist(),'robust':f['actions'].astype(int).tolist(),'bp':bpf['autograd_actions'].astype(int).tolist()}
        vals={l:{'parent':list(map(F,oldv[l]['parent'])),'robust':list(map(F,oldv[l]['candidate'])),
            'bp':list(map(F,bpv[l]['autograd'])),'reference_fp64':list(map(F,oldv[l]['reference']))} for l in LAWS}
    assert sha(canonical({k:w[k] for k in ('public','states','masks','root','raw_laws')}))==item['state_mask_law_identity']
    return w,acts,vals
def main():
    started=time.monotonic();scope=rj(ROOT/'WORLD_SCOPE.json')['worlds'];result=rj(ROOT/'output/RESULT.json')
    assert all(a['accepted']['round']==3 for a in result['arms'])
    final=ROOT/'output/root_selected/candidate_03';other=ROOT/'output/saved_gate/candidate_03'
    assert rb(final/'CANDIDATE_FROZEN.safetensors')==rb(other/'CANDIDATE_FROZEN.safetensors')
    rows=[];details=[]
    for item in scope:
        key=item['key'];domain=key.split('_')[0] if item['stratum']=='new128' else 'old33'
        w,acts,values=load(item);fw=rn(final/'replay'/(key+'.npz'));acts['final']=fw['actions'].astype(int).tolist()
        fv=stored_values(final/'replay'/(key+'.values.private.json.gz'));mask=np.asarray(w['masks'],bool)
        assert np.where(mask,fw['q'],-np.inf).argmax(1).tolist()==acts['final']
        rec={'world':key,'domain':domain,'public':w['public'],'root':w['root'],'laws':{}}
        for l in LAWS:
            law=prepare_law(w['raw_laws'][l],w['states'],w['masks'],COST);values[l]['final']=fv[l]
            verify_baseline(law,acts['bp'],values[l]['bp'],COST)
            root=w['root'];roots={a:v[root] for a,v in values[l].items()};floor=max(roots['parent'],roots['robust'])
            by={};occ=None
            for a in ['parent','robust','bp','final']:
                by[a],d=behavior(law,acts[a],root,values[l][a])
                if a=='final':occ=d
            comparisons={}
            for a in ['parent','robust','bp']:
                changes=[i for i,(x,y) in enumerate(zip(acts[a],acts['final'])) if x!=y]
                con=[occ[i]*(action_value(law,values[l][a],i,acts['final'][i])-values[l][a][i]) for i in range(law['n']) if occ[i]]
                assert sum(con,F(0))==roots['final']-roots[a]
                comparisons[a]={**divergence(law,acts[a],acts['final'],root,w['states']),
                    'changed_actions_all_states':len(changes),'changed_actions_on_final_reach':sum(bool(occ[i]) for i in changes),
                    'positive_value_contributions':sum((max(x,F(0)) for x in con),F(0)),
                    'negative_value_contributions':sum((min(x,F(0)) for x in con),F(0))}
            harms={a:sum(x<y for x,y in zip(values[l]['final'],v)) for a,v in values[l].items() if a!='final'}
            rows.append({'world':key,'domain':domain,'law':l,'roots':roots,'root_floor_margin':roots['final']-floor,
                'root_deltas':{a:roots['final']-v for a,v in roots.items() if a!='final'},'state_harm':harms})
            rec['laws'][l]={'behavior':by,'comparisons':comparisons,'root_values':roots,'state_harm':harms}
        details.append(rec)
    aggregate={}
    for domain in ('iid','ood','old33'):
        aggregate[domain]={}
        for l in LAWS:
            rs=[x for x in rows if x['domain']==domain and x['law']==l];n=len(rs);arms=sorted(set.intersection(*(set(x['roots']) for x in rs)))
            aggregate[domain][l]={'worlds':n,'absolute_root_means':{a:exact(sum((x['roots'][a] for x in rs),F(0))/n) for a in arms},
                'final_mean_differences':{a:exact(sum((x['root_deltas'][a] for x in rs),F(0))/n) for a in arms if a!='final'},
                'worst_root_floor_margin':exact(min(x['root_floor_margin'] for x in rs)),
                'zero_floor_margins':sum(x['root_floor_margin']==0 for x in rs),
                'smallest_strictly_positive_floor_margin':exact(min((x['root_floor_margin'] for x in rs if x['root_floor_margin']>0),default=F(0))),
                'state_harm':{a:sum(x['state_harm'][a] for x in rs) for a in arms if a!='final'},
                'root_comparison_counts':{a:{'negative':sum(x['root_deltas'][a]<0 for x in rs),'positive':sum(x['root_deltas'][a]>0 for x in rs),'equal':sum(x['root_deltas'][a]==0 for x in rs)} for a in arms if a!='final'}}
    save(HERE/'ROOTS_AND_BEHAVIOR.private.json.gz',{'roots':rows,'details':details});save(HERE/'AGGREGATES.json',aggregate)
    save(HERE/'READ_LEDGER.json',{'files':LEDGER,'cost':COST,'wall_seconds':time.monotonic()-started,
        'new_Actor':0,'new_solver':0,'new_policy_value_DP':0,'new_worlds':0,'new_entropy':0,'new_alpha':0,
        'scope':'Saved policies; exact root arithmetic, BP Bellman substitution, occupancy/shared-prefix traversal only'})
    print(json.dumps({'domains':{d:{l:{'final_mean':v['absolute_root_means']['final']['value'],
        'vs_parent':v['final_mean_differences']['parent']['value'],'vs_robust':v['final_mean_differences']['robust']['value'],
        'vs_bp':v['final_mean_differences']['bp']['value']} for l,v in ls.items()} for d,ls in aggregate.items()},'cost':COST,'wall_seconds':time.monotonic()-started}))
if __name__=='__main__':main()
