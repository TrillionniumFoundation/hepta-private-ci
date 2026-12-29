"""Project selected frozen outputs, without importing upstream scripts or loading models."""
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256, sha1
from itertools import product,chain
from zipfile import ZipFile
import ast,base64,fnmatch,gzip,io,json,math,re,struct,zlib

ROOT=Path(__file__).resolve().parent.parent
W='.github/workflows/hcsn-numerics.yml'
Q='tools/hcsn/qualification_20261229/'
D='research/cell_system_review_20261229/'
C=D+'ci_input_v2/'
A=D+'assessment_summary_v2/'
M=D+'moment_risk_v2/'
E='experiments/multimodal_output_portfolio/'
PR=E+'residual_controller_20261229/'
PM=E+'moment_ndu_risk_20261229/'
P=ROOT/'local443'
def ck(condition,key):
    if not condition:raise ValueError(key)
def sha(raw):return sha256(raw).hexdigest()
def canon(d):return json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def info(b):return dict(bytes=len(b),sha256=sha(b))
def dump(raw):return base64.b64encode(zlib.compress(raw,9)).decode()
def wire(values):return struct.pack('>'+str(len(values))+'d',*values)
def indices(n):
    b=(ROOT/f'local{n}/index.json').read_bytes()
    if n==443:ck(sha(b)=='5b6bd0a34834c29f8bb44aa7c8dbafc02559334b2a7810bc829c4a189caea1ba','new index')
    entries=json.loads(b)
    if isinstance(entries,dict):entries=entries['files']
    if n==359:entries+=json.loads((ROOT/'local359/numerical.json').read_bytes())
    return {x['path']:(x['size'],x['sha']) if isinstance(x,dict) else x for x in entries if isinstance(x,dict)} | {x[0]:(x[2],x[1]) for x in entries if not isinstance(x,dict)}
indices_by_source={n:indices(n) for n in (443,431,420,396,388,379,364,359)}
seen=set()
def read(k,n=443):
    p=ROOT/f'local{n}'/k
    b=p.read_bytes()
    g=sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()
    ck(indices_by_source[n][k]==(len(b),g),'blob '+k)
    if n==443:seen.add(k)
    return b
def obj(k,n=443):return json.loads(read(k,n))
def identified(k,pin):
    for n,records in indices_by_source.items():
        if k in records and sha(read(k,n))==pin:return True
    if k=='research/hcsn_rollover_theta_20261229/torch_qualification/stderr.log':
        previous=obj('research/hcsn_rollover_theta_20261229/REMOTE_FILE_VERIFICATION.json',431)
        row,=[x for x in previous['files'] if x['path']==k]
        ck(row['matches'] and row['git_blob']==row['remote_git_blob']==sha1(b'blob 0'+bytes([0])).hexdigest(),'zero-byte receipt')
        return pin==row['sha256']==sha(b'') and (ROOT/'local364'/k).read_bytes()==b''
    return False

def manifest(folder):
    is_ci=folder==C
    m=obj(folder+('EVIDENCE_MANIFEST.json' if is_ci else 'SOURCE_MANIFEST.json'))
    rows=m.get('entries',m.get('files'))
    if is_ci:
        rows=[dict(path=folder+k,**v) for k,v in rows.items()]
        gz=obj(folder+'PACKAGING.json')['artifacts']
        ck(len(gz)==2,'archive count')
    for r in rows:
        k=r['path']
        if k in indices_by_source[443]:blob=read(k)
        else:
            ck(is_ci,'only compressed CI outputs')
            blob=gzip.decompress(read(k+'.gz'))
        ck(info(blob)=={x:r[x] for x in ('bytes','sha256')},'manifest '+k)
    return len(rows)

def execution(folder,base):
    is_ci=folder==C
    is_actor=folder==A
    f=folder+base+'/'
    record=obj(f+('COMMAND_RECEIPT.json' if is_actor else 'EXECUTION.json'))
    ck(record['returncode' if is_ci else 'exit_code']==0,'outcome')
    if is_ci:ck(record['source_freeze_sha256']==sha(read(C+'SOURCE_FREEZE.json')),'freeze')
    if is_actor:
        ck(record['sources_before']==record['sources_after'],'unchanged reader')
        for path,s in record['sources_before'].items():ck(sha(read(path))==s,'reader')
        for stream in ['stderr','stdout']:ck(sha(read(f+stream+'.txt'))==record[stream+'_sha256'],'command stream')
    if folder==M:
        for k,v in record['source_sha256_before_execution'].items():ck(info(read(k))==v,'numerical sources')
        for k,v in record['streams'].items():ck(info(read(f+k))==v,'numerical receipts')
    if base.endswith(('unit_tests','unit_v2_run1','001-regression')):
        text=read(f+('stderr.txt' if is_actor else 'stderr.log')).decode()
        n=int(re.search(r'Ran (\d+) tests',text)[1])
        ck(text.strip().endswith('OK') and text.count('... ok')==n,'successful unit tests')
        return n
    return 0

