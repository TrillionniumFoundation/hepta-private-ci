"""Static cross-checks on finite numerical artifacts. No archive code or SQL execution."""
from pathlib import Path
import hashlib,io,math,tarfile,zlib,json,re,argparse
import numpy as np
def check(x):
    if not x:raise ValueError('archive identity or numerical invariant')
def sha(b):return hashlib.sha256(b).hexdigest()
def tgz(read,k):
 b=read(k)
 de=zlib.decompressobj(wbits=31);raw=de.decompress(b,33554432)
 check(de.eof and not de.unused_data and not de.unconsumed_tail)
 return tarfile.open(fileobj=io.BytesIO(raw),mode='r:')
import zipfile
def parts(read,k):
 with tgz(read,k)as t:
  for i,f in enumerate(t):
   if i>=1024 or f.size>2**21:raise ValueError('limit')
   if f.isfile()and not f.sparse:
    n=Path(f.name).name
    if re.fullmatch('[A-Za-z0-9_.-]+',n)and not re.search('secret|private|hidden|held|test|label|log|system|credential|crash|token|account|personal|key',n,re.I):
     if n.endswith(('_selected.npz','_dev_predictions.npz'))or n=='artifact.json':yield n,t.extractfile(f).read()
import numpy as np
def numeric(b,field):
 with zipfile.ZipFile(io.BytesIO(b))as z:
  files=[f for f in z.infolist()if f.filename==field+'.npy']
  if not(len(files)==1 and files[0].file_size<=262144 and files[0].compress_type in (0,8)):raise ValueError('npy')
  arr=np.load(io.BytesIO(z.read(files[0])),allow_pickle=False)
  if arr.dtype.kind not in 'fiu'or not np.isfinite(arr).all():raise ValueError('finite')
  return arr
def numerics(read):
    contents={};alias=set()
    for i in range(8832,8838):
        for name,b in parts(read,'P'+str(i)):
            if name.endswith(('_selected.npz','_dev_predictions.npz')):
                contents[sha(b)]=b
                if name=='qvi_anchored_271_dev_predictions.npz':alias.add(sha(b))
    base=json.loads(read('R12181'));archive=json.loads(read('R12180'))
    check(not base['official_test_loaded'])
    check({sha(read('P'+str(i)))for i in range(8833,8838)}=={x['sha256']for x in archive})
    predictions={};correct={};models={};hashes={}
    for data in base['models']:
        k=(data['arm'],data['seed'])
        correct[k]=data['correct']
        keys=data['artifacts']
        h=keys['dev_predictions.npz']['sha256'];hashes[k]=h
        predictions[k]=numeric(contents[h],'logits');models[k]=contents[keys['selected.npz']['sha256']]
    extended=json.loads(read('R12179'))
    check(sha(read('P8832'))==extended['public_archive_sha256'])
    extras=json.loads(read('R12178'))['records']
    disagree={}
    for row in extras:
        label,seed=row['arm'],row['seed'];k=(label,seed)
        ref=next(q for q in extended['models']if q['model_id']==label+'_'+str(seed))
        predictions[k]=numeric(contents[ref['prediction_sha256']],'logits')
        models[k]=contents[ref['model_sha256']];correct[k]=row['correct']
        qvi=('qvi_anchored',seed);pair=row['paired_with_qvi_anchored']
        n=int((predictions[k].argmax(1)!=predictions[qvi].argmax(1)).sum())
        check(pair['qvi_prediction_sha256']==hashes[qvi] and n==pair['prediction_disagreements'])
        check(correct[k]-correct[qvi]==pair['control_only_correct']-pair['qvi_only_correct'])
        disagree.setdefault(label,[]).append(n)
    check(len(predictions)==len(models)==21 and all(z.shape==(1495,10)for z in predictions.values()))
    trunk={}
    for (arm,seed),b in models.items():
        if arm not in ('qvi','qvi_anchored'):continue
        prefix='core.' if 'anchored'in arm else ''
        fields=['input','bias','raw_gains','links','initial_boundary','readout','offset']
        total=sum(numeric(b,prefix+f).size for f in fields)
        check(total==166)
        if prefix:
            scale=numeric(b,'scale');check(scale.shape==(8,)and np.all(scale>0))
            trunk[str(seed)]=[float(min(scale)),float(max(scale))]
    stats={}
    for key in ('qvi','qvi_anchored'):
        parent='P1310'if key=='qvi'else 'P1309'
        y=np.frombuffer(read(parent),dtype='<f8',offset=16).reshape(1495,10)
        scores=predictions[key,271].astype(float)
        gap=np.diff(np.sort(y,axis=1)[:,-2:],axis=1)[:,0]
        norm=float(abs(y-scores).max())
        check(np.all(gap>2*norm))
        stats[key]=dict(maximum_error=norm,median_gap=float(np.median(gap)),
            argmax_changes=int((y.argmax(1)!=scores.argmax(1)).sum()),
            differently_decoded_rows_for_alternate_same_name=sorted(int((numeric(contents[oid],'logits').argmax(1)!=y.argmax(1)).sum())for oid in alias)if key!='qvi'else[])
    summary={a:[correct[a,i]for i in (271,577,911)]for a in sorted(set(k for k,s in correct))}
    return dict(hashes_for_models_and_predictions=len(models)*2,
          development_correct_from_records=summary,
          disagreements_recomputed=disagree,native_oracle_comparison=stats,
          nonlinear_anchors_scale_ranges=trunk,archive_success_reports=[v['scientific_success']for v in archive],
          labels_parsed=False)
