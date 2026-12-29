"""Extract a small numerical and identity projection. No imports from the subject repository."""
from pathlib import Path
from collections import Counter
from zipfile import ZipFile
import ast, base64, fnmatch, hashlib, io, json, re, struct, zlib

R=Path(__file__).resolve().parents[1]
H='tools/hcsn/'
Q=H+'qualification_20261229/'
RUN=Q+'run_cpu.py'
PREF=Q+'renewal_inputs.py'
TEST=Q+'renewal_inputs_tests.py'
WF='.github/workflows/hcsn-numerics.yml'
LIVE='d1d04825be0e59d52fe8798b8df69d61c6bfab30'
ZSHA='0f0ec07b93c3a2f394482d8274f9d62c7110ff1d19e10aa0ea9ede8b8d18ff1d'
def ck(v,subject):
    if not v:
        raise ValueError(subject)
def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
def digest(d): return sha(json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def numbers(v): return base64.b64encode(zlib.compress(struct.pack('>%dd'%len(v),*v),9)).decode()
def identity(b): return [blob(b),len(b),sha(b)]
def record(k,pin):
    b=(R/k).read_bytes()
    ck(sha(b)==pin,k)
    return json.loads(b)
def subset(d,*keys): return {k:d[k] for k in keys}

ci=record('local481/ci481.json','5d1123db6e34f1b0c6455bdcea8ee54d492ae88980ee014b93eeb05f21b6d3b8')
p436=record('work436/projection436.json','b1a9b24864b40bcde93d46999b9add5b66b4d6d52e03bdbe37305abcf6eaf7eb')
p446=record('work446/observed446.json','f0b81173b8eabf580f828c37257fcc7b1f72babfa82d0a290ea6170b02ac3f09')
i446=record('work446/inventory446.json','7c987c55514978065365c3c10b4819af50eec7d60f0ebc708a90d809ce29f88d')
p477=record('work477/projection477.json','08b8d3d4fa85a4e9c3ab7d40803954ee92940fdeef31336874a8bee87c24ce39')
index={}
for n in [359,364,379,388,396,420,431,443,467,481]:
    folder=R/f'local{n}'
    idx=folder/'index.json'
    if n==481:
        ck(sha(idx.read_bytes())=='394df12a4bbcbe45ea12d6341b98c403837e7645a74755f5d86e986244f0663f','exact four files')
    paths=json.loads(idx.read_bytes())
    if isinstance(paths,dict): paths=paths['files']
    if n==359: paths+=json.loads((folder/'numerical.json').read_bytes())
    for x in paths:
        k,g,b=(x['path'],x['sha'],x['size']) if isinstance(x,dict) else x
        index[n,k]=(g,b)
# This legitimate zero-length file is recorded in the full tree list only.
empty='research/hcsn_rollover_theta_20261229/torch_qualification/stderr.log'
index[364,empty]=(json.loads((R/'local364/all.json').read_bytes())[empty],0)
def exact(n,k):
    b=(R/f'local{n}'/k).read_bytes()
    ck(index[n,k]==(blob(b),len(b)),k)
    return b
def locate(k,pin):
    for n in (481,443,431,420,396,388,379,364,359):
        if (n,k) in index:
            b=exact(n,k)
            if sha(b)==pin:
                return [n,*identity(b)]
    raise ValueError('unavailable source '+k)

gates={k:identity(exact(481,k)) for k in [WF,TEST,RUN,PREF]}
for k,n in [(WF,443),(TEST,467),(RUN,443),(PREF,443)]:
    ck(exact(481,k)==exact(n,k),'prior source')
ck(p477['identities']['renewal_inputs_tests.py'][:3]==[gates[TEST][2],*gates[TEST][:2]],'P477 candidate')
for k,label in [(WF,'workflow'),(RUN,'driver'),(PREF,'preflight')]:
    ck(p446['pins'][label]['sha256']==gates[k][2],'P446 pin')
workflow=exact(481,WF).decode()
patterns=re.findall("^      - '([^']+)'",workflow,re.M)
cones=re.findall(r'^            ((?:tools|research)/\S+)$',workflow,re.M)
ck('unittest discover' in workflow and 'run_cpu.py --output' in workflow,'workflow commands')
pathspec=next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(exact(481,PREF))) if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='REQUIRED_PATHS')
testcount=sum(isinstance(n,ast.FunctionDef) and n.name.startswith('test_') for n in ast.walk(ast.parse(exact(481,TEST))))
def included(k):
    return [any(k.startswith(d+'/') for d in cones),any(fnmatch.fnmatchcase(k,f) for f in patterns)]

