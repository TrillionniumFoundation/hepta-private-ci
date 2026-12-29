"""Rerun selected existing business and numerical regression cases on P421, without editing upstream."""
import base64,hashlib,json,runpy,sys,zlib
from pathlib import Path
P=Path(__file__).resolve().parent
S=P if (P/'native421.py').is_file() else P.parent/'bundle431/typed_trace'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,text):
    if not ok:raise ValueError(text)
need(sha((S/'replay424.py').read_bytes())=='cda7952d020725d5d5fa9e7cd923239ef45e2ffd8072c7427a0033fccedfb87d','driver identity')
u=runpy.run_path(str(S/'replay424.py'))
e,d,A,B=(u[k]for k in ('e','d','A','B'))
PROBE='plasticity_allocation_probe'
CASES={'hcsn_qvi_golden':['lower_law_does_not_cross_layers_and_rejected_steps_do_not_mutate'],
       'hcsn_shadow_readout':['shared_graph_digest_does_not_make_physical_and_legacy_rows_interchangeable'],
       PROBE:['oversized_eligibility_projection_is_rejected_without_copying_payload',
              'oversized_feedback_is_rejected_without_copying_payload',
              'oversized_modulator_projection_is_rejected_without_copying_payload']}
PINS={k:list(e['REG'][k][:3])for k in CASES if k!=PROBE}
PINS[PROBE]=['5a9b25cd0a529e665f610207c54aa49561c2bba2',3,sha(''.join(k+': test\n'for k in sorted(CASES[PROBE])).encode())]
def inner(state,params):
    ws,deps=u['latest']['setup'](state,params)
    root=ws/B
    u['prior']['prepare'](state,Path('/orig')/B,root)
    state[B]={}
    lib=e['build'](state[B],ws,'codex_hepta_neuron',{k:v for k,v in deps.items()if k!='pretty_assertions'},True)
    need(state[B]['build']['inputs']==54,'rlib source')
    state['targets']={}
    for name,selected in CASES.items():
        row=state['targets'][name]={'complete':False}
        try:
            src=root/'tests'/(name+'.rs')
            if name==PROBE:
                blob=(P/'allocation476.rs').read_bytes()
                need(not src.exists() and d['gitid']('blob',blob)==PINS[name][0],'test identity')
                src.write_bytes(blob)
            row['blob']=d['gitid']('blob',src.read_bytes())
            need(row['blob']==PINS[name][0],'fixture')
            binary=e['build'](row,ws,name,dict(deps,codex_hepta_neuron=lib))
            listing=d['run'](row,'listing',[str(binary),'--list','--format','terse'],10,root)
            need(len(listing.splitlines())==PINS[name][1] and sha(listing)==PINS[name][2],'registered')
            need(not d['run'](row,'ignored',[str(binary),'--list','--ignored','--format','terse'],10,root),'no ignored')
            out=d['run'](row,'test',[str(binary),'--exact','--test-threads=1','--format','pretty','--show-output',*selected],110,root)
            row['passed']=d['passed'](out,selected,PINS[name][1]-len(selected))
            row['stdout']=out.decode()
            need(sha(binary.read_bytes())==row['build']['image'][1],'image')
            row['complete']=True
        except Exception as exc:e['failed'](row,exc)
    state['final_source']=d['tree'](root/'src')
    need(state['final_source']==state['compiled_source'] and sha(lib.read_bytes())==state[B]['build']['image'][1],'read only')
    state['complete']=all(t['complete']for t in state['targets'].values())
def plan():
    q=json.loads((S/'native424.json').read_bytes())
    need(sha((S/'native424.json').read_bytes())=='7bc16aa03a76ec196e3dacdc82f7a68710cc2b12d154cbb25ed62ff5d784a000','P424')
    seen={(k,n)for k,row in q['targets'].items() for n in row['passed']}
    more={(k,n)for k,choices in CASES.items()for n in choices}
    labels=json.loads((S.parent/'work431/source431.json').read_bytes())['passed']
    need(len(seen)==6 and len(more)==5 and not seen&more,'exact additional labels')
    need({(k,sha(n.encode()))for k,n in seen|more}<={(k,t)for _,k,t,_ in labels},'archived identities')
    return dict(tree=q['compiled_source'],launcher=sha((P/'native476.py').read_bytes()),cases=CASES,registry=PINS,previous=6)
def verify(path):
    spec=plan()
    q=json.loads((S/'native424.json').read_bytes())
    x=json.loads(zlib.decompress(base64.b64decode(path.read_bytes(),validate=True)))
    need(x['complete'] and x['sandbox']['rc']==0 and x['jobs']==1 and x['nice']>=15,'full process')
    for k in ['compiled_source','target_commit','target_plan','final_source','prepared','delta_files','preflight','lock_after','version']:
        need(x[k]==q[k],k)
    need(x['launcher']==spec['launcher'] and x[B]['build']['image']==q[B]['build']['image'],'launcher and image')
    need(x[A]['image']==q[A]['image'] and x['targets'].keys()==CASES.keys(),'infer and cases')
    for k,y in x['targets'].items():
        h,n,listing=PINS[k]
        need(all(y[z]['rc']==0 for z in ('build','listing','ignored','test')) and y['ignored']['stdout_bytes']==0,'runs')
        need(y['blob']==h and y['listing']['stdout_sha']==listing,'source')
        raw=y['stdout'].encode()
        need(sha(raw)==y['test']['stdout_sha'] and y['passed']==d['passed'](raw,CASES[k],n-len(CASES[k])),'tests')
        if k!=PROBE:need(y['build']['inputs_sha']==q['targets'][k]['build']['inputs_sha'],'test files')
    reports=[json.loads(s.split(' ',1)[1])for s in x['targets'][PROBE]['stdout'].splitlines()if s.startswith('HEPTA_ALLOCATION_PROBE ')]
    need({(r['case'],r['payload_bytes'])for r in reports}=={(a,b)for a in ['eligibility_projection','modulator_projection','feedback'] for b in (32768,65536)} and len(reports)==6,'native dimensions')
    need(all(r['refusal_matches'] and r['within_budget'] and 0<=r['largest_request']<=r['requested_bytes']<r['limit_bytes']==16384 for r in reports),'declared limits')
    return dict(tree=spec['tree'],previous_integrations=6,added=5,current_integrations=11,total_archived_integrations=19,
          receipt=sha(path.read_bytes()),cases=CASES,measurements=reports)
if __name__=='__main__':
    if sys.argv[1:]==['--plan']:print(json.dumps(plan(),indent=2,sort_keys=True))
    elif sys.argv[1:2]==['--verify']:print(json.dumps(verify(Path(sys.argv[2])),indent=2,sort_keys=True))
    elif sys.argv[1:]==['inner']:
        state={'complete':False}
        try:inner(state,json.load(sys.stdin))
        except Exception as exc:e['failed'](state,exc)
        print(json.dumps(state,sort_keys=True))
    else:
        need(S==P and len(sys.argv)==3,'existing isolated support')
        x=e['outer'](Path(sys.argv[1]),Path(sys.argv[2]).resolve(strict=True),'native476.py',u['SUPPORT']+['native476.py','allocation476.rs'])
        wire=base64.b64encode(zlib.compress(json.dumps(x,sort_keys=True).encode(),9))
        need(len(wire)<16000,'result size')
        print(wire.decode())