from fractions import Fraction as F
def transfer(read):
    published=read('R12843');x=json.loads(published);tr=json.loads(read('R605'))
    check(next(b for n,b in parts(read,'P8857')if n=='artifact.json')==published)
    pkg=read('P8857')
    check(sha(pkg)==tr['archive_sha256']and len(pkg)==tr['archive_bytes']and x['artifact_identity']==tr['artifact_identity'])
    check(not x['interface']['dense_stem_integrated'] and not x['interface']['external_action_authority'])
    for k in ('R12841','R12842','R12848'):
        v=json.loads(read(k))
        check(v['parameter_identity']==x['parameter_identity']and v['published_artifact_identity']==x['artifact_identity'])
        check(v['passed']and v['optimizer_steps']==v['gpu_weight_updates']==0)
        if k!='R12848':
            check(v['actual_sqlite_checkpoint_continued'] and v['historical_parameter_bytes_restored'])
            check(v['declared_price_edit']==[0,.125,.03125,.0625])
            check(v['physical_state_retained_on_adoption_and_rollback'])
    spec=x['skill']['spec'];Q=2**24
    price=[F(row[63])for row in x['bank']['weights']]
    check(len(price)==4)
    cost=[];wrong=[];M=[];D=[]
    for i,act in enumerate(x['interface']['action_profiles']):
        d=spec['duration'][i];check(d==act['duration'])
        t=round(d*Q);e=t*act['power'];r=round(act['resource']*Q)
        def dot(z):
            return float(sum(a*b for a,b in zip(price,[Q,t,z,r]))/Q)
        cost.append(dot(e));wrong.append(dot(round(d*act['power']*Q)))
        u,w=spec['rates'][i];s=-math.expm1(-(u+w)*d)/(u+w)
        T=np.array([[1-u*s,u*s],[w*s,1-w*s]])
        M.append(np.stack([T*h for h in np.array(spec['emission']).T]))
        D.append(math.exp(-d*spec['discount_rate']))
    check(cost==spec['cost'])
    M=np.array(M);reward=np.array(spec['gross_utility'])-np.array(cost)[:,None]
    tables=x['skill']['tables']
    def table(n):
        t=tables[n]
        return np.array(t['values']).reshape(t['shape'])
    matrix_error=float(np.max(abs(M.flatten()-np.array(x['skill']['event_weights']['values']))))
    check(matrix_error<1e-14)
    counts=[];errs=[];mismatch=0;branches=0
    for stopped in (False,True):
        prev=None;previous_costs=[];ns=[];error=0.
        for j in range(4):
            if stopped:
                layer=x['budget_policies']['levels'][j]
                actions,children,alpha=[layer[s]for s in ('actions','children','alpha')]
                ledger=[F(int(c['numerator']),int(c['denominator']))for c in layer['costs']]
            else:
                actions,children,alpha=[table(s+'_'+str(j))for s in ('action','children','alpha')]
            count=1 if not j else int(stopped)+2*len(prev)**2
            check(len(actions)==len(children)==len(alpha)==count)
            ns.append(count);seen=set();calc=[];prices=[]
            for k,(a,pair) in enumerate(zip(actions,children)):
                a=int(a);left,right=map(int,pair);seen.add((a,left,right))
                if a in (-1,2):
                    check((stopped and a==2 or not j and a==-1)and left==right==-1)
                    y=np.zeros(2);bound=F(0)
                else:
                    check(j>0 and a in (0,1) and 0<=left<len(prev) and 0<=right<len(prev))
                    y=reward[a]+D[a]*(M[a,0]@prev[left]+M[a,1]@prev[right])
                    bound=F(cost[a])+max(previous_costs[left],previous_costs[right])
                calc.append(y);prices.append(bound)
                if stopped:check(bound==ledger[k])
            check(len(seen)==count);prev=np.array(calc);previous_costs=prices
            error=max(error,float(np.max(abs(prev-np.asarray(alpha)))))
        counts.append(ns);errs.append(error);check(error<2e-13)
    for i in range(4):
        for j in range(4-i):
            one=Q*(i*F(cost[0])+j*F(cost[1]));other=Q*(i*F(wrong[0])+j*F(wrong[1]))
            mismatch+=int(math.ceil(one)!=math.ceil(other));branches+=1
    return dict(complete_transfer_bytes=len(pkg),prices=cost,alternative_rounding=wrong,event_entry_abs_error=matrix_error,
          vectors_per_horizon_without_and_with_stop=counts,maximum_alpha_error=errs,
          ledger_entries=sum(counts[1]),tested_cost_totals=branches,fresh_integer_q24_budget_crossings=mismatch,
          upstream_reports_matching=3,upstream_events=v['event_count'],profile_mismatches=v['profile_mismatches'],
          live_provider_replayed=False)

