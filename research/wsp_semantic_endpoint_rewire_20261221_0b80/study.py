"""Exact177 semantic rewires. Exposed development; cached parent."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import ctypes,gzip,hashlib,importlib.machinery,importlib.util,json,os,platform,resource,struct,sys,time,traceback,zipfile
import candidates
C=defaultdict(int);OUT=None;MANIFEST=[]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def jb(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(name,raw):
    q=OUT/name;q.parent.mkdir(parents=True,exist_ok=True)
    with q.open('xb') as f:f.write(raw)
    C['output_bytes']+=len(raw);need(C['output_bytes']<=536870912,'output cap')
    MANIFEST.append({'name':name,**pin(raw)});return MANIFEST[-1]
def asset(p,identity):
    raw=Path(p['asset_paths'][identity['sha256']]).read_bytes()
    need(pin(raw)==identity,'asset pin');return raw
def extract(z,name,identity):
    raw=z.read(name);need(pin(raw)==identity,'archive member pin '+name);return raw
def values(raw):return list(map(F,json.loads(gzip.decompress(raw))['values_exact']))
def compare(v,b):
    d=[x-y for x,y in zip(v,b)]
    return {'root_delta_exact':str(d[0]),'root_delta_display':float(d[0]),'negative_states':sum(x<0 for x in d),'positive_states':sum(x>0 for x in d),'negative_state_indices':[i for i,x in enumerate(d) if x<0],'minimum_delta_display':float(min(d))}
def occupancy(law,actions):
    oc=[F(0)]*law['n'];oc[0]=F(1);fees=F(0)
    for i,a in enumerate(actions):
        if a in (1,2,3):
            for prob,child,fee in law['edges'][i][a]:
                oc[child]+=oc[i]*prob;fees+=oc[i]*prob*fee;C['occupancy_edges']+=1
        C['occupancy_states']+=1
    C['occupancy_passes']+=1
    return oc,fees,sum(oc,F(0))
def module(path,name):
    loader=importlib.machinery.SourceFileLoader(name,str(path));s=importlib.util.spec_from_loader(name,loader);m=importlib.util.module_from_spec(s);loader.exec_module(m);return m
def profile():
    return {'python':sys.version,'platform':platform.platform(),'machine':platform.machine(),'byteorder':sys.byteorder,'FE_TONEAREST':ctypes.CDLL(None).fegetround(),'representative_gradual_underflow':float.fromhex('0x1p-1022')*.5==float.fromhex('0x0.8p-1022')}
def aggregate(rows):
    ag={}
    for name in candidates.NAMES:
        a={'changed_actions':sum(r['arms'][name]['changed_actions'] for r in rows),'changed_worlds':sum(r['arms'][name]['changed_actions']>0 for r in rows),'laws':{}}
        for law in ('independent','learned'):
            z={}
            for ref in ('e6','r3'):
                cs=[r['arms'][name]['laws'][law]['comparisons'][ref] for r in rows];ds=[F(c['root_delta_exact']) for c in cs]
                z[ref]={'negative_states':sum(c['negative_states'] for c in cs),'positive_states':sum(c['positive_states'] for c in cs),'negative_roots':sum(d<0 for d in ds),'positive_roots':sum(d>0 for d in ds),'zero_roots':sum(d==0 for d in ds),'mean_root_delta_exact':str(sum(ds,F(0))/len(ds)),'mean_root_delta_display':float(sum(ds,F(0))/len(ds)),'worst_root_delta_display':float(min(ds))}
            rs=[r['arms'][name]['laws'][law] for r in rows]
            gain=sum((F(r['comparisons']['e6']['root_delta_exact']) for r in rs),F(0))
            calls=sum((F(r['expected_calls_exact']) for r in rs),F(0))
            z['cost']={'mean_calls':float(calls/len(rows)),'mixture_break_even_per_call_exact':str(gain/calls),'mixture_break_even_per_call_display':float(gain/calls),'all_root_common_price_ceiling':min(r['break_even_per_call_display'] for r in rs)}
            a['laws'][law]=z
        a['development_gate_vs_e6']=all(a['laws'][l]['e6']['negative_states']==0 and a['laws'][l]['e6']['positive_roots']>0 for l in ('independent','learned'))
        ag[name]=a
    return ag
def main():
    global OUT
    start,cpu=time.monotonic(),time.process_time();sys.set_int_max_str_digits(50000)
    root=Path(__file__).resolve().parent;raw=(root/'PROTOCOL.json').read_bytes();p=json.loads(raw)
    OUT=root/'actual';OUT.mkdir(exist_ok=False)
    result={'completed':False,'protocol':pin(raw),'full_parent_actor_calls':0,'gradient_steps':0,'fit_labels':0,'fresh_worlds':0,'production_NDU_authorized':False,'profile':profile()}
    rows=[]
    try:
        need(result['profile']==p['numeric_profile'],'frozen numeric profile')
        need(result['profile']['FE_TONEAREST']==0 and result['profile']['representative_gradual_underflow'],'RNE/gradual underflow')
        for name,identity in p['source_inputs'].items():need(pin((root/name).read_bytes())==identity,'source pin '+name)
        for identity in p['file_inputs'].values():asset(p,identity)
        core=module(Path(p['asset_paths'][p['file_inputs']['value_core']['sha256']]),'value_core')
        cases=json.loads(asset(p,p['file_inputs']['index']))['cases']
        need(len(cases)==177 and sum(c['states'] for c in cases)==76984,'complete177')
        with zipfile.ZipFile(p['asset_paths'][p['file_inputs']['world_archive']['sha256']]) as worlds,zipfile.ZipFile(p['asset_paths'][p['file_inputs']['e6_archive']['sha256']]) as parents:
            for c in cases:
                n=c['states'];prefix=str(c['ordinal']).zfill(3)+'_'+c['case_id']
                world=json.loads(gzip.decompress(extract(worlds,c['world_entry'],c['world_pin'])))
                need(world['root']==0 and len(world['states'])==len(world['masks'])==n,'world axes')
                forward=extract(parents,c['e6_forward_entry'],c['e6_forward_pin'])
                parent=extract(parents,c['e6_actions_entry'],c['e6_actions_pin'])
                need(len(forward)==400*n and len(parent)==n,'forward axes')
                policies={k:bytearray() for k in candidates.NAMES};ps=[];qs=bytearray();trace=hashlib.sha256()
                for i in range(n):
                    a,b,prob,q,t=candidates.apply(forward[400*i:400*(i+1)],parent[i],world['masks'][i])
                    policies['A_submit_label'].append(a);policies['B_terminal_Q'].append(b);ps.append(prob);qs.extend(q);trace.update(t);C['candidate_row_pairs']+=1
                policies={k:bytes(v) for k,v in policies.items()}
                changed={k:{i for i in range(n) if v[i]!=parent[i]} for k,v in policies.items()}
                need(all(parent[i] in (4,5) and policies['A_submit_label'][i] in (4,5) for i in changed['A_submit_label']),'A terminal-only change')
                row={k:c[k] for k in ('ordinal','case_id','states','cohort','source_group','stratum')};row['arms']={}
                for name,acts in policies.items():
                    row['arms'][name]={'changed_actions':len(changed[name]),'changed_state_indices':sorted(changed[name]),'laws':{}}
                    save(prefix+'/'+name+'_ACTIONS.u8',acts)
                save(prefix+'/B_terminal_Q_Q6.f64le.gz',gzip.compress(bytes(qs),mtime=0))
                save(prefix+'/BANK7.f64le',struct.pack('<'+str(n)+'d',*ps))
                row['terminal_Q_trace_sha256']=trace.hexdigest()
                for lname in ('independent','learned'):
                    rawlaw=world['raw_laws'][lname];law=core.parse_law(rawlaw,world['states'],world['masks'])
                    oldpin=c['e6_values'][lname];old=values(extract(parents,oldpin['entry'],oldpin['pin']))
                    r3=values(asset(p,c['r3_values'][lname]['pin']))
                    ve,_,ce,te=core.evaluate_policy(law,parent,set());need(ve==old,'complete parent value parity');C['baseline_value_equalities']+=n
                    oe,fe,cfe=occupancy(law,parent);need(cfe==ce[0],'parent forward/backward calls')
                    errs=[abs(F(prob)-F(rawlaw['posterior'][i])) for i,prob in enumerate(ps)]
                    imax=max(range(n),key=lambda i:errs[i])
                    diagnostics={'maximum_probability_error_exact':str(errs[imax]),'maximum_probability_error_display':float(errs[imax]),'maximum_error_state':imax,'exact_equal_probability_states':sum(x==0 for x in errs),'different_preferred_label_states':sum((ps[i]>.5)!=(rawlaw['posterior'][i]>.5) for i in range(n)),'scope':'finite saved posterior diagnostics; no uniform future bound'}
                    save(prefix+'/'+lname+'_PARENT_OCCUPANCY.json.gz',gzip.compress(jb({'occupancy_exact':list(map(str,oe)),'fees_exact':str(fe),'calls_exact':str(cfe),'probability_diagnostic':diagnostics}),mtime=0))
                    for name,acts in policies.items():
                        v,hit,calls,cont=core.evaluate_policy(law,acts,changed[name])
                        oc,fees,fc=occupancy(law,acts);need(fc==calls[0],'candidate forward/backward calls')
                        delta=v[0]-ve[0];terminal_check=None
                        if name=='A_submit_label':
                            need(calls==ce and cont==te,'A allstate model-call/time identity')
                            need(oc==oe and fees==fe,'A occupancy/task-fee identity')
                            direct=sum((oe[i]*(law['rewards'][i][acts[i]]-law['rewards'][i][parent[i]]) for i in changed[name]),F(0))
                            need(direct==delta,'A independent terminal-advantage identity');C['A_root_identity_equalities']+=1
                            C['A_call_and_time_equalities']+=2*n
                            terminal_check={'weighted_terminal_advantage_exact':str(direct),'root_changed_terminal_mass_exact':str(sum((oe[i] for i in changed[name]),F(0))),'allstate_calls_and_continuation_equal':True,'occupancy_and_task_fees_equal':True}
                        rr={'root_value_exact':str(v[0]),'root_value_display':float(v[0]),'first_hit_changed_exact':str(hit[0]),'first_hit_changed_display':float(hit[0]),'expected_calls_exact':str(calls[0]),'expected_calls_display':float(calls[0]),'expected_task_fees_exact':str(fees),'task_fee_change_exact':str(fees-fe),'break_even_per_call_exact':str(delta/calls[0]),'break_even_per_call_display':float(delta/calls[0]),'comparisons':{'e6':compare(v,ve),'r3':compare(v,r3)},'A_identity':terminal_check,'probability_diagnostic':diagnostics}
                        if name=='A_submit_label':
                            ds=[law['rewards'][i][acts[i]]-law['rewards'][i][parent[i]] for i in changed[name]]
                            rr['changed_terminal_reward_signs']={'negative':sum(d<0 for d in ds),'positive':sum(d>0 for d in ds),'zero':sum(d==0 for d in ds)}
                        row['arms'][name]['laws'][lname]=rr
                        save(prefix+'/'+name+'_'+lname+'_VALUES.json.gz',gzip.compress(jb({'values_exact':list(map(str,v))}),mtime=0))
                rows.append(row);save(prefix+'/SUMMARY.json',jb(row))
                if (c['ordinal']+1)%25==0:print(json.dumps({'worlds_completed':c['ordinal']+1}),flush=True)
        need(len(rows)==177 and C['candidate_row_pairs']==76984,'complete candidate evaluation')
        need(C['baseline_value_equalities']==153968 and C['A_root_identity_equalities']==354,'complete baseline and A identities')
        for name,identity in p['source_inputs'].items():need(pin((root/name).read_bytes())==identity,'unchanged source')
        for identity in p['file_inputs'].values():asset(p,identity)
        need(profile()==p['numeric_profile'],'unchanged numeric environment')
        save('ALL_CASE_SUMMARIES.json',jb(rows))
        result.update(completed=True,aggregate=aggregate(rows),counts=dict(C),value_counts=dict(core.COUNTS))
    except BaseException as e:
        result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,counts=dict(C))
    save('OUTPUT_MANIFEST.json',jb(MANIFEST));save('RESULT.json',jb(result))
    print(json.dumps(result),flush=True);return 0 if result['completed'] else 1
if __name__=='__main__':raise SystemExit(main())