def hits(code,keys):
    patterns=re.findall("^      - '([^']+)'",code,re.M)
    sparse=re.findall('^            ((?:tools|research)/[^ ]+?)$',code,re.M)
    return [sum(1<<i for i,k in enumerate(keys) if f(k)) for f in
            (lambda k:any(k.startswith(p+'/') for p in sparse),lambda k:any(fnmatch.fnmatchcase(k,p) for p in patterns))]

def qualify():
    old=read(W,431).decode()
    new=read(W).decode()
    driver=read(Q+'run_cpu.py').decode()
    module=read(Q+'renewal_inputs.py')
    registered=next(ast.literal_eval(a.value) for a in ast.parse(module).body if isinstance(a,ast.Assign) and a.targets[0].id=='REQUIRED_PATHS')
    executed=next(ast.literal_eval(a.value) for a in ast.walk(ast.parse(driver)) if isinstance(a,ast.Assign) and isinstance(a.targets[0],ast.Name) and a.targets[0].id=='paths')
    executed=['tools/hcsn/'+k for k in executed]+['tools/parameter_field/observable_readout.py']
    ck(sum(1 for k in registered if k.startswith('research/'))==37,'prior research group')
    ck(len(set(registered))==39 and len(set(executed))==27 and not set(executed)&set(registered),'distinct manifests')
    ck('unittest discover' in new and '--renewal-risk-only' not in new and 'receipt_matches(' in driver,'full mode')
    ck('timeout-minutes: 15' in new and 'timeout=180' in driver and 'retention-days: 30' in new,'limits')
    freeze=obj(C+'SOURCE_FREEZE.json')
    after=obj(C+'POST_EXECUTION.json')
    ck(after['source_unchanged'] and after['source_freeze_sha256']==sha(read(C+'SOURCE_FREEZE.json')),'source freeze')
    for k,row in freeze['owned_source'].items():
        ck(info(read(k))==row and row['sha256']==after['source_after_sha256'][k],'as run')
    unit=execution(C,'attempts/001-regression')
    execution(C,'attempts/002-renewal-risk-only')
    f=C+'attempts/002-renewal-risk-only/results/'
    pre=obj(f+'INPUT_PREFLIGHT.json')
    s=json.loads(gzip.decompress(read(f+'SUMMARY.json.gz')))
    raw=gzip.decompress(read(f+'renewal_risk.json.gz'))
    z=json.loads(raw)
    ck(sha(raw)==after['new_run']['result_sha256'] and s['selection']=='renewal_risk_only' and s['github_sha'] is None,'local selection')
    ck(s['input_preflight']==pre and pre['passed'] and pre['preflight_sha256']==sha(module) and not pre['errors'],'preflight')
    sec=s['sections']['renewal_risk']
    ck(sec['result']==z and sec['passed'] and s['all_sections_passed'] and sec['required_input_binding_passed'] and len(s['sections'])==1,'risk result')
    origin=pre['path_set_origin']
    historic=read(origin['path'],431)
    ck(sha(historic)==origin['sha256'],'previous registered local risk')
    loc=json.loads(historic)
    maps=[pre['observed_sha256'],z['frozen_before_sha256'],z['frozen_after_sha256'],loc['frozen_before_sha256']]
    ck(all(x==maps[0] for x in maps) and set(maps[0])==set(registered),'four equal input sets')
    inputs=s['source_sha256']
    ck(set(executed)==set(inputs) and all(identified(k,d) for k,d in (inputs|maps[0]).items()),'referenced raw bytes')
    b=(ROOT/'src436/18131757996.zip').read_bytes()
    ck(sha(b)=='cdd597014bdb47855e67074d812c00deca55f6b679a3fcc3bb30d0b3e7b319e5','P436')
    with ZipFile(io.BytesIO(b)) as archive:
        old_ci=json.loads(archive.read('SUMMARY.json'))
        ci=json.loads(archive.read('renewal_risk.json'))
    ck(ci==old_ci['sections']['renewal_risk']['result'] and ci['frozen_before_sha256']==ci['frozen_after_sha256'],'prior results')
    ck(ci['frozen_before_sha256'].items()<=maps[0].items(),'subset')
    ck(ci['source_sha256']==loc['source_sha256']==z['source_sha256'],'qualifier pin')
    older=old_ci['source_sha256']
    ck(set(executed)-set(older)=={Q+'renewal_inputs.py'} and {k for k in older if inputs[k]!=older[k]}=={Q+'run_cpu.py'},'wrapper only')
    idrows=[]
    for rec in (loc,ci,z):
        ck(rec['checked']==rec['passed']==len(rec['checks'])==1550 and rec['all_checks_passed'],'count')
        ck(all(x['passed'] and 0<=x['error']<=x['tolerance'] and not x['nonfinite_error']for x in rec['checks']),'row outcomes')
        idrows.append(sha(canon([{k:v for k,v in r.items()if k!='error'} for r in rec['checks']])))
    ck(len(set(idrows))==1 and loc['checks']==z['checks'],'numeric row identity')
    return dict(tests=unit,scope=s['selection'],ci_execution=False,freeze=freeze['base_main'],env=z['environment'],
        hashes={k:val['sha256'] for k,val in freeze["owned_source"].items()},groups=[len(older),len(inputs),len(registered)],
        source_paths_v3=hits(old,sorted(older)),source_paths_v4=hits(new,sorted(inputs)),
        required_paths_v3=hits(old,registered),required_paths_v4=hits(new,registered),
        before_after_registry=[sha(canon(m)) for m in maps],
        previous_set=sum(1<<i for i,k in enumerate(registered)if k in ci["frozen_before_sha256"]),
        masks={key:sum(1<<i for i,k in enumerate(registered)if key in k) for key in ['stochastic_renewal_','research/']},
        extra_hits=hits(new,[PR+'assessment_summary_v2.py',PM+'moment_risk_v2.py']),
        old_elapsed=ci['elapsed_seconds'],elapsed=z['elapsed_seconds'],identities=idrows,
        old_local_errors_sha=sha(wire([x['error'] for x in loc['checks']])),
        errors=[dump(wire([x['error'] for x in rec['checks']])) for rec in (ci,z)],
        tolerances=dump(wire([x['tolerance']for x in z['checks']])))

