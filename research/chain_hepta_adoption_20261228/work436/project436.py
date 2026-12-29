"""Read-only extraction from fixed source deltas and run records. No project imports."""
from pathlib import Path
from hashlib import sha256, sha1
from io import BytesIO
from zipfile import ZipFile
from collections import Counter
import ast, base64, fnmatch, json, re, struct, zlib

R=Path(__file__).resolve().parents[1]
H='tools/hcsn/'
Q='research/hcsn_rollover_theta_20261229/'
W='.github/workflows/hcsn-numerics.yml'
U=H+'qualification_20261229/run_cpu.py'
D=H+'renewal_risk_20261229/'
Y=H+'positive_weight_q48_20261229/'
A=H+'analytic_target_20261229/'
CI=Q+'ci_qualification/'
M='04ff6e557e95ea0217061eab5fe9c6e21edc96fa'
def ck(v,what):
    if not v:raise ValueError(what)
def sha(b):return sha256(b).hexdigest()
def canon(v):return sha(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def project_env(s):
    return {k:s[k] for k in ('python','numpy','scipy','torch','mpmath','cuda_available') if k in s}
def wire(xs):return struct.pack('>'+str(len(xs))+'d',*xs)
def pack(b):return base64.b64encode(zlib.compress(b,9)).decode()
def binary64(xs):
    ck(len(xs)==2002 and all(t>=0 for t in xs),'grid range')
    return struct.unpack('>2002Q',wire(xs))

source={}
indices={}
for n in (359,364,379,388,396,420,431):
    old=(R/f'local{n}/index.json').read_bytes()
    if n==431:ck(sha(old)=='4c90007f19c2abfa6f0b737a3f97f49880489af68f29681e997ac89ea24c05f1','index')
    records=json.loads(old)
    if isinstance(records,dict):records=records['files']
    if n==359:records+=json.loads((R/"local359/numerical.json").read_bytes())
    for row in records:
        k,g,b=(row['path'],row['sha'],row['size']) if isinstance(row,dict) else row
        indices[n,k]=(g,b)
def raw(n,k,alias=None):
    b=(R/f'local{n}'/k).read_bytes()
    ident=sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
    ck(indices[n,k]==(ident,len(b)),(n,k))
    if alias:source[alias]=[ident,len(b),sha(b)]
    return b
def obj(n,k,alias=None):return json.loads(raw(n,k,alias))
def archive(b,pin):
    ck(sha(b)==pin,'zip identity')
    z=ZipFile(BytesIO(b))
    ck(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),'zip entries')
    s=json.loads(z.read('SUMMARY.json'))
    o=dict(sha=sha(b),bytes=len(b),members=len(z.namelist()),commit=s['github_sha'],
           elapsed=s['elapsed_seconds'],environment={'python':s['python'],**project_env(s['environment'])},
           execution=s['execution'],passed=s['all_sections_passed'],sections={})
    for k,v in s['sections'].items():
        p={j:a for j,a in v.items() if j in ('passed','tests','errors','failures','returncode')}
        if 'result' in v:
            payload=z.read(k+'.json')
            r=json.loads(payload)
            ck(r==v['result'],'separate results')
            p.update(result_sha=sha(payload),flag=r.get('all_checks_passed'))
            if 'checked' in r:
                p.update(checked=r['checked'],passed_rows=r['passed'],row_truth=sum(i['passed'] is True for i in r['checks']))
                ck(len(r['checks'])==p['checked'],'checks')
            if k=='hx_opposed':p['cases']=len(r['cases'])
        o['sections'][k]=p
    return o,s

