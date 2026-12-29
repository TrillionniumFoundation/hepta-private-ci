"""Reconcile original text as data without executing any recorded code."""
from pathlib import Path
import base64,hashlib,json,re,zlib
p=Path(__file__).resolve().parent
def need(v,t):
    if not v:raise ValueError(t)
def sha(b):
    return hashlib.sha256(b.encode() if isinstance(b,str)else b).hexdigest()
def load():
    raw=(p/'material.zb64').read_bytes()
    need(sha(raw)=='10b3272102ed2dbf4ae02afa58ef4e672eedf933a5d6dd9f29151d804c99fd79','material')
    d=json.loads(zlib.decompress(base64.b64decode(raw,validate=True)))
    need(len(d)==45,'inventory')
    return d
def verify(d):
    obj=lambda name:json.loads(d[name])
    for k in ('batch157','join151'):
        g=obj(k+'-published.json')
        need(g['dest']==g['after'],'publication')
    def event(k,ok=True):
        r=obj('rog-s'+k+('-succeeded' if ok else '-failed')+'.json')
        need(r['exit']==(0 if ok else 1) and r['tag']=='s'+k,'event '+k)
        return r['output']
    for k in ('166build','166rebuild'):
        a=event(k,False)
        need('build-cli 0 'in a and '"success":true'in a and 'Traceback' in a,k)
    need('pinned helper dependency' in event('166cal',False),'prior check')
    need('FileNotFoundError' in event('166which',False),'missing original')
    need('sha2-0.10.9 False' in event('166inspect'),'single-key discrepancy')
    reg=obj('registry.json')
    trace=event('166registry')
    need(sha(d['registry.json'])in trace and len(reg)==90 and sum(n for n,h in reg.values())==4735,'registry')
    for k in ('compat','replica'):
        need('deps step166-'+k+' 90 4735' in trace,'version count')
    for k in ('sha2-0.10.9','sha2-0.11.1'):
        need(trace.count(reg[k][1])==2,'exact locked identities')
    old=obj('built.json')
    previous=obj('text162.json')
    original=previous['cal']
    public=obj('batch157-published.json')
    need(public['dest']=='aeddb9efb55bab13f78dd1a82cab0b815dc6fd68','public commit')
    expected={'bootstrap':'bootstrap','after-prefix':'packet-status','after-task':'packet-status'}
    for role,n in [('init',4),('task',7)]:
        for i in range(n):expected[role+'-'+str(i)]='submit'if i==1 else'packet-status'
    results={}
    for k in ('compat','replica'):
        current=event('166'+k)
        for filename in ('built.json','cli_only_166-raw.json','cli_only_166-verified.json',
                         'exchange106.py','verify106.py','relay106.py'):
            need(sha(d[k+'-'+filename])in current,k+' '+filename)
        b=obj(k+'-built.json')
        q=obj(k+'-cli_only_166-verified.json')
        cal=obj(k+'-cli_only_166-raw.json')
        for t in ('fixture_source','lock','manifest','features','production','rustc','cargo'):
            need(b[t]==old[t],t)
        need(b['source']==q['source']==public['dest'] and b['tree']==q['tree']==public['tree'],'new receiver')
        need(q['fixture_source']==old['source']==b['fixture_source']!=q['source'],'old public packet')
        need(q['task_depth']==0 and q['prefix_depth']==1 and q['task_submits']==q['prefix_submits']==1 and
             q['cli_exit_zeros']==13 and q['bootstrap_exit_zero'] and not q['production'] and
             not q['external_adoption'] and not q['relay_bindings_checked'],'calibration scope')
        need(set(old['libraries'])==set(b['libraries']),'four linked auxiliaries')
        identical=[name for name,x in b['libraries'].items() if x==old['libraries'][name]]
        need(len(identical)==(0 if k=='compat'else 2),'independent links')
        need(set(cal)==set(original)=={name+'.json'for name in expected},'closed process set')
        for name,action in expected.items():
            key=name+'.json'
            entry,raw=cal[key]
            e=json.loads(entry)
            pre=json.loads(original[key][0])
            boot=name=='bootstrap'
            need(e['command']==action and e['exit']==0 and e['development'] is (not boot) and
                 e['receiver_source']==b['source'] and e['fixture_source']==old['source'] and not e['production'],'process')
            need(e['program_sha256']==b['helper'if boot else'cli']['sha256'],'actual program')
            need(e['output_bytes']==len(raw.encode()) and e['output_sha256']==sha(raw),'actual output')
            need([e[t]for t in ('input_bytes','input_sha256')]==[pre[t]for t in ('input_bytes','input_sha256')],'input')
            if not boot:need(raw==original[key][1],'exact CLI')
            else:
                h=json.loads(raw)
                need(h==dict(json.loads(original[key][1]),source=b['source'])and
                     h['receiver_height']==h['admissions_by_helper']==0,'fresh H0')
        results[k]=dict(same_rlibs=identical,cli=b['cli'],helper=b['helper'],old_packets_equal=13)
    need(results['compat']['cli']!=results['replica']['cli'],'different builds')
    v=obj('linked169.json')
    need(sha(d['linked169.json'])in event('169capture'),'recapture')
    need(sha(v['caller'])in event('169stock') and '307.29s' in v['caller'],'stock')
    need(v['calibrated_outputs']=={n:[sha(x),sha(y)]for n,(x,y)in cal.items()},'native linkage')
    rows=lambda x:[l for l in x.splitlines()if 'B04_'in l]
    prior=previous['native162stock']
    need(sha(prior['caller'])==v['original'],'control caller pin')
    first,last=rows(prior['caller']),rows(v['caller'])
    need(len(first)==66 and [i for i,(x,y) in enumerate(zip(first,last,strict=True))if x!=y]==v['changes']==[54],'observed stages')
    need(re.sub('remaining_ms=[0-9]+$','',first[54])==re.sub('remaining_ms=[0-9]+$','',last[54]),'duration')
    need(any('B04_FIFTH_REVOKED' in line and 'source_denied=true' in line and 'history_denied=true' in line for line in last),'revoked')
    need(any('prefix_only=false' in line and 'revision=5' in line for line in last),'full terminal')
    rep=json.loads(v['report'])
    control=json.loads(prior['report'])
    text=rep['session_tag']
    need(text!=control['session_tag'] and re.fullmatch('[0-9a-f]{64}',text),'independent session')
    def marker(label,body):return sha(label+'\0'+text+body)
    t=lambda i:cal['task-'+str(i)+'.json'][1]
    a=marker('B04_NEXT',t(3))
    c=marker('B04_RESUME',a+'3'+t(5))
    z=marker('B04_FINISH',c+t(6))
    need(rep==dict(control,session_tag=text,next_binding=a,resume_binding=c,response_binding=z),'report')
    need(rep['outputs']==[dict(index=i,sha256=sha(t(i)),bytes=len(t(i).encode()),action='submit'if i==1 else'packet-status')
                           for i in range(7)],'seven outputs')
    need(json.loads(v['cold'])==[dict(name=n,bytes=1904,sha256=sha(cal['after-'+n+'.json'][1]),active_depth=h)
                                 for n,h in [('prefix',1),('task',0)]],'cold reads')
    need(json.loads(v['verified'])==dict(q,relay_bindings_checked=True),'post CLI')
    return dict(builds=results,fixture=old['source'],receiver=public['dest'],hepta=obj('join151-published.json')['dest'],
        ordinary_runs_new_receiver=1,registry_packages=90,files_per_registry=4735,equal_cli_outputs_per_run=13,
        calibrated_only_runs=2,stock_matching_markers=65,stock_changed_marker=54,linked_claims=1,
        production=False,external_adoption=False,task_active_depth=0,release=False)
if __name__=='__main__':print(json.dumps(verify(load()),ensure_ascii=False,indent=2,sort_keys=True))
