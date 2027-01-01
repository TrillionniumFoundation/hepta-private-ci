"""Actual scalar residual forwards and exact values for three frozen arms."""
from fractions import Fraction as F
from pathlib import Path
import ctypes, gzip, hashlib, importlib.util, json, resource, signal, struct, sys, time, traceback, zipfile
ROOT=Path(__file__).resolve().parent
COUNTS={}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def jb(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def module(path,name):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def file_pin(path):
    h=hashlib.sha256();n=0
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b);n+=len(b)
    return {'bytes':n,'sha256':h.hexdigest()}
def save(path,raw):
    with path.open('xb') as f:f.write(raw)
    return {'path':str(path),**pin(raw)}
def compare(v,base,expected_states=None):
    n=len(v) if expected_states is None else expected_states
    need(type(n) is int and n>0 and len(v)==len(base)==n,'comparison state vector length mismatch')
    ds=[a-b for a,b in zip(v,base)]
    return {'root_delta_exact':str(ds[0]),'root_delta_display':float(ds[0]),
            'negative_states':sum(d<0 for d in ds),'positive_states':sum(d>0 for d in ds),
            'zero_states':sum(d==0 for d in ds),'minimum_display':float(min(ds)),
            'negative_state_indices':[i for i,d in enumerate(ds) if d<0]}

