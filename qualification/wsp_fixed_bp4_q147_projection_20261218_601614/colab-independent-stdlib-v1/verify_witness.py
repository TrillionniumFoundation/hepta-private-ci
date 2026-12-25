"""Stdlib-only exact check of a saved, rejected fixed-B Q147 witness.
No optimization, model forward/backward, policy evaluation or weight edit.
"""
from fractions import Fraction as F
from pathlib import Path
import ast,hashlib,io,json,math,os,resource,struct,sys,time,traceback,zipfile
SM=F(1,2**14);DM=F(1,2**15);RESERVE=F(1,2**32)
START=time.monotonic()
def need(v,msg):
    if not v:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def encode(v):
    if isinstance(v,F):return {'exact':[hex(v.numerator),hex(v.denominator)],'value':float(v)}
    raise TypeError(type(v))
def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,'duplicate JSON key');out[k]=v
    return out
def js(b):return json.loads(b,object_pairs_hook=unique)
def qnorm(a,b):return sum(((x-y)**2 for x,y in zip(a,b)),F(0))
def certified(v):return F(int(v['exact'][0],16),int(v['exact'][1],16))
def npy(b,shape,dtype):
    need(b[:6]==b'\x93NUMPY' and b[6:8] in (b'\x01\x00',b'\x02\x00'),'NPY magic/version')
    start=10 if b[6]==1 else 12
    n=struct.unpack('<H' if b[6]==1 else '<I',b[8:start])[0]
    need(0<n<=4096,'NPY header bound')
    h=ast.literal_eval(b[start:start+n].decode('ascii'))
    need(h=={'descr':dtype,'fortran_order':False,'shape':shape},'fixed NPY schema')
    raw=b[start+n:];count=math.prod(shape);fmt={'<f8':'d','<i8':'q','|b1':'?'}[dtype]
    need(len(raw)==struct.calcsize('<'+fmt)*count,'complete NPY payload')
    if dtype=='|b1':need(set(raw)<={0,1},'canonical bool words')
    values=struct.unpack('<'+fmt*count,raw)
    if dtype=='<f8':need(all(math.isfinite(v) for v in values),'finite binary64 words')
    return values,raw
def npz(b,schema):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        need(len(z.namelist())==len(schema) and set(z.namelist())=={k+'.npy' for k in schema},'exact NPZ members')
        out={}
        for k,(shape,dtype) in schema.items():
            need(z.getinfo(k+'.npy').file_size<200000,'bounded array')
            out[k]=npy(z.read(k+'.npy'),shape,dtype)
        return out
