"""Bounded stdlib decoders for existing BP4 bytes; no floating computation."""
import ast,gzip,io,math,struct,zipfile
from io_support import need,parse,sha,canonical

ONE64=0x3ff0000000000000
SIGN64=1<<63
ABS64=SIGN64-1
TENSORS=(("w1",(48,85)),("b1",(48,)),("w2",(4,48)),("b2",(4,)))

def finite64(word):return (word&0x7ff0000000000000)!=0x7ff0000000000000
def finite32(word):return (word&0x7f800000)!=0x7f800000

def ordered_key(word):
    need(finite64(word),'finite binary64 comparison')
    if word&ABS64==0:word=0
    return (word^SIGN64) if not word&SIGN64 else (~word)&((1<<64)-1)

def first_legal(words,mask):
    need(len(words)==6 and 1<=mask<=63,'six scores and nonempty legal mask')
    need(all(finite64(x) for x in words),'all scores finite including illegal actions')
    result=None;best=None
    for action,word in enumerate(words):
        if mask&(1<<action):
            key=ordered_key(word)
            if result is None or key>best:result=action;best=key
    return result

def checkpoint(raw):
    need(len(raw)==17592,'complete original four-tensor checkpoint extent')
    length=struct.unpack('<Q',raw[:8])[0]
    need(0<length<=4096 and 8+length<len(raw),'bounded safetensors header')
    header=parse(raw[8:8+length]);need(set(header)=={'network.'+k for k,_ in TENSORS},'exact four tensors')
    result={};offset=0
    for name,shape in TENSORS:
        count=math.prod(shape);row=header['network.'+name]
        need(row=={'dtype':'F32','shape':list(shape),'data_offsets':[offset,offset+4*count]},'contiguous typed F32 tensor')
        data=raw[8+length+offset:8+length+offset+4*count]
        need(len(data)==4*count,'complete tensor words')
        words=struct.unpack('<'+str(count)+'I',data)
        need(all(finite32(x) for x in words),'all checkpoint F32 words finite')
        result[name]=words;offset+=4*count
    need(8+length+offset==len(raw),'no trailing checkpoint bytes')
    result['Q147']=tuple(x for a in range(3) for x in result['w2'][48*a:48*(a+1)]+(result['b2'][a],))
    need(len(result['Q147'])==147,'three48-plus-bias stored rows')
    return result

def npy(raw,shape,dtype,itemsize):
    need(raw[:6]==b'\x93NUMPY' and raw[6:8] in (b'\x01\x00',b'\x02\x00'),'NPY v1/v2')
    begin=10 if raw[6]==1 else 12
    need(len(raw)>=begin,'NPY header length present')
    length=struct.unpack('<H' if begin==10 else '<I',raw[8:begin])[0]
    need(0<length<=4096 and begin+length<=len(raw),'bounded NPY header')
    header=ast.literal_eval(raw[begin:begin+length].decode('ascii'))
    need(header=={'descr':dtype,'fortran_order':False,'shape':shape},'exact NPY dtype/shape/C-order')
    data=raw[begin+length:]
    need(len(data)==math.prod(shape)*itemsize,'complete NPY payload')
    return data

def zip_members(raw,expected,requested):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries=archive.infolist();names=archive.namelist()
        need(len(entries)==len(expected) and set(names)==set(expected),'exact unique NPZ members')
        need(all(x.filename==x.filename.split('/')[-1] and x.file_size<=2<<20 and x.compress_size<=2<<20
                 and not x.flag_bits&1 and x.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                 for x in entries),'bounded ordinary unencrypted NPZ members')
        need(sum(x.file_size for x in entries)<=8<<20,'bounded NPZ total expansion')
        return {name:archive.read(name) for name in requested}

def replay(raw,n):
    names={'q.npy','belief.npy','logit.npy','actions.npy'}
    members=zip_members(raw,names,('q.npy','actions.npy'))
    q=npy(members['q.npy'],(n,6),'<f8',8);actions=npy(members['actions.npy'],(n,),'|u1',1)
    need(all(finite64(x[0]) for x in struct.iter_unpack('<Q',q)),'entire saved q finite')
    return q,actions,{'q_npy_sha256':sha(members['q.npy']),'actions_npy_sha256':sha(members['actions.npy']),
        'q_raw_sha256':sha(q),'actions_raw_sha256':sha(actions)}

def migration(raw,n):
    names={x+'.npy' for x in ('parent_q','robust_q','belief','logit','mass','bank','target_hidden49','parent_actions','robust_f32_actions')}
    members=zip_members(raw,names,('target_hidden49.npy',));data=npy(members['target_hidden49.npy'],(n,49),'<f8',8)
    minimum_power=0
    for i in range(n):
        words=struct.unpack_from('<49Q',data,392*i)
        need(words[48]==ONE64,'literal positive-one bias storage column')
        for word in words:
            need(finite64(word) and word&ABS64<=ONE64,'finite saved H in [-1,1]')
            absolute=word&ABS64
            if absolute:
                exponent=(word>>52)&2047
                power=-1074 if exponent==0 else exponent-1075
                # Raw (not trailing-zero-normalized) dyadic grid is a conservative check.
                need(power>=-873,'saved H grid plus minimum F32 grid avoids all underflow')
                minimum_power=min(minimum_power,power)
    return data,{'target_hidden49_npy_sha256':sha(members['target_hidden49.npy']),
        'target_hidden49_raw_sha256':sha(data),'minimum_nonzero_H_raw_dyadic_power':minimum_power}

def world(raw,item):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:expanded=stream.read((8<<20)+1)
    need(len(expanded)<=8<<20,'bounded world expansion');data=parse(expanded)
    need(set(data)=={'public','states','masks','root','raw_laws'},'original world schema')
    identity=sha(canonical({key:data[key] for key in ('public','states','masks','root','raw_laws')}))
    need(identity==item['state_mask_law_identity'],'complete original world identity')
    n=len(data['states']);masks=data['masks']
    need(1<=n<=2048 and n==item['states'] and len(masks)==n and data['root']==item['root'],'indexed head row domain')
    output=[]
    for mask in masks:
        need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask) and any(mask),'legal six-bit nonempty mask')
        output.append(sum((1<<a) for a in range(6) if mask[a]))
    return n,output,{'world_gzip_sha256':sha(raw),'world_json_sha256':sha(expanded),'state_mask_law_identity':identity}

def wires(weights,hidden,scores,actions,masks,n):
    need(len(weights)==147 and len(hidden)==392*n and len(scores)==48*n and len(actions)==n,'packed input extents')
    head=bytearray(struct.pack('<8Q',int.from_bytes(b'HFHEAD01','little'),1,n,49,3,424,147,0))
    head.extend(struct.pack('<147Q',*weights))
    old=bytearray(struct.pack('<6Q',int.from_bytes(b'HFARGM01','little'),1,n,6,56,0))
    for i,mask in enumerate(masks):
        words=struct.unpack_from('<6Q',scores,48*i)
        need(words[0]==0 and all(words[k]&ABS64<=ONE64 for k in (4,5)),'original fixed terminal word domain')
        need(first_legal(words,mask)==actions[i],'saved original first-legal action')
        head.extend(hidden[392*i:392*(i+1)]);head.extend(struct.pack('<4Q',words[0],words[4],words[5],mask))
        old.extend(struct.pack('<7Q',mask,*words))
    need(len(head)==1240+424*n and len(head)<=1<<20 and len(old)==48+56*n,'unchanged one-MiB byte ABI')
    return bytes(head),bytes(old)
