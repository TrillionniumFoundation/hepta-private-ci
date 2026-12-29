"""Separate bounded original-word projection. No scientific module is imported."""
import hashlib,io,json,math,os,pathlib,resource,struct,sys,time,traceback
SRC=pathlib.Path(__file__).resolve().parent;OUT=SRC.parent/'first_projection_v1'
START=time.monotonic();os.umask(0o077);OUT.mkdir(exist_ok=False)
resource.setrlimit(resource.RLIMIT_AS,(2<<30,)*2)
resource.setrlimit(resource.RLIMIT_CPU,(126,127))
resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,)*2)
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
checks=[];result=None;error=None
def ident(p,cap=512<<20):
    p=pathlib.Path(p)
    if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1:raise ValueError('Regular original required')
    h=hashlib.sha256();n=0
    with p.open('rb') as f:
        st=os.fstat(f.fileno())
        for b in iter(lambda:f.read(1<<20),b''):
            n+=len(b)
            if n>cap:raise ValueError('Bounded input')
            h.update(b)
        en=os.fstat(f.fileno())
    if (st.st_ino,st.st_size,st.st_mtime_ns)!=(en.st_ino,en.st_size,en.st_mtime_ns):raise ValueError('Changed original')
    return {'bytes':n,'sha256':h.hexdigest()}
def save(name,value):
    b=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    if len(b)>16<<20:raise ValueError('Bounded output')
    p=OUT/name
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    if p.read_bytes()!=b:raise IOError('Output readback')
    return ident(p,16<<20)
def check(label,value):
    checks.append({'label':label,'passed':bool(value)})
    if not value:raise ValueError('Projection: '+label)
def gate():
    if time.monotonic()-START>120:raise RuntimeError('Readonly120s boundary')
def bound(d):
    gate();p=pathlib.Path(d['path']);check('pinned:'+str(p),ident(p)=={k:d[k] for k in ('bytes','sha256')});return json.loads(p.read_bytes())
def word(x):
    if type(x) is not float:raise TypeError('Original Python F64')
    return {'f64_hex':x.hex(),'ieee754_le_hex':struct.pack('<d',x).hex()}
def words(x):
    if x is None or type(x) in (str,bool,int):return x
    if type(x) is float:return word(x)
    if type(x) in (tuple,list):return {type(x).__name__:[words(v) for v in x]}
    if type(x) is dict:return {'dict_items':[[words(k),words(v)] for k,v in x.items()]}
    raise TypeError('Original scalar/container transport')
def objects(root):
    todo=[root];out={};count=0
    while todo:
        v=todo.pop();count+=1
        if count>4_000_000:raise ValueError('Descriptor4M bound')
        if type(v) is not dict or 'object_id' not in v:continue
        token=v['object_id']
        if token in out:raise ValueError('Repeated object declaration')
        out[token]=v
        if 'tuple' in v:todo.extend(v['tuple'])
        elif 'list' in v:todo.extend(v['list'])
        elif 'dict_items' in v:
            for k,x in v['dict_items']:todo.extend((k,x))
        elif 'fields' in v:todo.extend(x for _,x in v['fields'])
        elif 'array' not in v:raise ValueError('Unknown container')
    return out
def resolve(v,idx):return idx[v['object_ref']] if type(v) is dict and set(v)=={'object_ref'} else v
def key(v,idx):
    v=resolve(v,idx)
    if type(v) in (str,int):return v
    if type(v) is dict and 'tuple' in v:return tuple(key(x,idx) for x in v['tuple'])
    raise TypeError('Original mapping key')
def field(v,k,idx):
    v=resolve(v,idx)
    if 'fields' in v:found=[x for name,x in v['fields'] if name==k]
    elif 'dict_items' in v:found=[x for name,x in v['dict_items'] if key(name,idx)==k]
    else:raise ValueError('Original field container')
    if len(found)!=1:raise ValueError('Unique original field')
    return resolve(found[0],idx)
def cpin(cap):
    m=cap['manifest'];f=m['frame']
    return {'name':m['name'],'capture_sequence':m['capture_sequence'],'frame_sequence':m['frame_sequence'],
            'manifest_sha256':f['manifest_sha256'],'frame_sha256':f['sha256']}