def safetensors(raw):
    need(len(raw)==17592,'complete known model extent')
    n=struct.unpack('<Q',raw[:8])[0];need(0<n<=4096,'model header bound')
    header=js(raw[8:8+n]);spec=[('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,))]
    need(set(header)=={'network.'+k for k,_ in spec},'exact tensor names')
    offset=0;values={};words={}
    for name,shape in spec:
        count=math.prod(shape);row=header['network.'+name]
        need(row=={'dtype':'F32','shape':list(shape),'data_offsets':[offset,offset+4*count]},'complete contiguous F32 tensor')
        b=raw[8+n+offset:8+n+offset+4*count];need(len(b)==4*count,'tensor extent')
        x=struct.unpack('<'+'f'*count,b);need(all(math.isfinite(v) for v in x),'finite model words')
        values[name]=tuple(map(F,x));words[name]=b;offset+=4*count
    need(8+n+offset==len(raw),'no trailing model bytes')
    heads=[values['w2'][i*48:(i+1)*48]+(values['b2'][i],) for i in range(4)]
    return heads,words

def ceil_ratio(a,b):
    need(b>0,'positive bound denominator');return -((-a)//b)
def tanh_bounds(z):
    """Independent 192-bit/40-term exp enclosure, outward to 96 bits.
    y=abs(z)/2^k<=1/16. Positive Taylor terms 0..40 give a lower bound;
    term41/(1-y/42) bounds the tail. Directed integer rounding and positive
    squaring preserve inclusion. The monotone (exp-1)/(exp+1) transformation
    bounds tanh(z/2). Original code used 128 bits, 32 terms and y<=1/8.
    No original proof implementation is imported.
    """
    need(abs(z)<=64,'fixed tanh proof domain')
    if z==0:return F(0),F(0)
    scale=1<<192;y=abs(z);k=0
    while y>F(1,16):y/=2;k+=1
    yl=(y.numerator*scale)//y.denominator;yu=ceil_ratio(y.numerator*scale,y.denominator)
    low=high=scale;sumlow=sumhigh=scale
    for degree in range(1,41):
        low=(low*yl)//(scale*degree);high=ceil_ratio(high*yu,scale*degree)
        sumlow+=low;sumhigh+=high
    term41=ceil_ratio(high*yu,scale*41)
    low=sumlow;high=sumhigh+ceil_ratio(term41*scale*42,scale*42-yu)
    for _ in range(k):low=(low*low)//scale;high=ceil_ratio(high*high,scale)
    need(scale<=low<=high,'positive exp enclosure')
    lo=F(low-scale,low+scale);hi=F(high-scale,high+scale)
    if z<0:lo,hi=-hi,-lo
    unit=1<<96
    lo=F((lo.numerator*unit)//lo.denominator,unit)
    hi=F(ceil_ratio(hi.numerator*unit,hi.denominator),unit)
    need(-1<=lo<=hi<=1,'outward tanh enclosure')
    return lo,hi

def main(witness_path,expected):
    need(sys.float_info.radix==2 and sys.float_info.mant_dig==53,'binary64 host float')
    raw=Path(witness_path).read_bytes();need(sha(raw)==expected,'entire witness ZIP hash')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        manifest=js(z.read('WITNESS_MANIFEST.json'));pins=manifest['files']
        need(set(z.namelist())==set(pins)|{'WITNESS_MANIFEST.json'} and len(z.namelist())==len(pins)+1,'complete witness closure')
        data={}
        for name,pin in pins.items():
            b=z.read(name);need(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'input SHA '+name);data[name]=b
    need(set(data)=={'representations.npz','groups.json','R.safetensors','BP4.safetensors','candidate.safetensors','solver_output.npz','published_certificate.json','original_protocol.json'},'eight narrow inputs')
    protocol=js(data['original_protocol.json'])
    need(sha(data['original_protocol.json'])=='49fbc23bcd0a03541f76be83db102036f228899c9310b90cef8d0c4a844b4d8d','original fixed problem')
    need(sha(data['R.safetensors'])==protocol['R_sha256'] and sha(data['BP4.safetensors'])==protocol['BP4_sha256'],'model roles')
    need(sha(data['candidate.safetensors'])=='a9324c360dba72b18e30fd30175176ed5b7b85b1d3937fcec6e28005b44b8e9f','sole already rejected candidate')
    R,rwords=safetensors(data['R.safetensors']);B,bwords=safetensors(data['BP4.safetensors']);C,cwords=safetensors(data['candidate.safetensors'])
    need(rwords['w1']==bwords['w1']==cwords['w1'] and rwords['b1']==bwords['b1']==cwords['b1'],'body bit identity')
    need(bwords['w2'][144*4:]==cwords['w2'][144*4:] and bwords['b2'][3*4:]==cwords['b2'][3*4:],'fixed deployed B49 bit identity')
    reps=npz(data['representations.npz'],{'hidden49':((272,49),'<f8'),'masks':((272,6),'|b1')})
    hv,hraw=reps['hidden49'];mv,mraw=reps['masks'];H=[tuple(map(F,hv[i*49:(i+1)*49])) for i in range(272)];masks=[mv[i*6:(i+1)*6] for i in range(272)]
    need(all(all(abs(x)<=1 for x in h) and h[-1]==1 for h in H),'fixed bounded H with bias')
    solved=npz(data['solver_output.npz'],{'Q':((3,49),'<f8'),'multipliers':((765,),'<f8'),'active_rows':((765,),'<i8')})
    qfloat=solved['Q'][0];q=tuple(map(F,qfloat));rq=tuple(x for row in R[:3] for x in row);bq=tuple(x for row in B[:3] for x in row);cq=tuple(x for row in C[:3] for x in row)
    cast_words=b''.join(struct.pack('<f',v) for v in qfloat)
    stored_words=b''.join(cwords['w2'][i*48*4:(i+1)*48*4]+cwords['b2'][i*4:(i+1)*4] for i in range(3))
    need(cast_words==stored_words,'candidate is byte-exact one F32 cast of continuous Q')
    groups=js(data['groups.json']);need(set(groups)=={'choices','comparison_constraints'} and len(groups['choices'])==272 and groups['comparison_constraints']==981,'original groups schema')
    intervals=[tanh_bounds(sum((x*y for x,y in zip(h,B[3])),F(0))) for h in H]
    rows=[];seen=[];global_seen=[];trust=[]
    for gi,g in enumerate(groups['choices']):
        need(g['group']==gi and g['members'] and len(g['global_members'])==len(g['members']),'original group identity')
        i=g['members'][0];need(type(i) is int and 0<=i<272,'member extent')
        hb=hraw[i*49*8:(i+1)*49*8];mb=mraw[i*6:(i+1)*6]
        need(sha(hb+mb)==g['key_sha256'],'exact hidden/mask grouping')
        for j in g['members']:
            need(type(j) is int and 0<=j<272 and H[j]==H[i] and masks[j]==masks[i],'same group representation');seen.append(j)
        global_seen.extend(g['global_members']);legal={a for a,v in enumerate(masks[i]) if v};safe=set(g['safe']);w=g['witness']
        need(w in safe and safe<=legal and len(safe)==len(g['safe']),'fixed legal safe witness')
        trust.append(abs(sum((x*(a-b) for x,a,b in zip(H[i],B[3],R[3])),F(0))))
        for u in sorted(legal-safe):
            terms={};beta=0
            for sign,action in [(1,w),(-1,u)]:
                if action in (1,2,3):
                    for j,h in enumerate(H[i]):
                        col=(action-1)*49+j;terms[col]=terms.get(col,F(0))+sign*h
                else:beta+=sign*{0:0,4:-1,5:1}[action]
            terms={j:a for j,a in terms.items() if a};lo,hi=intervals[i]
            rows.append((terms,beta*(lo if beta>=0 else hi),beta*(hi if beta>=0 else lo)))
    need(sorted(seen)==list(range(272)) and len(set(global_seen))==272 and len(rows)==981,'complete original narrow scope')
    active=tuple(k for k,(a,_,_) in enumerate(rows) if a)
    need(active==solved['active_rows'][0] and len(active)==765,'original active-row and multiplier ordering')
    bp4_margins=[];margins=[];f32_margins=[];f32_upper_margins=[]
    for a,lo,hi in rows:
        bp4_margins.append(sum((v*bq[j] for j,v in a.items()),lo))
        margins.append(sum((v*q[j] for j,v in a.items()),lo))
        f32_margins.append(sum((v*cq[j] for j,v in a.items()),lo))
        f32_upper_margins.append(sum((v*cq[j] for j,v in a.items()),hi))
    bdist=qnorm(B[3],R[3]);bp4_qdist=qnorm(bq,rq);qdist=qnorm(q,rq);q32dist=qnorm(cq,rq)
    original_feasible=min(margins)>=SM and max(trust)<=1 and qdist+bdist<=16
    need(original_feasible,'exact primal feasibility before any upper-bound label')
    need(min(bp4_margins)>=SM+RESERVE and max(trust)<=1 and bp4_qdist+bdist<=16,'BP4 original strengthened fallback feasibility')
    lam_raw=solved['multipliers'][0];lam=[max(F(0),F(v)) for v in lam_raw]
    vector=[F(0)]*147;dual=F(0)
    for multiplier,k in zip(lam,active):
        a,lo,hi=rows[k]
        dual+=multiplier*(SM-hi-sum((v*rq[j] for j,v in a.items()),F(0)))
        for j,v in a.items():vector[j]+=multiplier*v
    dual-=sum((v*v for v in vector),F(0))/2
    upper=qdist/2;gap=upper-dual;published=js(data['published_certificate.json'])
    need(gap>=0,'weak-duality consistency')
    matches={'Q_upper':upper==certified(published['valid_continuous_Q_upper_bound']),
             'Q_lower':dual==certified(published['valid_Q_lower_bound']),
             'Q_gap':gap==certified(published['certified_Q_optimality_gap']),
             'complete_head_lower':dual+bdist/2==certified(published['valid_complete_head_lower_bound']),
             'complete_head_upper':upper+bdist/2==certified(published['valid_complete_head_upper_bound'])}
    f32_original_SM=min(f32_margins)>=SM and max(trust)<=1 and q32dist+bdist<=16
    f32_DM=min(f32_margins)>=DM and max(trust)<=1 and q32dist+bdist<=16
    f32_violations=sum(v<SM for v in f32_upper_margins)
    gates={'original_continuous_primal':original_feasible,'dual_not_above_primal':gap>=0,
        'published_certificate_exact_match':all(matches.values()),
        'candidate_strictly_closer_than_BP4':qdist<bp4_qdist and q32dist<bp4_qdist,
        'F32_stored_H_DM':f32_DM,'F32_SM_result_agrees_with_saved_certificate':f32_original_SM==published['F32_original_SM_primal_certified'],
        'F32_original_SM_infeasibility_is_certified':f32_violations>0}
    return {'schema':'hepta.Q147.stdlib_independent_certificate.v1','passed':all(gates.values()),'gates':gates,
        'original_protocol_sha256':sha(data['original_protocol.json']),'witness_sha256':expected,
        'candidate_sha256':sha(data['candidate.safetensors']),'input_hashes':{k:sha(v) for k,v in data.items()},
        'groups':272,'score_comparisons':981,'fixed_B_trust_inequalities':544,'radius_constraints':1,'active_dual_rows':765,
        'continuous_SM_min_margin':min(margins),'F32_stored_H_min_margin':min(f32_margins),
        'F32_original_SM_primal':f32_original_SM,'F32_stored_H_DM_primal':f32_DM,
        'F32_original_SM_certified_violation_count':f32_violations,
        'F32_original_SM_status':'INFEASIBLE_CERTIFIED' if f32_violations else ('FEASIBLE_CERTIFIED' if f32_original_SM else 'UNDECIDED_ENCLOSURE'),
        'Q_lower_bound':dual,'Q_upper_bound':upper,'Q_optimality_gap':gap,
        'complete_head_lower_bound':dual+bdist/2,'complete_head_upper_bound':upper+bdist/2,
        'published_exact_matches':matches,'negative_multiplier_words_clipped':sum(v<0 for v in lam_raw),
        'tanh_implementation':{'fixed_point_bits':192,'Taylor_degree':40,'reduced_abs_z_at_most':'1/16','output_bits':96,'shared_original_proof_source':False},
        'scope':'fixed-B mathematical distance problem on pinned source H and GROUPS; no safe-label semantics, hidden migration, Actor arithmetic, corpus, root values, generalization or NDU quality revalidation',
        'candidate_adoption':'remains rejected by prior root gate; this verifier cannot adopt or deploy it'}

if __name__=='__main__':
    try:
        need(len(sys.argv)==3,'witness path and expected SHA required')
        result=main(sys.argv[1],sys.argv[2]);code=0 if result['passed'] else 1
    except BaseException as error:
        result={'schema':'hepta.Q147.stdlib_independent_certificate.v1','passed':False,'error':repr(error),'traceback':traceback.format_exc()};code=1
    result.update({'optimizer_calls':0,'model_forward_calls':0,'target_backward_calls':0,'policy_value_evaluations':0,'new_candidates':0,'weight_writes':0,'wall_seconds':time.monotonic()-START,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'python':list(sys.version_info[:3]),'numerical_packages_imported':False,'cpu_affinity':sorted(os.sched_getaffinity(0)),'rlimit_cpu':resource.getrlimit(resource.RLIMIT_CPU),'rlimit_as':resource.getrlimit(resource.RLIMIT_AS),'rlimit_fsize':resource.getrlimit(resource.RLIMIT_FSIZE),'isolated':sys.flags.isolated,'no_site':sys.flags.no_site})
    print(json.dumps(result,default=encode,sort_keys=True,separators=(',',':'),allow_nan=False),flush=True)
    raise SystemExit(code)
