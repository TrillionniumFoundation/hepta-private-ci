"""Independent saved-byte actor-feature audit; no scientific imports."""
import hashlib, io, json, lzma, zipfile
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
P=Path(__file__).resolve().parent
checks=[]
def ck(n,v):
    if not v: raise AssertionError(n)
    checks.append({'name':n,'passed':True})
def sha(b): return hashlib.sha256(b).hexdigest()
def git(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def pubhash(k): return sha(b''.join(len(x).to_bytes(8,'big')+x for x in k))
compressed=(P.parent/'originals_59_failed_prefix.zip.xz').read_bytes()
ck('XZ',sha(compressed)=='27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130')
d=lzma.LZMADecompressor(memlimit=64<<20); raw=d.decompress(compressed,max_length=32<<20)
ck('single XZ',d.eof and not d.unused_data)
ck('ZIP',len(raw)==23360175 and sha(raw)=='ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67')
features,public=defaultdict(list),defaultdict(list)
nodes,tree_pins,source_pins=[],[],[]
mask=bytes.fromhex('0000803f'*4)
z=zipfile.ZipFile(io.BytesIO(raw))
ck('59 names',len(z.namelist())==len(set(z.namelist()))==59)
mb=z.read('ARTIFACT_MANIFEST.json')
ck('manifest',git(mb)=='517e156e99424ebc154893fcdf105968db73d5c2')
man=json.loads(mb); pins={r['name']:r for r in man['files']}
ck('failed state',man['complete'] is False and len(pins)==58)
def read(n):
    r=z.read(n); q=pins[n]
    ck('member '+n,len(r)==q['bytes'] and sha(r)==q['sha256'])
    return r
for name,want in [('source_originals/legacy_model.py','281650ab9c84f747bf87d44b771c5837e12ae51b'),('source_originals/tree.py','ae8ae423f7811f6b896e9da2039fe07a426b9b0f')]:
    r=read(name); ck('source '+name,git(r)==want)
    source_pins.append({'name':name,'bytes':len(r),'sha256':sha(r),'git_blob':git(r)})
for c in range(8):
    name=f'train_candidate/tree_{c:02}.json'; r=read(name); t=json.loads(r)
    ns,ls=t['policy_nodes'],t['leaves']
    ck(f'shape{c}',len(ns)==9 and len(ls)==73 and len(t['payloads'])==76 and len(t['first_branches'])==8)
    ck(f'mask complete{c}',t['requested_modalities']==[True]*4 and t['failure_probability_count']==0 and all(p['structural_complete'] for p in t['payloads']))
    tree_pins.append({'context':c,'video_id':t['video_id'],'name':name,'bytes':len(r),'sha256':sha(r),'git_blob':git(r)})
    st=t['payload_storage']; bb=read(st['bundle']['name']); offsets=st['offsets']
    ck(f'bundle{c}',len(bb)==st['bundle']['bytes'] and sha(bb)==st['bundle']['sha256'] and len(offsets)==76 and offsets[0]==0)
    ps=[]
    for j,p in enumerate(t['payloads']):
        end=offsets[j]+p['bytes']; v=bb[offsets[j]:end]
        ck(f'payload{c}:{j}',end==(offsets[j+1] if j<75 else len(bb)) and sha(v)==p['sha256'])
        ps.append(v)
    root=(bytes.fromhex(ns[0]['state_f32_hex']),mask)
    ck(f'root digest{c}',pubhash(root)==t['initial_public_sha256'])
    keys=[]
    for n,x in enumerate(ns):
        rem=2 if n==0 else 1
        ck(f'node domain{c}:{n}',x['remaining_refines']==rem and x['completed_modalities']==[True]*4 and x['legal_actions']==list(range(5)))
        h=bytes.fromhex(x['state_f32_hex']); ck(f'16words{c}:{n}',len(h)==64)
        e=bytes.fromhex('0000803f00000000' if rem==2 else '0000003f0000003f')
        key=h+e+mask; keys.append(key)
        if n==0: hist=root
        else:
            j=n-1; a=j//2; s=-1 if j%2==0 else 1; stop=ls[1+9*j]
            ck(f'path{c}:{n}',stop['path']==[a,s,'STOP'] and stop['payload_ids'][a]==4+9*j)
            hist=root+(bytes([a]),ps[stop['payload_ids'][a]])
            ck(f'branch digest{c}:{n}',pubhash(hist)==t['first_branches'][j]['public_key'])
        ck(f'node digest{c}:{n}',pubhash(hist)==x['public_history_sha256'])
        features[key].append([c,n]); public[hist].append([c,n])
        nodes.append({'context':c,'video_id':t['video_id'],'node':n,'feature_hex':key.hex(),'policy_f32_hex':x['policy_f32_hex'],'counts':x['integer_counts'],'public_sha256':x['public_history_sha256']})
    ck(f'five local groups{c}',len(set(keys))==5)
    for a in range(4):
        l,r=ns[1+2*a],ns[2+2*a]
        ck(f'sibling feature{c}:{a}',keys[1+2*a]==keys[2+2*a])
        for f in ('policy_f32_hex','integer_counts','normalized_represented_probabilities','legal_actions','completed_modalities'):
            ck(f'sibling {f}:{c}:{a}',l[f]==r[f])
        ck(f'only text public alias{c}:{a}',(l['public_history_sha256']==r['public_history_sha256'])==(a==0))
ck('40 complete feature groups',len(features)==40)
ck('64 complete public groups',len(public)==64)
ck('no crosscontext feature merges',all(len({p[0] for p in g})==1 for g in features.values()))
ck('feature group sizes',sorted(map(len,features.values()))==[1]*8+[2]*32)
ck('public group sizes',sorted(map(len,public.values()))==[1]*56+[2]*8)
mp=P.parent/'same_ce_lp_root_mapping_v1'/'MAPPING.json'; old=mp.read_bytes()
ck('original public matrix',git(old)=='65a2eaf2c33de1966550cf7c0e3637001e1339d6')
m=json.loads(old)
def rat(v): return F(int(v[0]),int(v[1]))
def pair(q): return [str(q.numerator),str(q.denominator)]
def row(k,co,r=F()): return {'kind':k,'rhs':pair(r),'terms':[[i,*pair(q)] for i,q in sorted(co.items()) if q]}
def value(r,u): return sum((F(int(n),int(d))*u[i] for i,n,d in r['terms']),F())
u=list(map(rat,m['baseline_occupancy'])); extra=[]
for c in range(8):
    root=nodes[c*9]['counts']
    for n in range(9):
        reach=F(1) if n==0 else F(root[(n-1)//2],32)
        for b in range(5): ck(f'actual baseline u{c}:{n}:{b}',u[c*45+n*5+b]==reach*F(nodes[c*9+n]['counts'][b],16))
    for a in range(4):
        for b in range(5):
            lo,hi=c*45+(1+2*a)*5+b,c*45+(2+2*a)*5+b
            ck(f'sibling occupancy{c}:{a}:{b}',u[lo]==u[hi])
            if a>0: extra.append(row('feature_alias',{lo:F(-1),hi:F(1)}))
ck('120 additional rows',len(extra)==120)
strong=json.loads(old); strong['schema']='hepta.fixed677d.feature-raw-matrix.v1'
strong['public_matrix_git']=git(old); strong['equalities']+=extra
ck('raw shape360232392',(len(strong['variables']),len(strong['equalities']),len(strong['greater_equal_inequalities']))==(360,232,392))
for i,r in enumerate(strong['equalities']): ck(f'strong equality{i}',value(r,u)==rat(r['rhs']))
# Reduced w(a,b) is the sum of the two sibling occupancies, not either half.
variables,lift,ru,req,rge=[],[],[],[],[]
for c in range(8):
    off=25*c
    req.append(row('flow',{off+b:F(1) for b in range(5)},F(1)))
    for a in range(4): req.append(row('flow',{off+a:F(-1),**{off+5*(a+1)+b:F(1) for b in range(5)}}))
    for g in range(5):
        for b in range(5):
            i=off+5*g+b; co={i:F(1)}
            variables.append({'index':i,'context':c,'feature_node':g,'action':b})
            if g: co[off+g-1]=F(-1,16)
            rge.append(row('minmass',co,F(1,16) if g==0 else F()))
            ru.append(u[45*c+b] if g==0 else 2*u[45*c+5*(2*g-1)+b])
    for n in range(9):
        for b in range(5): lift.append((off+(0 if n==0 else 5*(1+(n-1)//2))+b,F(1) if n==0 else F(1,2)))
def reduce_row(r):
    co=defaultdict(F)
    for i,n,d in r['terms']:
        j,factor=lift[i]; co[j]+=F(int(n),int(d))*factor
    return row(r['kind'],co,rat(r['rhs']))
for r in strong['greater_equal_inequalities']:
    if r['kind']=='quality':
        rr=reduce_row(r); rr.update(context=r['context'],modality=r['modality']); rge.append(rr)
for i,(j,factor) in enumerate(lift): ck(f'baseline lift{i}',ru[j]*factor==u[i])
for i,r in enumerate(req): ck(f'reduced equality{i}',value(r,ru)==rat(r['rhs']))
for i,r in enumerate(rge): ck(f'reduced inequality{i}',value(r,ru)>=rat(r['rhs']))
for i,r in enumerate(strong['equalities']):
    rr=reduce_row(r)
    if r['kind'] in ('alias','feature_alias'): ck(f'alias lift{i}',rr['terms']==[] and rat(rr['rhs'])==0)
    else:
        p=r['terms'][0][0]; c=p//45; root=rat(r['rhs'])==1
        target=req[5*c+(0 if root else 1+p%45)]; fac=F(1) if root else F(1,2)
        ck(f'flow lift{i}',rr==row('flow',{j:rat([n,d])*fac for j,n,d in target['terms']},rat(target['rhs'])*fac))
for i,r in enumerate(strong['greater_equal_inequalities']):
    rr=reduce_row(r)
    if r['kind']=='minmass':
        col=next(j for j,n,d in r['terms'] if n=='1' and d=='1'); j,fac=lift[col]
        target=rge[j]
        ck(f'minmass lift{i}',rr==row('minmass',{v:rat([n,d])*fac for v,n,d in target['terms']},rat(target['rhs'])*fac))
    else: ck(f'quality rhs{i}',rr['rhs']==r['rhs'])
leaves=[]; objective=[[] for _ in variables]
for l in strong['leaves']:
    j,fac=lift[l['variable']]; rl=dict(l); rl['variable']=j; rl['chance']=pair(rat(l['chance'])*fac)
    ck(f'leaf probability{l["index"]}',ru[j]*rat(rl['chance'])==u[l['variable']]*rat(l['chance']))
    leaves.append(rl); objective[j].append([l['index'],*pair(rat(rl['chance'])/8)])
reduced={'schema':'hepta.fixed677d.feature-reduced-matrix.v1','variables':variables,'equalities':req,
    'greater_equal_inequalities':rge,'baseline_occupancy':list(map(pair,ru)),'all_variables_nonnegative':True,
    'leaves':leaves,'objective_terms_by_variable':objective,'global_context_probability':['1','8'],
    'Q':m['Q'],'center_q32_raw':m['center_q32_raw'],'original_to_reduced_lift':[[i,j,*pair(f)] for i,(j,f) in enumerate(lift)],
    'exponential_coefficients_computed':False,'optimizer_executed':False}
ck('reduced20040232',(len(variables),len(req),len(rge))==(200,40,232))
ck('public v1 unchanged',mp.read_bytes()==old)
ck('XZ unchanged',sha((P.parent/'originals_59_failed_prefix.zip.xz').read_bytes())==sha(compressed))
def save(name,obj):
    out=(json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
    ck('output cap '+name,len(out)<=2*1024*1024)
    with (P/name).open('xb') as f: f.write(out)
    return {'name':name,'bytes':len(out),'sha256':sha(out),'git_blob':git(out)}
written=[save('FEATURE_RAW_MATRIX.json',strong),save('FEATURE_REDUCED_MATRIX.json',reduced)]
source=Path(__file__).read_bytes()
report={'schema':'hepta.fixed677d.feature-policy-independent-data.v1','all_passed':True,
    'source_xz_sha256':sha(compressed),'source_zip_sha256':sha(raw),'failed_manifest_complete':man['complete'],
    'reader':{'bytes':len(source),'sha256':sha(source),'git_blob':git(source)},'fixed_source_pins':source_pins,
    'trees':tree_pins,'public_v1_matrix_git':git(old),'feature_group_count':len(features),'public_group_count':len(public),
    'features':[{'input_f32_hex':k.hex(),'occurrences':v} for k,v in features.items()],
    'public_groups':[{'digest':pubhash(k),'occurrences':v} for k,v in public.items()],
    'nodes':nodes,'outputs':written,'checks':checks.copy(),'check_count':len(checks),
    'model_actor_codec_exp_log_optimizer_ast_calls':0,'new_policy_weights':None,
    'scope':'Fixed677d actor-only class; only32 within-first-action sibling feature collisions. Raw public histories are not merged merely by equal features.'}
rp=save('FEATURE_REPORT.json',report)
print(json.dumps({'all_passed':True,'checks':report['check_count'],'feature_groups':40,'public_groups':64,
    'new_equalities':120,'raw_equalities':232,'reduced_variables':200,'outputs':written+[rp]},sort_keys=True))