OBJECTS=[["P8830",18829,"efb7a7e9eeb7b6a8d7acbaffef06b42931b75821c1d561e90d0d6730e54eae9a"],["P8831",32282,"b9807960639ebc84009c3fd8f4a8f00554f8a892c071c4fd50b35de72d3eedb2"],["P8832",1011224,"23330a0dc3cecdf597ef0b5f671b883ef98d08308167ab8ef1a8005ccb3a9b80"],["P8833",283778,"6c7d1f8c118305212db55db0c2a7e2e8665d8a2d0747cf47db4ca44a35d55499"],["P8834",287343,"1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6"],["P8835",360697,"1b2d923b1c975e6aedb57f1d49e3a48cc7bfec45560fd52b2f20e78c927637db"],["P8836",511551,"20695b45a7dfb41cfd1a14327dd5e1ac50ef642ff3b400547bd0121d5bc1d5bb"],["P8837",511467,"e4b52df6d266ad2b9a6fbf0e6c4dcec39b42f98be71d8488b0ebd977b95bbba2"],["P8838",24761,"cb8ace5d7f0360f8d182a0e6729d5d523d159b38bb8bd2769c94e6c1a1571b08"],["P8839",995200,"c1306748d57aee60c0907c8027a2c32b32642941a8502f84423f38db24b31ac2"],["P8840",11386,"fe688e01490ef05b40ecb324c8105fb9978ff77fca242f7948cade2e7af4afc1"],["P8857",194846,"7971049e1e25800d5aae7ca4a0d2569aea5f1f38bee8bda7a0bc441e1e1c6690"],["P8860",6650,"443d9e49f75ea946b0a65baeadfdd016e95d48757ca0b4b6230433b2af995542"],["P8861",8690,"f992047a2dc617447349d342bfc467c1dfaf568b472b6fab744894634d857556"],["P10428",13808,"0b56a2672b3a5a919820c863baeb8d9193416ab4a68b9951c127c56740ce1999"],["P10435",13720,"a8a351deb6c9116848c781fc03bf3a92cde5bdb9eb624e9cfc91495450035d67"],["P10447",13720,"608ae33d57fbecf8db52113b28debc52f965b05e35944da10fcddc683d5d1e5b"],["P10482",15096,"57ccd03088c656060c4e6a1080bc02e542e3a67bf52d08e362241d7613fe2b4c"],["P10493",46488,"a9e7bf27200855c30ce64b959223c9b9ca5be02ffd3c8e5cf0472f6c0d7d9d33"],["P10564",2832,"49aa67c5cedad26a104f0930b88e86b57d0328333a6aebcc703f49d2c0e5510b"]]
def run(ids,cache):
    def read(k):
        oid=ids[k];f=cache/oid
        check(re.fullmatch('[a-f0-9]{40}',oid)and not f.is_symlink()and f.is_file()and f.stat().st_size<=2**20)
        b=f.read_bytes()
        check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
        return b
    new=0;elf=0
    for k,n,h in OBJECTS:
        b=read(k);check(len(b)==n and sha(b)==h)
        if int(k[1:])>=10428:
            check(b[:4]==b'\x7fELF')
            elf+=1
        new+=n
    publication=json.loads(read('R12187'))
    check(not publication['official_test_data_included'])
    check(len(OBJECTS)==20 and elf==6)
    return dict(new_payloads=len(OBJECTS),new_bytes=new,elf_identity_only=elf,
           missing_P1239_manifest_entries_only=len(publication['files']),
           QVI=numerics(read),transfer=transfer(read))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    a=p.parse_args()
    print(json.dumps(run(json.loads(a.index.read_text()),a.cache),indent=1,sort_keys=True))