def archive(path,pin):
    b=(R/path).read_bytes()
    ck(sha(b)==pin,'zip')
    with ZipFile(io.BytesIO(b)) as z:
        ck(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),'zip CRC or duplicate')
        members={k:[len(z.read(k)),sha(z.read(k))] for k in z.namelist()}
        s=json.loads(z.read('SUMMARY.json'))
        if 'input_preflight' in s:
            ck(s['input_preflight']==json.loads(z.read('INPUT_PREFLIGHT.json')),'preflight copy')
        ck(len(re.findall(rb'\.\.\. ok\r?$',z.read('torch.log'),re.M))==4 and z.read('torch.log').rstrip().endswith(b'OK'),'Torch')
        torch_ids=re.findall(rb'^(test_\w+) \(',z.read('torch.log'),re.M)
        ck(len(set(torch_ids))==4,'Torch method count')
        sections={}
        for k,v in s['sections'].items():
            row={a:x for a,x in v.items() if a!='result'}
            if 'result' in v:
                r=json.loads(z.read(k+'.json'))
                ck(digest(r)==digest(v['result']),'embedded result')
                row['result_digest']=digest(r)
                row['flag']=r.get('all_checks_passed')
                row['fields']=len(r)
                if 'checks' in r:
                    row['counts']=[r['checked'],r['passed'],len(r['checks']),sum(c['passed'] is True for c in r['checks'])]
                if k=='hx_readout':
                    row['seconds']=r['cost']['script_body_wall_seconds']
                else:
                    row['seconds']=r['elapsed_seconds']
            sections[k]=row
    return dict(sha=pin,bytes=len(b),members=members,sections=sections,torch_methods=digest([sha(t) for t in torch_ids]),
                **subset(s,'schema','execution','github_sha','python','environment','elapsed_seconds','all_sections_passed')),s

old_ref=p436['ci'][-1]
old,a=archive('src436/18131757996.zip',old_ref['sha'])
new,b=archive('local481/18135484145.zip',ZSHA)
ck(new['github_sha']==LIVE==ci['commit_sha']==ci['ancestor'] and ci['art']['digest']=='sha256:'+ZSHA and new['bytes']==ci['art']['size'],'commit or zip identity')
ck(a['github_sha']==old_ref['commit'] and old_ref['members']==len(old['members']),'old archive')
new['selection']=b['selection']
sources={}
for k,h in b['source_sha256'].items():
    src=locate(k,h)
    sources[k]=[src,a['source_sha256'].get(k),*included(k)]
ck(set(a['source_sha256'])<=set(sources),'retained source list')
ck({q['sha'] for q in p436['workflow']['inputs'].values()}==set(a['source_sha256'].values()),'previous 26')
local_binders=[]
for name,section in b['sections'].items():
    if 'result' not in section: continue
    payload=section['result']
    refs=payload.get('source_sha256',{})
    if name=='hx_readout':
        refs={'tools/'+p['path'].split('/tools/')[-1]:p['sha256'] for p in payload['sources'].values()}
    for k,h in refs.items():
        path=k if k.startswith('tools/') else H+name+'_20261229/'+k
        ck(sources[path][0][-1]==h,'subsection source')
        local_binders.append([name,sorted(sources).index(path)])