def main():
    wall,cpu=time.monotonic(),time.process_time();sys.set_int_max_str_digits(50000)
    raw=(ROOT/'EVALUATION_PROTOCOL.json').read_bytes();p=json.loads(raw)
    out=Path(p['output']);out.mkdir(parents=True,exist_ok=False)
    result={'completed':False,'protocol':pin(raw),'parent_actor_calls':0,'new_training':0,
            'fresh_holdout':False,'production_authorization':False}
    outputs=[];summaries=[]
    try:
        for path,identity in p['inputs'].items():need(file_pin(path)==identity,'input pin '+path)
        need(ctypes.CDLL(None).fegetround()==0,'round-to-nearest environment')
        need(float.fromhex('0x1p-1022')*.5==float.fromhex('0x0.8p-1022'),'representative gradual underflow')
        core=module(p['value_core'],'value_core');gate=module(p['gate_core'],'gate_core')
        parameters={name:gate.load_parameters(Path(path).read_bytes(),COUNTS) for name,path in p['parameters'].items()}
        cases=json.loads(Path(p['index']).read_bytes())['cases'];flags=Path(p['flags']).read_bytes()
        previous={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in json.loads(Path(p['previous_outputs']).read_bytes())}
        start=0
        with zipfile.ZipFile(p['world_archive']) as worlds,zipfile.ZipFile(p['e6_archive']) as parents:
            for c in cases:
                n=c['states'];prefix=str(c['ordinal']).zfill(3)+'_'+c['case_id'];folder=out/prefix;folder.mkdir()
                raw=worlds.read(c['world_entry']);need(pin(raw)==c['world_pin'],'world pin');world=json.loads(gzip.decompress(raw))
                need(type(n) is int and n>0 and len(world['states'])==n,'complete world state count')
                raw=parents.read(c['e6_forward_entry']);need(pin(raw)==c['e6_forward_pin'],'parent forward');forward=raw
                e6=parents.read(c['e6_actions_entry']);need(pin(e6)==c['e6_actions_pin'],'parent actions')
                path=Path(p['previous_bulk'])/prefix/'X85.f64le.gz';raw=path.read_bytes();need(pin(raw)==previous[str(path)],'X85 pin');xs=gzip.decompress(raw)
                row={k:c[k] for k in ('ordinal','case_id','states','source_group','stratum','cohort')};row['arms']={};policies={};changed={}
                for name,(direction,alpha) in parameters.items():
                    acts=bytearray();qs=bytearray();changes=[];activated=0;tracehash=hashlib.sha256()
                    for i in range(n):
                        q,z,trace=gate.forward(direction,alpha,xs[i*680:(i+1)*680],forward[i*400:i*400+48],COUNTS)
                        legal=tuple(j for j,v in enumerate(world['masks'][i]) if v)
                        a=gate.first_legal(q,legal,COUNTS);acts.append(a);qs.extend(q);tracehash.update(trace)
                        activated+=int(z>0)
                        if a!=e6[i]:changes.append(i)
                    policies[name]=bytes(acts);changed[name]=set(changes)
                    row['arms'][name]={'changed_actions':len(changes),'changed_state_indices':changes,
                                       'harmful_action_changes':sum(bool(flags[start+i]&4) for i in changes),
                                       'activated_states':activated,'gate_trace_sha256':tracehash.hexdigest(),'laws':{}}
                    outputs.append(save(folder/(name+'_ACTIONS.u8'),bytes(acts)))
                    outputs.append(save(folder/(name+'_Q6.f64le.gz'),gzip.compress(bytes(qs),mtime=0)))
                for lawname in ('independent','learned'):
                    law=core.parse_law(world['raw_laws'][lawname],world['states'],world['masks'])
                    vv=c['e6_values'][lawname];raw=parents.read(vv['entry']);need(pin(raw)==vv['pin'],'E6 value pin')
                    ve6=list(map(F,json.loads(gzip.decompress(raw))['values_exact']))
                    vv=c['r3_values'][lawname];raw=Path(vv['path']).read_bytes();need(pin(raw)==vv['pin'],'R3 value pin')
                    vr3=list(map(F,json.loads(gzip.decompress(raw))['values_exact']))
                    for name,policy in policies.items():
                        v,hit,calls,cont=core.evaluate_policy(law,policy,changed[name])
                        comp={key:compare(v,ref,n) for key,ref in (('e6',ve6),('r3',vr3))}
                        rr={'root_value_exact':str(v[0]),'root_value_display':float(v[0]),
                            'first_hit_changed_exact':str(hit[0]),'first_hit_changed_display':float(hit[0]),
                            'expected_calls_exact':str(calls[0]),'expected_calls_display':float(calls[0]),
                            'break_even_per_call_exact':str((v[0]-ve6[0])/calls[0]),
                            'break_even_per_call_display':float((v[0]-ve6[0])/calls[0]),'comparisons':comp}
                        row['arms'][name]['laws'][lawname]=rr
                        outputs.append(save(folder/(name+'_'+lawname+'_VALUES.json.gz'),gzip.compress(jb({'values_exact':list(map(str,v))}),mtime=0)))
                summaries.append(row);outputs.append(save(folder/'SUMMARY.json',jb(row)));start+=n
                if (c['ordinal']+1)%25==0:print(json.dumps({'worlds_completed':c['ordinal']+1}),flush=True)
        need(start==76984 and len(summaries)==177,'complete evaluation')
        aggregate={}
        for name in parameters:
            arm={'changed_actions':sum(r['arms'][name]['changed_actions'] for r in summaries),
                 'harmful_action_changes':sum(r['arms'][name]['harmful_action_changes'] for r in summaries),'laws':{}}
            for lawname in ('independent','learned'):
                arm['laws'][lawname]={}
                for baseline in ('e6','r3'):
                    cs=[r['arms'][name]['laws'][lawname]['comparisons'][baseline] for r in summaries]
                    roots=[F(c['root_delta_exact']) for c in cs];mean=sum(roots,F(0))/177
                    arm['laws'][lawname][baseline]={'negative_states':sum(c['negative_states'] for c in cs),
                        'positive_states':sum(c['positive_states'] for c in cs),'negative_roots':sum(v<0 for v in roots),
                        'positive_roots':sum(v>0 for v in roots),'zero_roots':sum(v==0 for v in roots),
                        'mean_root_delta_exact':str(mean),'mean_root_delta_display':float(mean),
                        'worst_root_delta_display':float(min(roots))}
            arm['development_qualified_vs_e6']=all(arm['laws'][l]['e6']['negative_states']==0 and arm['laws'][l]['e6']['positive_roots']>0 for l in ('independent','learned'))
            aggregate[name]=arm
        outputs.append(save(out/'ALL_CASE_SUMMARIES.json',jb(summaries)))
        result.update(completed=True,aggregate=aggregate,gate_counts=COUNTS,value_counts=dict(core.COUNTS))
    except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(out/'OUTPUT_MANIFEST.json',jb(outputs));identity=save(out/'RESULT.json',jb(result))
    print(json.dumps({'completed':result['completed'],'result':identity,'error':result.get('error')}),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())
