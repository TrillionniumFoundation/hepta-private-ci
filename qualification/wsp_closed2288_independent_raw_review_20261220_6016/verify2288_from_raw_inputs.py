"""Independent exact replay from original NPZ/F32, without compiled RHS/LP imports."""
import ast,hashlib,io,json,math,os,resource,signal,struct,sys,time,traceback,zipfile
from pathlib import Path
from fractions import Fraction as F
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def fr(x):return F(int(x['numerator']),int(x['denominator']))
def clean(x):
    if isinstance(x,F):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean(v) for v in x]
    return x
def save(p,x):
    b=(json.dumps(clean(x),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def pinned(x):
    p=Path(x['path']);need(p.is_file() and not p.is_symlink(),'regular original')
    b=p.read_bytes();need((len(b),sha(b))==(x['bytes'],x['sha256']),'pin '+p.name);return b
def npy(b):
    need(b[:6]==b'\x93NUMPY' and b[6:8] in (b'\x01\x00',b'\x02\x00'),'NPY version')
    w=2 if b[6]==1 else 4;n=int.from_bytes(b[8:8+w],'little');need(n<65536,'header bound')
    h=ast.literal_eval(b[8+w:8+w+n].decode('ascii'))
    need(set(h)=={'descr','fortran_order','shape'} and h['fortran_order'] is False,'NPY layout')
    shape=h['shape'];need(isinstance(shape,tuple) and all(isinstance(x,int) and 0<=x<=200000 for x in shape),'shape')
    count=math.prod(shape);types={'<f8':('d',8),'<i4':('i',4),'<i8':('q',8),'|u1':('B',1),'|b1':('B',1)}
    need(h['descr'] in types and count<=200000,'bounded numeric array')
    code,size=types[h['descr']];raw=b[8+w+n:];need(len(raw)==count*size,'exact extent')
    a=struct.unpack('<'+str(count)+code,raw)
    if code=='d':need(all(math.isfinite(x) for x in a),'finite F64')
    if h['descr']=='|b1':need(all(x in (0,1) for x in a),'canonical Boolean')
    return h['descr'],shape,a
def npz(b,schema):
    out={}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        names=z.namelist();need(len(names)==len(set(names)) and set(names)=={k+'.npy' for k in schema},'exact NPZ members')
        for k,expected in schema.items():
            e=z.getinfo(k+'.npy');need(e.file_size<=2000000 and not e.flag_bits&1,'bounded NPY')
            dtype,shape,a=npy(z.read(e));need((dtype,shape)==expected,'array schema '+k);out[k]=a
    return out
def tensors(b):
    need(len(b)==17592 and struct.unpack('<Q',b[:8])[0]==288,'actual checkpoint extent')
    h=json.loads(b[8:296]);spec={'network.w1':([48,85],0,16320),'network.b1':([48],16320,16512),'network.w2':([4,48],16512,17280),'network.b2':([4],17280,17296)}
    need(set(h)==set(spec),'four tensor names');a={};words={}
    for k,(shape,lo,hi) in spec.items():
        need(h[k]=={'data_offsets':[lo,hi],'dtype':'F32','shape':shape},'tensor schema')
        words[k]=b[296+lo:296+hi];a[k]=struct.unpack('<'+str((hi-lo)//4)+'f',words[k]);need(all(math.isfinite(x) for x in a[k]),'finite F32')
    head=tuple(a['network.w2'][48*k:48*(k+1)]+(a['network.b2'][k],) for k in range(4))
    return head,words
def upper_sqrt(x):
    need(x>=0,'nonnegative radicand');k=math.isqrt((x.numerator<<160)//x.denominator)
    lo=F(k,1<<80);hi=lo if lo*lo==x else F(k+1,1<<80)
    need(lo*lo<=x<=hi*hi,'exact square-root enclosure');return hi

def check(data):
    base,bits=tensors(data['BP4']);ref,rbits=tensors(data['R'])
    need(all(bits[k]==rbits[k] for k in ('network.w1','network.b1')),'common body')
    d=npz(data['combined'],{'hidden49':('<f8',(2288,49)),'BP4_q':('<f8',(2288,6)),'masks':('|b1',(2288,6)),'desired_actions':('|u1',(2288,)),'world_indices':('<i4',(2288,)),'local_states':('<i4',(2288,)),'global_ids':('<i8',(2288,)),'domain':('|u1',(2288,)),'reference_head':('<f8',(4,49)),'old1387_target_position':('<i8',())})
    ids=npz(data['comparison_ids'],{'comparison_rows':('<i4',(5760,5)),'fixed_rows':('<i4',(1822,5)),'changed_state_rows':('<i4',(21,))})
    marginal=npz(data['marginals'],{'marginals':('<f8',(5760,))})['marginals'];c=json.loads(data['proof'])
    need(c['schema']=='closed2288-exact-necessary-outer-ball-certificate.v1','proof schema')
    need(struct.pack('<196d',*d['reference_head'])==struct.pack('<196d',*(x for row in base for x in row)),'saved head versus actual F32')
    need(d['domain']==(0,)*1387+(1,)*901,'original split')
    need(len(set(zip(d['domain'],d['world_indices'],d['local_states'])))==2288,'unique original states')
    H,scores,masks,labels=(d[k] for k in ('hidden49','BP4_q','masks','desired_actions'))
    need(all(abs(x)<=1 for x in H) and all(struct.pack('<d',H[49*i+48])==struct.pack('<d',1.) for i in range(2288)),'bounded H and bias one')
    rows=[];fixed=[];changed=[]
    for i in range(2288):
        legal=[a for a in range(6) if masks[6*i+a]];w=labels[i];need(w in legal,'legal label');old=legal[0]
        for a in legal[1:]:
            if scores[6*i+a]>scores[6*i+old]:old=a
        ch=old!=w
        if ch:changed.append(i)
        for a in legal:
            if a==w:continue
            strict=int(a<w);m=int(w in (1,2,3))+int(a in (1,2,3))
            if m:rows.append((i,w,a,strict,int(ch)))
            else:
                gap=F(scores[6*i+w])-F(scores[6*i+a]);ok=gap>0 if strict else gap>=0
                need(ok,'unchangeable comparison');fixed.append((i,w,a,strict,int(ok)))
    need((len(rows),len(fixed),len(changed))==(5760,1822,21),'full comparison counts')
    need(tuple(x for row in rows for x in row)==ids['comparison_rows'],'rebuilt comparison order')
    need(tuple(x for row in fixed for x in row)==ids['fixed_rows'],'rebuilt fixed rows')
    need(tuple(changed)==ids['changed_state_rows'],'twenty-one prescribed changes')
    p=tuple(F(x) for row in base[:3] for x in row);r=tuple(F(x) for row in ref[:3] for x in row)
    fixedB=sum(((F(x)-F(y))**2 for x,y in zip(base[3],ref[3])),F(0));rho2=F(16)-fixedB
    need(rho2>0 and rho2==fr(c['remaining_Q_radius_squared']),'actual full196 remaining radius')
    weights=[max(F(0),-F(x)) for x in marginal];maximum=max(weights)
    need(maximum>0 and maximum==fr(c['normalization_positive_maximum']),'raw multiplier normalization')
    weights=[x/maximum for x in weights];positive=[i for i,x in enumerate(weights) if x>0]
    need(positive==c['positive_indices'] and len(positive)==99,'original support')
    need([weights[i] for i in positive]==[fr(x) for x in c['positive_weights']],'exact original weights')
    gamma=F(100,(1<<53)-100);normal=[F(0)]*147;total=F(0);rebuilt=[]
    for index in positive:
        i,w,a,strict,ch=rows[index];h=tuple(F(x) for x in H[49*i:49*(i+1)]);h2=sum((x*x for x in h),F(0))
        oldabs=refabs=center=F(0);m=0
        for sign,action in ((1,w),(-1,a)):
            if action not in (1,2,3):continue
            m+=1;start=(action-1)*49
            for j,hj in enumerate(h):
                oldabs+=abs(hj)*abs(p[start+j]);refabs+=abs(hj)*abs(r[start+j])
                center+=sign*hj*(p[start+j]-r[start+j]);normal[start+j]+=weights[index]*sign*hj
        gap=F(scores[6*i+w])-F(scores[6*i+a]);error=gamma*(oldabs+refabs+upper_sqrt(rho2*m*h2))
        rhs=center-gap-error;total+=weights[index]*rhs
        rebuilt.append({'comparison_index':index,'state_position':i,'domain':d['domain'][i],'world_index':d['world_indices'][i],'local_state':d['local_states'][i],'winner':w,'competitor':a,'strict_relaxed_to_weak':bool(strict),'original_saved_gap':gap,'rhs_from_original_words':rhs})
    need(total==fr(c['weighted_required_rhs']),'raw-input RHS, no compiled system read')
    need(normal==[fr(x) for x in c['summed_normal']],'raw-input normal')
    norm2=sum((x*x for x in normal),F(0));need(norm2==fr(c['summed_normal_norm_squared']),'squared norm')
    need(total>0 and total*total>rho2*norm2,'strict exact polynomial separation')
    support=upper_sqrt(rho2*norm2);margin=total-support
    need(support==fr(c['ball_support_upper']) and margin>0 and margin==fr(c['exact_separation_margin']),'stored directed support and positive margin')
    states={rows[i][0] for i in positive}
    return {'passed':True,'status':'RAW_INPUT_EXACT_SEPARATION_INDEPENDENTLY_RECONSTRUCTED','compiled_RHS_or_system_read':False,'LP_implementation_imported':False,'new_solver_Actor_head_backward_world_or_weight_write':0,'saved_score_first_argmax_replays':2288,'comparisons_reconstructed':5760,'fixed_comparisons_verified':1822,'supported_RHS_rows_reconstructed':99,'supported_states':len(states),'design_supported_states':sum(d['domain'][i]==0 for i in states),'fresh_supported_states':sum(d['domain'][i]==1 for i in states),'appended_supported_positions':sorted(i for i in states if i>=2272),'fixed_B_distance_squared':fixedB,'remaining_Q_radius_squared':rho2,'weighted_required_rhs':total,'normal_norm_squared':norm2,'strict_polynomial_separation':True,'ball_support_upper':support,'exact_separation_margin':margin,'margin_float_for_display_only':float(margin),'supported_rows':rebuilt,'scope':'Only original fixed2288 labels/H/B, finite stored F32 heads within full196 L2-to-R<=4, under inherited qualified original gamma100 arithmetic. No claim about changed B/body, alternative safe policies, all environments, or global NDU optimality.'}

def main():
    start=time.monotonic();cpu=time.process_time();need(len(sys.argv)==3,'protocol and SHA')
    raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'frozen protocol');p=json.loads(raw)
    need(p['schema']=='hepta.raw-input-2288-independent-replay.v1' and sha(Path(__file__).read_bytes())==p['worker_sha256'],'checker identity')
    out=Path(p['output_directory']);out.mkdir(parents=False,exist_ok=False)
    save(out/'INTENT.json',{'protocol_sha256':sha(raw),'worker_sha256':p['worker_sha256'],'automatic_retry':False})
    resource.setrlimit(resource.RLIMIT_CPU,(10,10));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20));os.sched_setaffinity(0,{0})
    def timeout(*_):raise TimeoutError('frozen thirty-second bound')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(30);result={'passed':False,'protocol_sha256':sha(raw)}
    try:
        inputs={k:pinned(v) for k,v in p['inputs'].items()};result.update(check(inputs))
        for item in p['inputs'].values():pinned(item)
    except BaseException as exc:result.update(error=repr(exc),traceback=traceback.format_exc())
    finally:signal.alarm(0)
    result.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,original_gamma100_qualification_is_assumption=True)
    pin=save(out/'RESULT.json',result);print(json.dumps({'passed':result['passed'],'result':pin,'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds'],'error':result.get('error')},sort_keys=True),flush=True)
    return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
