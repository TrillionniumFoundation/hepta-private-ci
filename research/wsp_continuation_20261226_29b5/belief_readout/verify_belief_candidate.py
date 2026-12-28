"""Actual full-Actor Belief17 validation against pinned structural TRAIN PMFs."""
import argparse,gzip,hashlib,importlib.util,io,json,struct,sys,time,zipfile
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import numpy as np

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def save(path,obj):path.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','original','candidate','rows','structural_pmf','train_root','source_root','shared_tools','outdir'):
        p.add_argument('--'+k.replace('_','-'),type=Path,required=True)
    a=p.parse_args();a.outdir.mkdir(parents=True,exist_ok=False);cpu=time.process_time();wall=time.perf_counter()
    sys.path.insert(0,str(a.shared_tools));v=module('belief_complete_verifier',a.shared_tools/'verify_actor_and_pmf.py');m=v.m
    bank,_,archive_pin=m.load(a.archive)
    with zipfile.ZipFile(io.BytesIO(a.archive.read_bytes())) as z:
        hits=[n for n in z.namelist() if n.endswith('reference/ORIGINAL_INPUT_INDEX.private.json')];assert len(hits)==1;index=json.loads(z.read(hits[0]))
    original=a.original.read_bytes();candidate=a.candidate.read_bytes();rr=a.rows.read_bytes();sr=a.structural_pmf.read_bytes()
    assert pin(original)['sha256']=='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'
    assert hashlib.sha256(gzip.decompress(candidate)).hexdigest()=='1ef8203fbad345b451456f75d5ba6f984df6901daf23a0972a3d2cd18e5b443f'
    assert pin(rr)['sha256']=='c616a4779b2334b133529c3acd64d3d71f86a75a85e72e10c04fea3d7aeabadd'
    assert pin(sr)['sha256']=='9dda64323e2fb0e6cbd40555aa15c52e777dc84e581c0ea153939ab2d43a4b04'
    parent_obj=json.loads(gzip.decompress(original));child_obj=json.loads(gzip.decompress(candidate))
    for k in parent_obj:
        if k!='network':assert parent_obj[k]==child_obj[k]
    for k in ('w1','b1'):assert parent_obj['network'][k]==child_obj['network'][k]
    assert parent_obj['network']['w2'][:3]==child_obj['network']['w2'][:3] and parent_obj['network']['b2'][:3]==child_obj['network']['b2'][:3]
    old=parent_obj['network']['w2'][3]+[parent_obj['network']['b2'][3]];new=child_obj['network']['w2'][3]+[child_obj['network']['b2'][3]]
    changed_words=sum(struct.pack('<d',x)!=struct.pack('<d',y) for x,y in zip(old,new));assert changed_words==17
    l2sq=sum(((F(x)-F(y))**2 for x,y in zip(old,new)),F());assert l2sq<=1
    rows={r['feature_ref']:r for r in json.loads(gzip.decompress(rr))};structural={r['world']:r for r in json.loads(gzip.decompress(sr))}
    counts=Counter();loader=module('belief_source_actor',a.source_root/'actor_loader.py');source_raw={k:(a.source_root/'reference'/k).read_bytes() for k in loader.PINS}
    Policy,legal,argmax,source_receipt=loader.load(np,source_raw,counts);parent=Policy(parent_obj);child=Policy(child_obj)
    gm=module('belief_source_graph',a.source_root/'reference/source_graph.py');inputs={};changes=[];saved=[];pooled0=defaultdict(F);pooled1=defaultdict(F)
    for number in range(128):
        world=f'{number:04d}';wp=a.train_root/'worlds'/f'{world}.json.gz';npz=a.train_root/'worlds'/f'{world}.npz';wr=wp.read_bytes();nr=npz.read_bytes()
        for suffix,raw,path in ((f'phases/train/worlds/{world}.json.gz',wr,wp),(f'phases/train/worlds/{world}.npz',nr,npz)):
            assert pin(raw)==index['train_members'][suffix];inputs[str(path)]=pin(raw)
        obj=gm.strict_json(gzip.decompress(wr));public=obj['public'];actions=gm.read_actions(nr,len(obj['states']),counts);new_actions=bytearray(actions);checked=set()
        for key in sorted(k for k in bank if k.startswith(world+':')):
            i=int(key.split(':')[2]);state=obj['states'][i];mask=obj['masks'][i];assert list(legal(public,state))==mask
            yp=parent.predict(public,state);yc=child.predict(public,state);counts['complete_Actor_calls']+=2
            ap,ac=argmax(yp,mask),argmax(yc,mask);assert ap==actions[i]==bank[key]['original']
            assert tuple(F(float(q)) for q in yp['q'])==bank[key]['scores']
            assert yp['q'][:4]==yc['q'][:4] and yp['mass']==yc['mass'] and yp['bank']==yc['bank']
            target=ap if ap in (1,2,3) else (5 if F(rows[key]['saved_law_p'])>F(1,2) else 4)
            assert ac==target
            if ac!=ap:changes.append({'feature_ref':key,'parent':ap,'candidate':ac,'tick':state['tick']})
            new_actions[i]=ac;checked.add(i)
        graph=gm.parse_world(obj,actions,counts);pmf0,reached0=v.forward(graph,actions,counts);pmf1,reached1=v.forward(graph,new_actions,counts)
        assert reached0==checked==reached1
        for arm,pmf in [('E6',pmf0),('analytic_terminal',pmf1)]:
            reference={(F(r['reward']),r['calls']):F(r['mass']) for r in structural[world]['arms'][arm]['pmf']}
            assert pmf==reference
        for key,value in pmf0.items():pooled0[key]+=value/128
        for key,value in pmf1.items():pooled1[key]+=value/128
        saved.append({'world':world,'parent':v.encode(pmf0),'candidate':v.encode(pmf1),'parent_reached':len(reached0),'candidate_reached':len(reached1)})
    assert len(changes)==7
    for path,identity in inputs.items():assert pin(Path(path).read_bytes())==identity
    mt0,mt1=v.metrics(pooled0),v.metrics(pooled1)
    gains={'mean':mt1['mean']-mt0['mean'],'risk_reduction':mt0['risk']-mt1['risk'],'calls_reduction':mt0['calls']-mt1['calls'],'J':mt1['J']-mt0['J']}
    assert all(value>=0 for value in gains.values()) and gains['J']>0
    packed=gzip.compress((json.dumps(saved,sort_keys=True,separators=(',',':'))+'\n').encode(),mtime=0);(a.outdir/'TRAIN_PMF.private.json.gz').write_bytes(packed)
    exact={'parent':{k:str(v) for k,v in mt0.items()},'candidate':{k:str(v) for k,v in mt1.items()},'improvement':{k:str(v) for k,v in gains.items()},'stored_delta_norm_squared':str(l2sq)}
    save(a.outdir/'EXACT_METRICS.private.json',exact);save(a.outdir/'INPUT_IDENTITIES.private.json',inputs);save(a.outdir/'CHANGES.private.json',changes)
    result={'schema':'hepta.wsp.belief17-full-actor-validation.v1','passed':True,'source':pin(Path(__file__).read_bytes()),'source_receipt':source_receipt,
            'parent_checkpoint':pin(original),'candidate_checkpoint':pin(candidate),'candidate_canonical_json_sha256':hashlib.sha256(gzip.decompress(candidate)).hexdigest(),
            'counts':dict(counts),'eligible_coordinates':49,'changed_f64_words':changed_words,'changed_state_count':len(changes),
            'all_128_candidate_joint_pmfs_equal_to_analytic_terminal_arm':True,'all_128_parent_joint_pmfs_equal_to_baseline':True,
            'original_stopping_decisions_preserved':True,'encoder_continuation_heads_and_physical_fields_unchanged':True,'stored_delta_L2':float(l2sq)**.5,
            'improvements_display':{k:float(v) for k,v in gains.items()},'TRAIN_PMF':pin(packed),'exact_metrics':pin((a.outdir/'EXACT_METRICS.private.json').read_bytes()),
            'inputs_unchanged':True,'heldout_reads':0,'new_worlds':0,'production_adoption':False,
            'internal_CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall}
    save(a.outdir/'RESULT.public.json',result);print(json.dumps({'passed':True,'counts':dict(counts),'changed_words':17,'changed_states':7,'improvements':result['improvements_display'],'CPU_seconds':result['internal_CPU_seconds']}),flush=True)
if __name__=='__main__':main()
