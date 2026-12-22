from pathlib import Path
import ast,hashlib,io,json,stat,struct,zipfile
original=Path('/private/tmp/hepta-p15-gain-floor-sse-implementation-d01ae8c518bc-v1/result-mirror-v1/p15-gain-floor-sse-v1')
root=Path('/private/tmp/hepta-p15-f64-shared-qr-d01ae8c518bc-v1/candidate-v1')
root.mkdir(parents=True,exist_ok=False)
raw=(original/'PACKAGE_MANIFEST.json').read_bytes()
if hashlib.sha256(raw).hexdigest()!='8a44f2651088dad16db47c81368fb810fc4c12898d7c5e0941eb5e6ba106d581':raise RuntimeError('original manifest')
pin={r['path']:r for r in json.loads(raw)['files']}
reads=[]
def put(rel,b):
    p=root/rel;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    return dict(path=rel,bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def get(rel):
    p=original/rel
    if not stat.S_ISREG(p.lstat().st_mode):raise RuntimeError('source type')
    b=p.read_bytes();e=pin[rel]
    if len(b)!=e['bytes'] or hashlib.sha256(b).hexdigest()!=e['sha256']:raise RuntimeError('source pin '+rel)
    r=put('reference/original-sse/'+rel,b);r['source']=str(p);reads.append(r)
    return b
put('reference/original-sse/PACKAGE_MANIFEST.json',raw)
collocation=get('frozen-source/inputs/COLLOCATION_ROWS.f64le')
if len(collocation)!=2560*4*9*8:raise RuntimeError('collocation extent')
for rel in ['frozen-source/inputs/REGRESSION.json','frozen-source/PROTOCOL_GAIN_FLOOR_SSE_V1.md','frozen-source/gain_floor_sse_v1.py','execution-v1/COUNTS.json','execution-v1/LAUNCH_RESULT.json','execution-v1/REPORT.json']:get(rel)
names={'X.npy','input_words_u64.npy','clipped_boundaries.npy','clip_flags.npy','Z.npy','pair_order.npy','y.npy','alias_group_id.npy','alias_key_sorted_row_order.npy'}
def array(b,shape):
    if b[:8]!=b'\x93NUMPY\x01\x00':raise RuntimeError('npy version')
    n=struct.unpack('<H',b[8:10])[0]
    if n>4096 or len(b)<10+n:raise RuntimeError('npy header length')
    h=ast.literal_eval(b[10:10+n].decode('latin1'))
    if h!={'descr':'<f8','fortran_order':False,'shape':shape}:raise RuntimeError('npy shape/type/order')
    count=1
    for a in shape:count*=a
    data=b[10+n:]
    if len(data)!=count*8:raise RuntimeError('npy extent')
    for k in range(0,len(data),8):
        if (int.from_bytes(data[k:k+8],'little')>>52)&2047==2047:raise RuntimeError('nonfinite input bits')
    return data
rows=[]
for index,cell in enumerate(range(4,8)):
    b=get(f'frozen-source/inputs/cell_{cell}/FEATURES.npz')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        infos=z.infolist()
        if len(infos)!=9 or {a.filename for a in infos}!=names:raise RuntimeError('npz member set')
        if any(a.file_size>4194304 for a in infos) or sum(a.file_size for a in infos)>4194304:raise RuntimeError('npz expansion bound')
        x=array(z.read('X.npy'),(2560,8));zz=array(z.read('Z.npy'),(2560,15));y=array(z.read('y.npy'),(2560,))
    result=bytearray()
    for i in range(2560):
        at=(i*4+index)*72
        if x[i*64:(i+1)*64]!=collocation[at:at+64] or y[i*8:(i+1)*8]!=collocation[at+64:at+72]:raise RuntimeError('collocation original bytes')
        result.extend(x[i*64:(i+1)*64]);result.extend(zz[i*120:(i+1)*120]);result.extend(y[i*8:(i+1)*8])
    if len(result)!=2560*24*8:raise RuntimeError('packed rows extent')
    r=put(f'inputs/cell_{cell}.f64le',bytes(result));r.update(cell=cell,rows=2560,columns_including_target=24,encoding='23 original X+Z f64le words then original y word; no floating arithmetic',original_npz_sha256=hashlib.sha256(b).hexdigest());rows.append(r)
    get(f'execution-v1/cell_{cell}/INTEGER_MOMENTS.json');get(f'execution-v1/cell_{cell}/CELL_REPORT.json')
    for mask in range(4):
        for name in ['RATIONAL_SOLUTION.json','FLOAT_CANDIDATE.json','COEFFICIENTS.f64le']:get(f'execution-v1/cell_{cell}/mask_{mask}/{name}')
core=Path('/private/tmp/hepta-p15-f64-shared-qr-d01ae8c518bc-v1/core-v2/f64_shared_qr_v2.rs').read_bytes()
if hashlib.sha256(core).hexdigest()!='add54da65925553c0b191f2d3d848f45d6c0028b47b717ca8a2bab96dc3f53d9':raise RuntimeError('core pin')
put('source-v1/f64_shared_qr_v1.rs',core)
identity=dict(schema='hepta.p15.f64-qr.byte-input-closure.v1',status='BYTE_PREPARATION_ONLY',original_manifest_sha256=hashlib.sha256(raw).hexdigest(),rows=rows,original_files=reads,original_X_y_row_comparisons=20480,feature_products=0,target_calls=0,solver_calls=0,model_calls=0,compiler_calls=0)
j=(json.dumps(identity,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode();put('INPUT_CLOSURE.json',j)
print(json.dumps(dict(root=str(root),input_closure_bytes=len(j),input_closure_sha256=hashlib.sha256(j).hexdigest(),rows=rows,original_files=len(reads),numerical_calls=0)))