pre=b['input_preflight']
origin=pre['path_set_origin']
hist=exact(431,origin['path'])
ck(sha(hist)==origin['sha256']==p446['historical_pin'],'historical result pin')
old_r=a['sections']['renewal_risk']['result']
risk=b['sections']['renewal_risk']['result']
fixed=json.loads(hist)
maps=[fixed['frozen_before_sha256'],fixed['frozen_after_sha256'],pre['observed_sha256'],
      risk['frozen_before_sha256'],risk['frozen_after_sha256'],old_r['frozen_before_sha256'],old_r['frozen_after_sha256']]
ck(maps[0]=={k:h for k,_,h in p446['files']} and set(pathspec)==set(maps[0]) and len(pathspec)==39,'fixed manifest')
ck(all(set(m)<=set(pathspec) for m in maps),'input coverage')
bindings={}
for k in sorted(pathspec):
    ref=locate(k,maps[0][k])
    ck(ref[1]==i446[k] and p477['fixture'][k]==[ref[1],ref[2],True],'historical file')
    # Dictionary encoding preserves any distinct digest without repeating identical entries.
    values=list(dict.fromkeys(m.get(k) for m in maps if k in m))
    bindings[k]=[ref,values,[values.index(m[k]) if k in m else None for m in maps],*included(k)]

def compare(k):
    x=a['sections'][k]['result']
    y=b['sections'][k]['result']
    def norm(d):
        out={name:v for name,v in d.items() if name!='elapsed_seconds'}
        if k=='hx_readout':
            out['cost']={name:v for name,v in d['cost'].items() if name not in
                ('stages_wall_seconds','script_body_wall_seconds','script_body_cpu_seconds','peak_process_rss_native_units')}
        if k=='renewal_risk':
            for key in ('frozen_before_sha256','frozen_after_sha256'):
                out[key]={t:d[key][t] for t in x[key]}
        return digest(out)
    return dict(normalized=[norm(x),norm(y)],changed=sorted(name for name in x.keys()|y.keys() if x.get(name)!=y.get(name)))