def actor():
    count=execution(A,'unit_tests')
    execution(A,'actual_run')
    prefix=A+'actual_run/output/'
    s=obj(prefix+'SUMMARY_V2.json')
    r=obj(prefix+'RUN_RECEIPT_V2.json')
    ck(sha(read(prefix+'SUMMARY_V2.json'))==r['summary_sha256'] and r['reader_sha256']==sha(read(PR+'assessment_summary_v2.py')),'reader pins')
    ck(r['summary_completed'] and r['scientific_executions']==0,'output only')
    pairs={k:read(r['source'][k],431) for k in ('assessment','actor_evaluation')}
    ck({k:info(b) for k,b in pairs.items()}==r['inputs'],'actor and raw metrics')
    x=json.loads(pairs['assessment'])
    ck(x['execution_complete'] and x['heldout_contexts']==x['known_regression_index']==36,'complete arrays')
    def vector(archive,name,shape):
        obj=archive.read(name+'.npy')
        ck(obj[:8]==b'\x93NUMPY\x01\x00','NPY version')
        offset=10+int.from_bytes(obj[8:10],'little')
        header=ast.literal_eval(obj[10:offset].decode('ascii').strip())
        ck(header==dict(descr='<f8',fortran_order=False,shape=shape),'scalar types')
        arr=struct.unpack('<'+str(math.prod(shape))+'d',obj[offset:])
        ck(all(math.isfinite(x) for x in arr),'finite values')
        return arr
    with ZipFile(io.BytesIO(pairs['actor_evaluation'])) as a:
        contexts=vector(a,'contexts',(37,3))
        raw,post=[vector(a,k+'_observed_root_budgeted_gap',(4,37)) for k in ('raw','refined')]
    expected=list(product((.375,.875,1.25,1.875),(.27,.52,.73),(.03,.13,.28)))+[(1.,.35,.15)]
    ck(contexts==tuple(chain.from_iterable(expected)),'context matrix')
    ck(min(raw+post)>=0 and x['training_sha256']==s['training_sha256'],'gaps and training reference')
    rows=[]
    ck(len(x['seeds'])==len(s['seeds'])==4,'seed count')
    for i,(a,b) in enumerate(zip(x['seeds'],s['seeds'])):
        ck(a['seed']==b['seed']==291201+i and a['weight_sha256']==b['weight_sha256'],'row keys')
        f=a['refinement']
        ck(len(f)==37,'all contexts')
        gaps=raw[37*i:37*i+36]
        ck(math.isclose(a['raw_mean_gap'],math.fsum(gaps)/36,rel_tol=0,abs_tol=1e-12) and a['raw_max_gap']==max(gaps),'heldout')
        mask=target=opt=0
        for j,t in enumerate(f):
            ix=i*37+j
            if t['triggered']:
                mask|=1<<j
                if t['target_passed']:target|=1<<j
                if t['optimizer_success']:opt|=1<<j
                ck(abs(t['observed_gap']-post[ix])<=1e-12 and (t['observed_gap']<=1e-5)==t['target_passed'],'duplicate')
        ck(a['raw_failed_contexts']==[j for j in range(36)if mask>>j&1],'held-out indices')
        rows.append([mask,target,opt,a['raw_primary_gate_passed'],a['refinement_target_failures'],b['heldout']['triggered'],b['known_regression']['triggered']])
    ck(s['source_all_raw_primary_gates_passed']==r['source_all_raw_primary_gates_passed']==x['all_raw_primary_gates_passed'] and
       s['all_triggered_refinement_targets_passed']==r['all_triggered_refinement_targets_passed'],'gates')
    return dict(source=r['source']['commit'],inputs=r['inputs'],unit=count,executions=r['scientific_executions'],
                values=dump(wire(raw+post)),records=rows,trigger=s['trigger_observed_gap_above'],target=s['target_observed_gap_at_most'],
                totals=[[s[k][j] for j in ('items','triggered','target_passed','target_failed','optimizer_failed')]
                        for k in ('heldout','known_regression','combined')],raw_pass=s['source_all_raw_primary_gates_passed'],
                summary_pass=s['all_triggered_refinement_targets_passed'])

