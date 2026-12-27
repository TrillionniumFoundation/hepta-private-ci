"""Read-only finite-source inventory; no policy/PMF optimizer or model call."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import argparse,gzip,hashlib,importlib.util,json,math,os,resource,signal,struct,time,traceback,zipfile

def need(ok,msg):
    if not ok: raise ValueError(msg)
def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(p): return json.loads(p.read_bytes())
def typed(x):
    if type(x) is float:
        need(math.isfinite(x),'finite primitive');return ['f64',struct.pack('>d',x).hex()]
    if type(x) in (str,int,bool) or x is None:return [type(x).__name__,x]
    if type(x) in (list,tuple):return ['list',[typed(v) for v in x]]
    need(type(x) is dict,'primitive shape');return ['dict',[[k,typed(x[k])] for k in sorted(x)]]
def wire(x):return json.dumps(typed(x),separators=(',',':'),ensure_ascii=False).encode()
def identity(x):return hashlib.sha256(wire(x)).hexdigest()
def mod(name,p):
    spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def cvar(pmf,beta):
    left,total=beta,F(0)
    for r,p in sorted(pmf.items()):
        take=min(left,p);total-=r*take;left-=take
        if not left:break
    need(left==0,'tail coverage');return total/beta
def conflict_groups(groups,actions):
    return [idx for idx in groups.values() if len({actions[i] for i in idx})>1]
def primitive_key(public,state,mask):
    p={k:public[k] for k in ('duration','drive','prior_distance','reliability','read_price','read_delay','latency_price','repair_price','failure_probability')}
    s={k:state[k] for k in ('tick','budget','elapsed','charges','broken','last_symbol','last_reliability')}
    pending=state['pending'];s['pending_present']=pending is not None;s['pending_due_tick']=pending['due_tick'] if pending is not None else None
    hs=state['history'];need(len({h['observation_tick'] for h in hs})==len(hs),'unique observations')
    s['observations']=[{k:h[k] for k in ('observation_tick','observation','reliability')} for h in sorted(hs,key=lambda h:h['observation_tick'])]
    return identity([p,s,mask])

def main():
    a=argparse.ArgumentParser();a.add_argument('--archive',required=True);a.add_argument('--originals',required=True);a.add_argument('--output',required=True);args=a.parse_args()
    started_cpu=time.process_time();started_wall=time.monotonic();here=Path(__file__).resolve().parent;pr=load(here/'PROTOCOL.public.json')
    resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
    def alarm(*unused):raise TimeoutError('wall cap')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(60)
    out=Path(args.output);out.mkdir(exist_ok=False);result={'completed':False};private={};written=0
    def save(name,value):
        nonlocal written
        b=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode();written+=len(b);need(written<=pr['limits']['output_bytes'],'output total cap')
        with (out/name).open('xb') as s:s.write(b);s.flush();os.fsync(s.fileno())
        return pin(b)
    try:
        archive=Path(args.archive).read_bytes();need(pin(archive)==pr['archive'],'archive identity');root=Path(args.originals)
        with zipfile.ZipFile(Path(args.archive)) as z:
            manifest=json.loads(z.read('MANIFEST.json'));need(len(manifest)==73 and set(z.namelist())==set(manifest)|{'MANIFEST.json'},'complete archive')
            for name,expected in manifest.items():need(pin(z.read(name))==expected and pin((root/name).read_bytes())==expected,'payload identity '+name)
        need(pin((root/'PROTOCOL.json').read_bytes())['sha256']==pr['original_protocol_sha256'],'old protocol')
        core=mod('original_inventory_core',root/'pinned_value_core.py');oracle=mod('original_inventory_oracle',root/'oracle.py')
        all_full=defaultdict(list);all_primitive=defaultdict(list);worlds=[];model_by_world={};offset=0;parent=[]
        for name in pr['fixed_worlds']:
            w=json.loads(gzip.decompress((root/'inputs'/name/'world.json.gz').read_bytes()));n=len(w['states']);need(w['root']==0 and 0<n<=500,'base graph cap')
            models={};laws={}
            for lname in pr['laws']:
                laws[lname]=core.parse_law(w['raw_laws'][lname],w['states'],w['masks'])
                models[lname]=oracle.augment(laws[lname],list(map(F,w['raw_laws'][lname]['posterior'])),state_cap=2000,atom_cap=2000)
            m=models['learned'];need(m['nodes']==models['independent']['nodes'],'same fee-state support and order')
            need([set(x) for x in m['actions']]==[set(x) for x in models['independent']['actions']],'common legal actions')
            public={k:v for k,v in w['public'].items() if k not in ('id','packets','packet_sha256')};full=defaultdict(list);primitive=defaultdict(list)
            for j,(i,fee) in enumerate(m['nodes']):
                fk=identity([public,w['states'][i],w['masks'][i]]);pk=primitive_key(w['public'],w['states'][i],w['masks'][i]);full[fk].append(j);primitive[pk].append(j);all_full[fk].append(offset+j);all_primitive[pk].append(offset+j)
            rows=equal_rows=edges=equal_edges=0
            for i in range(n):
                for act in (1,2,3):
                    if not w['masks'][i][act]:continue
                    e0=laws['learned']['edges'][i][act];e1=laws['independent']['edges'][i][act];rows+=1;equal_rows+=e0==e1
                    need([(j,f) for p,j,f in e0 if p]==[(j,f) for p,j,f in e1 if p],'same positive continuation topology')
                    need(len(e0)==len(e1),'edge row shape');edges+=len(e0);equal_edges+=sum(x==y for x,y in zip(e0,e1))
            pa=(root/'inputs'/name/'e6_actions.bin').read_bytes();need(len(pa)==n,'base parent length');parent.extend(pa[i] for i,f in m['nodes'])
            item={'world':name,'base_states':n,'fee_nodes':len(m['nodes']),'legal_fee_actions':sum(map(len,m['actions'])),'continuation_rows':rows,'equal_law_rows':equal_rows,'continuation_events':edges,'equal_law_events':equal_edges,'different_posterior_states':sum(x!=y for x,y in zip(w['raw_laws']['learned']['posterior'],w['raw_laws']['independent']['posterior'])),'full_observation_classes':len(full),'full_observation_alias_groups':sum(len(v)>1 for v in full.values()),'primitive_input_classes':len(primitive),'primitive_alias_groups':sum(len(v)>1 for v in primitive.values()),'nonzero_F64_charges_states':sum(s['charges']!=0 for s in w['states']),'root_observation_identity':identity([public,w['states'][0],w['masks'][0]])}
            worlds.append(item);model_by_world[name]=m
            private[name]={'fee_nodes':[[i,str(f)] for i,f in m['nodes']],'full_classes':list(full.values()),'primitive_classes':list(primitive.values())};offset+=len(m['nodes'])
        saved={};sources=[];parents_by_law={}
        def register(policies,source):
            flat=[a for row in policies for a in row];need(len(flat)==offset and all(type(a) is int and 0<=a<6 for a in flat),'saved complete policy')
            for name,row in zip(pr['fixed_worlds'],policies):need(len(row)==len(model_by_world[name]['nodes']) and all(a in model_by_world[name]['actions'][i] for i,a in enumerate(row)),'saved action legality')
            key=hashlib.sha256(bytes(flat)).hexdigest();saved.setdefault(key,{'actions':flat,'sources':[]})['sources'].append(source);need(len(saved)<=32,'saved policy cap');return key
        for job in load(root/'PROTOCOL.json')['jobs']:
            doc=load(root/'results'/job['id']/'RESULT.json');need(doc['completed'] is True,'old completed result');r=doc['result'];source={'job':job,'columns':[]}
            par=r['parent'];flat=[a for row in par['policies'] for a in row];need(flat==parent,'same parent maps across jobs/laws')
            parents_by_law.setdefault(job['law'],par)
            for j,col in enumerate(r['best_columns']):source['columns'].append(register(col['policies'],[job['id'],j]))
            source['weights']=[v['exact'] for v in r['best']['coefficients']];sources.append(source)
        cut=len(model_by_world[pr['fixed_worlds'][0]]['nodes']);parent_key=register([parent[:cut],parent[cut:]],'parent')
        summaries=[]
        for key,value in sorted(saved.items()):
            fg=conflict_groups(all_full,value['actions']);pg=conflict_groups(all_primitive,value['actions'])
            summaries.append({'policy_sha256':key,'sources':value['sources'],'complete_observation_alias_conflicts':len(fg),'complete_primitive_alias_conflicts':len(pg),'root_actions':[value['actions'][0],value['actions'][cut]]})
            value['full_conflicts']=fg;value['primitive_conflicts']=pg
        parent_thresholds={}
        for lname,par in parents_by_law.items():
            pmf={F(k):F(v['exact']) for k,v in par['pmf'].items()};need(sum(pmf.values())==1,'saved pooled parent');risk=cvar(pmf,F(1,20));knots=sorted(-x for x in pmf);mins=[eta for eta in knots if eta+20*sum(p*max(-r-eta,F(0)) for r,p in pmf.items())==risk];need(mins,'parent loss minimizer')
            parent_thresholds[lname]={'loss_CVaR':str(risk),'minimizing_support_atoms':list(map(str,mins)),'mean':par['mean']['exact'],'calls':par['calls']['exact'],'completion':par['completion']['exact']}
        private['saved_policies']=saved;private['existing_mixtures']=sources
        private_pin=save('INVENTORY.private.json',private)
        for name,expected in manifest.items():need(pin((root/name).read_bytes())==expected,'originals unchanged')
        result.update(completed=True,archive=pr['archive'],archive_payload_files=73,worlds=worlds,total_fee_nodes=offset,observation_classes=len(all_full),primitive_input_classes=len(all_primitive),saved_policy_columns=len(saved),saved_policy_summary=summaries,parent_policy_sha256=parent_key,parent_thresholds=parent_thresholds,private_inventory=private_pin,parser_counts=dict(core.COUNTS),new_worlds=0,new_entropy=0,new_Actor_represent=0,new_PMF_propagations=0,new_value_DP=0,new_LP_MILP=0,new_policy_selection=False,all_originals_unchanged=True,old_neural_source_identity_proved=False,alias_scope='complete saved maps only; off-path conflicts alone do not prove infeasibility on own support')
    except BaseException as e:
        result['failure']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    finally:
        signal.alarm(0);result.update(CPU_seconds=time.process_time()-started_cpu,wall_seconds=time.monotonic()-started_wall,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,protocol=pin((here/'PROTOCOL.public.json').read_bytes()),source=pin(Path(__file__).read_bytes()));save('RESULT.public.json',result)
    print(json.dumps({'completed':result['completed'],'result':pin((out/'RESULT.public.json').read_bytes()),'CPU_seconds':result['CPU_seconds']}))
    if not result['completed']:raise SystemExit(1)
if __name__=='__main__':main()