comp={k:compare(k) for k,v in b['sections'].items() if 'result' in v}
readout='hx_readout'
costs=[s['sections'][readout]['result']['cost'] for s in (a,b)]
ck(costs[0].keys()==costs[1].keys(),'readout fields')
comp[readout]['cost_changed']=sorted(k for k in costs[0] if costs[0][k]!=costs[1][k])
def result(k): return b['sections'][k]['result']
hx=result('hx_renewal')
theta=result('theta_memory')
read=result(readout)
opp=result('hx_opposed')
ana=result('analytic_target')
grid=ana['fixed_grid']
q=result('positive_weight_q48')
weights=q['integer_weights']
qsha=sha(b''.join(x.to_bytes(6,'big') for x in weights))
ck(qsha==p436['q48']['ci8']['ordered'] and q['input_result_sha256']==sources[H+'analytic_target_20261229/RESULTS.portable_v2.json'][0][3],'historical Q48')
ck(len(grid['predictions'])==len(grid['dates'])==len(grid['closed_form'])==grid['count'],'grid')
ck(all(not c['nonfinite_error'] for c in risk['checks']),'risk numeric observations')
ck(ana['old_files_before_sha256']==ana['old_files_after_sha256'],'analytic frozen records')
metrics=dict(
 hx=dict(reference=subset(hx['hx_reference'],'profiles_requested','admitted','outside_sufficient_domain_or_original_kernel',
          'points_per_admitted_profile','max_scaled_b_F_G_error'),channel=hx['channel_jacobian'],
          frozen=hx['frozen_step']['cases'],sequence=subset(hx['sequence_total_gradient'],'tokens','shared_parameter_columns','maximum_scaled_finite_difference_error')),
 theta=dict(revision=theta['qualification_revision'],updates=theta['gradient_updates'],pretrained=theta['pretrained_models_used'],
            uniform=len(theta['uniform_construction']),windowed=len(theta['windowed_construction'])),
 readout=dict(table=subset(read['feature_contract'],'columns','rows','tokens_per_row','rank'),
              split=subset(read['retained_edit'],'edit_rows','keep_rows','retained_logit_change_norm'),
              operations=subset(read['cost'],'feature_sequences_evaluated','hx_tokens_evaluated'),
              edit=read['retained_edit']['edit_replay']['probability_max_abs_residual'],
              keep=read['retained_edit']['keep_replay']['probability_max_abs_residual']),
 opposed=dict(cases=opp['independent_flow']['cases'],maxima=opp['independent_flow']['maxima'],
              errors={name:numbers([v['scaled_errors'][name] for v in opp['cases']]) for name in opp['independent_flow']['maxima']},
              sequence=subset(opp['sequence'],'tokens','directions','maximum_scaled_error')),
 analytic=dict(revision=ana['qualification_revision'],recorded=grid['metrics']['anchored_analytic']['maximum_absolute_error'],
               mse=grid['metrics']['anchored_analytic']['mse'],count=grid['count'],
               errors=numbers([abs(x-y) for x,y in zip(grid['closed_form'],grid['predictions'])]),
               bank=len(ana['weights']['final_positive']),frozen=len(ana['old_files_after_sha256'])),
 risk=dict(revision=risk['oracle_revision'],grid=len(risk['grid']),mp=len(risk['mpmath']),sequences=len(risk['sequences']),
           errors=numbers([r['error'] for r in risk['checks']]),limits=numbers([r['tolerance'] for r in risk['checks']]),
           local_fp=sha(zlib.decompress(base64.b64decode(p436['risk']['local']['errors']))),
           old_fp=sha(zlib.decompress(base64.b64decode(p436['risk']['ci8']['errors'])))),
 q48=dict(mass=sum(weights),minimum=min(weights),count=len(weights),weight_sha=qsha,scale=q['metadata']['fraction_bits'],
          expected_mass=q['metadata']['integer_mass'],input=q['input_result_sha256'],
          groups=dict(Counter('summary' if i<6 else r['name'].split('_')[0] for i,r in enumerate(q['checks'])))))
rtable=metrics['readout']['table']
rtable['columns']=len(rtable['columns'])
href=metrics['hx']['reference']
href['omitted']=len(href.pop('outside_sufficient_domain_or_original_kernel'))
hseq=metrics['hx']['sequence']
hseq['columns']=len(hseq.pop('shared_parameter_columns'))
oseq=metrics['opposed']['sequence']
oseq['errors']=[d['scaled_error'] for d in oseq.pop('directions')]
metrics['q48']['batches']=[sum(weights[i:i+16]) for i in range(0,len(weights),16)]
metrics['risk']['local_error_changes']=sum(u!=v['error'] for u,v in zip(
    struct.unpack('>1550d',zlib.decompress(base64.b64decode(p436['risk']['local']['errors']))),risk['checks'],strict=True))
ck(len(set(sources)&set(bindings))==0,'disjoint paths')
out=dict(schema='cpu-evidence-v1',reported=dict(commit=ci['commit_sha'],ancestor_distance=ci['distance'],
  runs=[[r['id'],r['name'],r['status'],r['conclusion']] for r in ci['runs']],
  job=[ci['job'][k] for k in ('id','run','job','status','conclusion')],
  steps=[[i,s,v] for i,_,s,v in ci['job']['steps']],art=[ci['art'][k] for k in ('id','size','digest')]),
  archive=new,previous=old,comparisons=comp,required=bindings,inputs=sources,references=local_binders,
  preflight=subset(pre,'schema','required_count','observed_count','errors','passed','preflight_sha256'),
  recorded_test_methods=testcount,controls=gates,workflow=[len(patterns),len(cones)],
  metrics=metrics,prior_zip=[old_ref[k] for k in ('run','job','artifact')],
  previous_failure=p477['archived_run']['run'],previous_test_digest=p477['identities']['renewal_inputs_tests.py'][0])
print(json.dumps(out,sort_keys=True,separators=(',',':')))