wf=raw(431,W,'workflow').decode()
driver=raw(431,U,'runner')
tree=ast.parse(driver)
patterns=re.findall("^      - '([^']+)'",wf,re.M)
sparse=re.findall('^            (tools/[^ ]+?|research/[^ ]+?)$',wf,re.M)
paths=[H+k for k in next(ast.literal_eval(x.value) for x in ast.walk(tree) if isinstance(x,ast.Assign) and isinstance(x.targets[0],ast.Name) and x.targets[0].id=='paths')]+['tools/parameter_field/observable_readout.py']
ck('branches: [main]' in wf and 'workflow_dispatch:' in wf and "python-version: '3.12'" in wf,'dispatch')
ck('cpu:' in wf and 'runs-on: ubuntu-24.04' in wf and 'timeout-minutes: 15' in wf,'runner')
ck("timeout=180" in driver.decode() and 'retention-days: 30' in wf,'limits')
deps=dict(re.findall(r'(numpy|scipy|mpmath|torch)==([0-9.]+)',wf))
form=obj(431,CI+'PIPELINE_V3_FORMAT.json','format')
ck(form['exit_code']==0 and form['before_sha256']==form['after_sha256']=={W:sha(wf.encode()),U:sha(driver)},'format')
files=obj(431,Q+'REMOTE_FILE_VERIFICATION.json','manifest')
lookup={v['path']:v for v in files['files']}
ck(len(lookup)==files['matched']==files['checked']==181 and all(v['matches'] and v['git_blob']==v['remote_git_blob'] for v in lookup.values()),'readback')
a=obj(388,CI+'FAILED_CI_52471737049.json','failure_metadata')
b=obj(420,CI+'SUCCESS_CI_20261229.json','success_metadata')
v1,s1=archive(raw(388,CI+'failed_run_52471737049.zip','failure'),a['artifact_sha256'])
v2,s2=archive(raw(420,CI+'success_run_52483398639.zip','success'),b['downloaded_artifact']['sha256'])
v3,s3=archive((R/'src436/18131757996.zip').read_bytes(),'cdd597014bdb47855e67074d812c00deca55f6b679a3fcc3bb30d0b3e7b319e5')
v1['run']=a['run_id'];v2['run']=b['downloaded_artifact']['run_id']
v3.update(run=52490923799,job=162388571644,artifact=18131757996)
ck(v3['commit']==files['commit'] and len(paths)==26 and set(paths)==set(s3['source_sha256']),'executed inputs')
tags='stem_core stem_config stem_tests calibration_kernel rollover_oracle renewal_core renewal_test theta_core theta_test readout_test runner opposed_core opposed_test analytic_core analytic_test bank analytic_result risk_core risk_test risk_protocol risk_revision q_core q_test q_protocol selected_result observable'.split()
bindings={}
for k,label in zip(paths,tags,strict=True):
    h=s3['source_sha256'][k]
    n=next(n for n in (431,420,396,388,379,364,359) if (n,k) in indices and sha(raw(n,k))==h)
    ck(k not in lookup or h==lookup[k]['sha256'],'readback digest')
    bindings[label]=dict(sha=h,blob=indices[n,k][0],size=indices[n,k][1],snapshot=k in lookup,
       push=any(fnmatch.fnmatchcase(k,p) for p in patterns),checkout=any(k.startswith(p+'/') for p in sparse),
       v2=s2['source_sha256'].get(k),v1=s1['source_sha256'].get(k))
# Record symptom and recovery outcomes, without error traces or original stdout.
cloud={}
for n,name,label,which in ((396,'cloud_three_qualification','first','public_result_sha256'),
                            (420,'cloud_analytic_portable','second','raw_and_public_result_sha256')):
    folder=Q+name+'/'
    meta=obj(n,folder+'EXECUTION.json',label+'_execution')
    rec=obj(n,folder+'RESULTS.json',label+'_record')
    ck(meta['artifact_integrity'][which]==source[label+'_record'][2] and meta['source_commit']==rec['source_commit'],'cloud record')
    parts=rec.get('sections') or {'analytic':rec['section']}
    cloud[label]=dict(provider=meta['provider'],state=meta['state'],processor=meta['requested_accelerator'],
          success=meta['outcome']['compute_succeeded'],commit=meta['source_commit'],environment=project_env(meta['environment']),
          stages={k:[v['exit_code'],v['passed']] for k,v in parts.items()})
    if n==396:
        cloud[label]['theta']=parts['theta_r5']['result']['passed']
        cloud[label]['opposed']=len(parts['opposed']['result']['cases'])
    else:colab=parts['analytic']['result']
analyses=dict(local=obj(396,A+'RESULTS.portable_v2.json','analytic_local'),colab=colab,
              ci6=s2['sections']['analytic_target']['result'],ci8=s3['sections']['analytic_target']['result'])
columns=('dates','closed_form','predictions')
grids={};reference=analyses['local']['fixed_grid']
for name,d in analyses.items():
    ck(d['qualification_revision']==2 and d['all_checks_passed'],'R2')
    ck(all(s3['source_sha256'][A+k]==h for k,h in d['source_sha256'].items()),'analytic inputs')
    nums=d['fixed_grid']
    deltas=[x-y for k in columns for x,y in zip(binary64(nums[k]),binary64(reference[k]),strict=True)]
    grids[name]=dict(env=project_env(d['environment']),checked=d['checked'],passed=d['passed'],
       sources=canon(d['source_sha256']),rates=sha(wire(d['weights']['rates'])),positive=sha(wire(d['weights']['final_positive'])),
       grid_sha=[sha(wire(nums[k])) for k in columns],ulps=pack(struct.pack('>6006b',*deltas)))