try:
    mf=json.loads((SRC/'SOURCE_MANIFEST.json').read_bytes());before={n:ident(SRC/n,1<<20) for n in mf['files']}
    check('own frozen files',before==mf['files']);save('SOURCE_BEFORE.json',before)
    inp=json.loads((SRC/'INPUT_BINDING.json').read_bytes());amf=bound(inp['audit_source_manifest']);asrc=pathlib.Path(inp['audit_source_manifest']['path']).parent
    inherited={n:ident(asrc/n,1<<20) for n in amf['files']};check('all original audit source files',inherited==amf['files']);save('INHERITED_SOURCE_BEFORE.json',inherited)
    audit=bound(inp['audit_result']);pins=bound(inp['capture_identities']);loc=bound(inp['capture_locators']);close=bound(inp['close_return'])
    check('original successful full audit',audit['passed'] is True and audit['checks_passed']==11211 and audit['audit_normal_job_id']=='1a2b5ea8c4c-d253-39f7c' and audit['original_G_status']=='FAILED')
    rr=pathlib.Path(inp['records_root']);fp=rr/'RETURNS.frames';whole=ident(fp)
    check('original whole frame SHA',whole=={k:close['file'][k] for k in ('bytes','sha256')})
    cp=rr/'GROUP_CLOSE.json';cpid=ident(cp,1<<20);check('matching original ACK',json.loads(cp.read_bytes())==close)
    sys.path[:0]=[str(asrc),str(asrc/'vendor')]
    import numpy as np
    from mta_typed import count_capture_nodes,decode_capture
    from n4_return_reader import read_captures
    rn=inp['reference_capture'];fn=inp['final_capture'];names=[rn,fn]+loc['callbacks']['native_original']
    check('exact169 selected original captures',len(names)==len(set(names))==169)
    native=[];allpins={};counts={};ref=None;rcap=None;final=None
    for name,cap in read_captures(rr,names):
        gate();p=cpin(cap);old=pins[name]
        check('exact capture:'+name,all(p[k]==old[k] for k in ('capture_sequence','frame_sequence','manifest_sha256','frame_sha256')))
        counts[name]=count_capture_nodes(cap);v=decode_capture(cap,actual_actor24_classes=False);allpins[name]=p
        if name==rn:ref=v;rcap=cap
        elif name==fn:final=v
        else:native.append({'capture':p,'value':v})
    check('all169 complete returns',len(allpins)==169 and ref is not None and final is not None and len(native)==167)
    save('CAPTURE_IDENTITIES.json',allpins);save('DESCRIPTOR_COUNTS.json',counts)
    active=((),)+tuple(((a,s),) for a in (1,2) for s in (-1,1))
    paths=active+tuple(((a,s),(b,t)) for a in (1,2) for s in (-1,1) for b in (1,2) for t in (-1,1))
    idx=objects(rcap['value']);policies=[]
    for kind in ('dynamic_tree','static_tree'):
        tr=ref[kind];ps=paths if kind=='dynamic_tree' else ((),)
        check('original node set:'+kind,set(tr['nodes'])==set(ps))
        nd=field(field(rcap['value'],kind,idx),'nodes',idx)
        for path in ps:
            a=tr['nodes'][path]['log_policy'];d=field(field(nd,path,idx),'log_policy',idx)['array'];raw=rcap['array_bytes'][d['content']]
            b=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=65536)
            check('original NPY F64 words:'+str((kind,path)),type(a) is np.ndarray and a.dtype.str=='<f8' and a.shape==(2,3) and d['dtype']=='<f8' and d['shape']==[2,3] and b.dtype.str=='<f8' and b.shape==(2,3) and b.tobytes()==a.tobytes())
            forced=kind=='static_tree' or len(path)==2
            if forced:check('original forcedEmit:'+str((kind,path)),all(struct.pack('<d',float(a[i,j]))==struct.pack('<d',0.0 if j==0 else -math.inf) for i in (0,1) for j in range(3)))
            else:check('finite active logs:'+str(path),all(math.isfinite(float(x)) for x in a.flat))
            policies.append({'tree_kind':kind,'tree_identity':tr['identity'],'path':[list(x) for x in path],'forced_Emit':forced,'capture':allpins[rn],
                'descriptor_content_key':d['content'],'npy':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},'dtype':a.dtype.str,'shape':list(a.shape),
                'raw_sha256':hashlib.sha256(a.tobytes()).hexdigest(),'raw_le_hex':a.tobytes().hex(),'rows':[[word(float(x)) for x in row] for row in a]})
    check('5active16forced1static',len(policies)==22 and sum(not p['forced_Emit'] for p in policies)==5)
    scalars={};reqs={};rets={}
    for r in native:
        v=r['value'];op=v['operation'];phase=v['phase']
        if op=='native_c0_scalar' and phase=='returned':
            handle=dict(v['step']['native_primal'])['handle'];check('unique original scalar handle:'+str(handle),handle not in scalars);scalars[handle]=r
        elif op=='native_numeric':
            if phase=='request':reqs[v['sequence']]=r
            elif phase=='returned':rets[v['sequence']]=r
    check('40scalar42native original returns',len(scalars)==40 and set(reqs)==set(rets)==set(range(1,43)))
    base=final['actual_objectives']['base_dynamic'];shared=final['actual_objectives']['shared_dynamic']
    check('same actual control tree',base['original_control_tree']==shared['original_control_tree']==ref['dynamic_tree']['identity'])
    rows=[]
    for path in active:
        for action in (1,2):
            for i in (0,1):
                bs=base['fresh_native_steps'][path,action]['scalar_steps'][i];ss=shared['fresh_native_steps'][path,action]['scalar_steps'][i]
                common={k:words(bs[k]) for k in ('probability_plus','complement','increments','coefficients')}
                check('common law/coefficients:'+str((path,action,i)),common=={k:words(ss[k]) for k in common})
                pair={}
                for label,step in (('base_dynamic',bs),('shared_dynamic',ss)):
                    h=dict(step['native_primal'])['handle'];r=scalars[h]
                    check('original scalar fields:'+str((label,h)),all(words(step[k])==words(r['value']['step'][k]) for k in ('probability_plus','complement','increments','coefficients','native_primal','weights','conditioning_digest')))
                    pair[label]={'scalar_callback':r['capture'],'conditioning_digest':step['conditioning_digest'],'native_normalized_weights_returned':words(step['weights']),
                        'native_primal_returned':words(step['native_primal']),'native_request':{'capture':reqs[h]['capture'],'original':words(reqs[h]['value'])},
                        'native_return':{'capture':rets[h]['capture'],'original':words(rets[h]['value'])}}
                rows.append({'path':[list(x) for x in path],'action':action,'row':i,'common_original_words':common,'original_steps':pair,'complete_result_capture':allpins[fn]})
    check('20 common scalar positions',len(rows)==20)
    pp=save('POLICY_LOG_WORDS.json',{'schema':'ndu.missing-text.original-log-policy-words.v1','original_frame':whole,'rows':policies,'exp_or_normalization_performed':False})
    sp=save('COMMON_SCALAR_WORDS.json',{'schema':'ndu.missing-text.common-native-scalar-words.v1','original_frame':whole,'rows':rows,'semantics':inp['law_semantics'],'new_native_calls':0})
    check('original frame/ACK unchanged',ident(fp)==whole and ident(cp,1<<20)==cpid)
    after={n:ident(SRC/n,1<<20) for n in mf['files']};iafter={n:ident(asrc/n,1<<20) for n in amf['files']}
    check('own and inherited sources unchanged',after==before and iafter==inherited);save('SOURCE_AFTER.json',after);save('INHERITED_SOURCE_AFTER.json',iafter)
    result={'schema':'ndu.missing-text.saved-raw-law-projection.v1','passed':True,'audit_result':inp['audit_result'],'original_frame':{'path':str(fp),**whole},
        'original_close':{'path':str(cp),**cpid},'original_captures_read':169,'policy_arrays':22,'active_node_arrays':5,'forced_terminal_arrays':16,'static_arrays':1,
        'common_scalar_locations':20,'original_scalar_steps':40,'policy_file':pp,'scalar_file':sp,'checks_passed':len(checks),'original_G_status':'FAILED',
        'new_science_calls':0,'new_target_source_reads':0,'new_exp_log_tanh_calls':0,'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'own_source_manifest':ident(SRC/'SOURCE_MANIFEST.json'),
        'scope':'Exact saved-word projection only; no exp(logword) enclosure, no new native call, no IEEE whole-graph claim.'}
    save('RESULT.json',result)
except BaseException as e:
    error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()};save('FAILURE.json',error)
finally:
    save('CHECKS.json',checks);u=resource.getrusage(resource.RUSAGE_SELF)
    save('PROCESS.json',{'passed':result is not None and error is None,'error':error,'wall_seconds':time.monotonic()-START,'cpu_user_seconds':u.ru_utime,'cpu_system_seconds':u.ru_stime,'max_rss_kib':u.ru_maxrss,'new_science_calls':0,'new_target_source_reads':0})
    print(json.dumps({'passed':result is not None and error is None,'result':str(OUT/'RESULT.json') if result else None,'error':error},sort_keys=True),flush=True)
if error is not None:raise SystemExit(1)