def moment():
    unit=execution(M,'unit_v2_run1')
    execution(M,'v1_reproduction')
    execution(M,'compatibility_v2_run1')
    old=obj(M+'v1_reproduction/stdout.log')
    protocol=obj(M+'PRE_RUN_PROTOCOL.json')
    ck(sha(read(PM+'moment_risk.py',420))==old['source_sha256']==protocol['v1_sha256'],'old scalar')
    ck(old['input']['mean']==1.5e308 and old['result']['value']==old['result']['implicit_residual']=='inf','original example')
    folder=M+'compatibility_v2_run1/'
    summary=obj(folder+'SUMMARY.json')
    ck(summary==obj(folder+'stdout.log') and summary['source_v2_sha256']==sha(read(PM+'moment_risk_v2.py')),'new scalar identity')
    ck(summary['training_steps']==0 and summary['all_passed'] and summary['cases']==summary['passed']==128,'ordinary count')
    schedule=protocol['compatibility']
    digest=sha256()
    packed=bytearray()
    for j,line in enumerate(read(folder+'CASES.jsonl').splitlines()):
        r=json.loads(line)
        b=r['inputs']
        body=canon(b)
        ck(r['inputs_sha256']==sha(body) and r['case']==j and r['passed'],'row')
        digest.update(body+b'\n')
        p,y=[list(map(F,b[key])) for key in ('p','y')]
        ck(len(p)==len(y)==b['events']==schedule['events'][j%4] and b['dt']==schedule['dt'][j%3],'drawing design')
        ck(abs(sum(p)-1)<F(1,10**12) and min(p)>0 and min(y)>=-4 and max(y)<=0,'ordinary input')
        mean=sum(t*x for t,x in zip(p,y))
        var=sum(t*(x-mean)**2 for t,x in zip(p,y))
        for val in [mean,var]:
            packed+=((val*(1<<112))//1).to_bytes(16,'big',signed=True)
        ck(abs(r['v2_value']-r['legacy_value'])==r['legacy_difference'] and
           abs(r['v2_value']-r['brent_value'])==r['brent_difference'],'recorded differences')
        packed+=wire([b['dt'],b['beta'],b['reward'],r['legacy_value'],r['v2_value'],r['brent_value'],
                      r['perturbed_difference'],r['v2_residual']])
    ck(j==127 and digest.hexdigest()==summary['input_sequence_sha256'],'sequence')
    edge=[]
    for item in summary['boundary_examples']:
        v=item['result']
        ck(v['variance']==0 and v['penalty']==0 and v['mean']==item['mean']==v['rhs'],'edge equation')
        edge.append([v['mean'],v['value'],v['implicit_residual']])
    return dict(version=old['source_commit'],unit=unit,reference=old['source_sha256'],new=summary['source_v2_sha256'],
                v1_nonfinite=old['nonfinite_value_and_residual_reproduced'],packed=dump(packed),input_digest=digest.hexdigest(),
                events=schedule['events'],steps=schedule['dt'],limit=[schedule['maximum_legacy_value_difference'],schedule['maximum_brent_difference']],
                maxima=summary['maxima'],boundary=edge,training=summary['training_steps'])

def project():
    man={key:manifest(folder) for key,folder in [('ci',C),('actor',A),('moment',M)]}
    risk=qualify()
    a=actor()
    moment_rows=moment()
    return dict(head="a546cf02c065f827c64e78e4f67b74b3a77018a5",manifest_rows=man,
                touched_indexed_objects=len(seen),index_entries=len(indices_by_source[443]),
                ci=risk,actor=a,moment=moment_rows)

if __name__=='__main__':print(json.dumps(project(),sort_keys=True,indent=2))