risk={}
trials=[obj(431,D+'FIRST_ATTEMPT.json','first_risk'),obj(431,D+'archive_second_attempt/RESULTS.failed.json','second_risk')]
risk['first']=[trials[0]['exit_code'],trials[0]['result_written']]
risk['second']=[trials[1]['checked'],trials[1]['passed'],len(trials[1]['failures'])]
first=obj(431,D+'RESULTS.local.v1.json','risk_local')
second=s3['sections']['renewal_risk']['result']
for name,r in [('local',first),('ci8',second)]:
    ck(all(s3['source_sha256'][D+k]==h for k,h in r['source_sha256'].items()),'risk inputs')
    ck(r['frozen_before_sha256']==r['frozen_after_sha256'],'unchanged')
    rows=r['checks']
    ck(r['checked']==len(rows)==r['passed'] and r['all_checks_passed'] and all(x['passed'] for x in rows),'risk counts')
    ck(all(0<=x['error']<=x['tolerance'] and not x.get('nonfinite_error') for x in rows),'risk thresholds')
    risk[name]=dict(frozen=len(r['frozen_before_sha256']),env=project_env(r['environment']),elapsed=r['elapsed_seconds'],
       sources=canon(r['source_sha256']),identity=canon([{k:v for k,v in row.items() if k!='error'} for row in rows]),
       errors=pack(wire([x['error'] for x in rows])))
prev=first['frozen_before_sha256'];new=second['frozen_before_sha256']
ck(set(new.items())<=set(prev.items()) and set(prev)-set(new)=={H+'stochastic_renewal_20261229/'+k for k in ('RESULTS.local.v1.json','qualify.py')},'risk subset')
risk['series']=[['input_contract' if row['name'].startswith('invalid_input_') else row['name'],row['tolerance']] for row in first['checks']]
alphabet=sorted({tuple(item) for item in risk['series']})
risk['symbols']=pack(bytes(alphabet.index(tuple(v)) for v in risk.pop('series')))
risk['series']=alphabet
local=obj(420,Y+'RESULTS.local.v1.json','q48_local')
q={}
for name,d in [('local',local),('ci8',s3['sections']['positive_weight_q48']['result'])]:
    ck(all(s3['source_sha256'][Y+k]==h for k,h in d['source_sha256'].items()),'Q48 sources')
    rows=d['checks']
    ck(all(x['passed'] for x in rows) and len(rows)==d['checked']==d['passed'] and d['all_checks_passed'],'Q48')
    q[name]=dict(env=project_env(d['environment']),elapsed=d['elapsed_seconds'],input=d['input_result_sha256'],
          rates=sha(wire(d['rates_unchanged'])),ordered=sha(b''.join(w.to_bytes(6,'big') for w in d['integer_weights'])),
          canonical=canon({k:v for k,v in d.items()if k not in ('environment','elapsed_seconds')}),
          groups=dict(Counter('summary' if i<6 else z['name'].split('_')[0] for i,z in enumerate(rows))))
q['local']['same_fields']=[k for k,v in local.items() if v==s3['sections']['positive_weight_q48']['result'][k]]
q['seed']=obj(420,Y+'PROTOCOL.json')['random_seed']
p427=(R/'work427/inputs427.json').read_bytes()
native={}
for n in (428,432):
    f=(R/f'recap{n}/native{n}.json').read_bytes()
    s=json.loads(f); pn=json.loads((R/f'work{n}/plan{n}.json').read_bytes())
    ck(s['complete'] and s['agreement']['result_sha256']==pn['numbers']['expected'] and s['fixture']==pn['numbers']['packet'],'reference result')
    native[str(n)]=dict(receipt=sha(f),base=s['upstream'],config=s['config'],weights=pn['numbers']['weights'],
        states=pn['numbers']['states'],agreement=s['agreement'])
f=(R/'recap433/receipt433.json').read_bytes()
s=json.loads(f)
ck(s['complete'] and s['writer']['rc']==s['reader']['rc']==0 and s['control']==s['resumed'],'reopen')
native['433']=dict(receipt=sha(f),base=s['upstream'],config_pin_sha=s['sidecars']['expected.pin']['sha256'],
    frames=len(s['control']),bundle=s['sidecars']['bundle433.bin']['bytes'])
doc=dict(revision=M,index_sha='4c90007f19c2abfa6f0b737a3f97f49880489af68f29681e997ac89ea24c05f1',
   sources=source,workflow=dict(paths=len(patterns),folders=len(sparse),deps=deps,inputs=bindings),
   ci=[v1,v2,v3],other_runs=[[x['run'][k] for k in ('id','head_sha','status','conclusion')] for x in b['runs']],
   cloud=cloud,grids=grids,risk=risk,q48=q,projection427=sha(p427),native=native)
print(json.dumps(doc,sort_keys=True,indent=2))
