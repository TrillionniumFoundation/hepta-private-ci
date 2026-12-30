"""Read-only migration of two finite-feedback output rows. No text or labels."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass,replace
from hashlib import sha256
import json
import os
from pathlib import Path
from struct import pack
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'closed_consumer'
LEDGER=HERE.parent/'finite_feedback'
N=15100
FILES={
    'TRAIN_LOCK':'c86cd1fb46eea0980037fbc2c3629f249987289e219ca417797b1805f21bd107',
    'PARTIAL':'4bcbc6a08768447ab41c50614e66defe443354f19a1ee2ddf81fbda04f134662',
    'FINAL':'5954b129b4ba2673bc52f74467c4d4dc9ea03bff03c913dffde2dce1e4bd273f',
    'ff-train.bin':'3a5e6af1e9284ef7643b8b92806e73a1381d1f0b63ed31a279b4d1ee2bf7d6ce',
}


def pinned(p,expected):
    data=p.read_bytes()
    if sha256(data).hexdigest()!=expected:
        raise ValueError('unexpected input digest')
    return data


pinned(SOURCE/'verify.py','71ea1d769de27e2266d3701f2f76fa135c731a3d5b5bafc31e2810ed2825bf5a')
PINS=json.loads(pinned(SOURCE/'CHECK.json',
    '867ffed161042dc27640ec4916280c85b254744aeff7adab560f2460c33993dc'))['long_stream']['pins']
sys.path.insert(0,str(HERE.parent))
from closed_consumer.verify import canonical, expected, digest, decode, packet, validate, Q, ROW, CLASSES

LUT=bytes((1<<i) if i==j else 1 for i in range(8) for j in range(8))
validate(digest(LUT).hex()==PINS['routes.bin'])
ZERO=bytes(32)
LABELS={255:0,0:2,1:1,2:3,3:5,4:4,5:6,6:7}


def stage(work, root, anchors):
    def put(name, data):
        path = work/name
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(data.encode('utf8') if type(data) is str else data)
    def manifest(name,deps):
        return '[package]\nname="'+name+'"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n'+deps
    put('types/Cargo.toml', manifest('codex-hepta-types','sha2="=0.10.9"\n'))
    put('neuron/Cargo.toml', manifest('codex-hepta-neuron','codex-hepta-types={path="../types"}\n'))
    put('Cargo.toml', manifest('closed-consumer',
        'codex-hepta-types={path="types"}\ncodex-hepta-neuron={path="neuron"}\n'))
    pins = {k:v for k,v in PINS.items() if '/' in k}
    validate(len(pins)==7)
    for key,pin in pins.items():
        crate,src = key.split('/')
        data = (Path(root)/'codex-rs'/('hepta-'+crate)/'src'/src).read_bytes()
        validate(sha256(data).hexdigest()==pin)
        if src=='runtime_types.rs':
            runtime = data.decode()
        else:
            put(crate+'/src/'+src,data)
    mods = ('bounded','identity','digest','canonical_digest','cell_role')
    put('types/src/lib.rs',''.join('pub mod '+m+'; pub use '+m+'::*;\n' for m in mods))
    parts = []
    for marker in ('pub fn canonical_feature_vector_digest_v1(', 'fn digest_q24_vector('):
        start = runtime.index(marker)
        parts.append(runtime[start:runtime.index('\n}',start)+2])
    put('neuron/src/lib.rs','use codex_hepta_types::{Digest32,Generation};\n'
        'pub struct NeuronRuntimeConfigV1 {pub encoder_digest:Digest32,pub generation:Generation}\n'
        'mod shared_encoder; pub use shared_encoder::*;\n'+'\n'.join(parts)+'\n')
    for name in ('main.rs','cells.rs'):
        raw = (SOURCE/name).read_bytes()
        validate(sha256(raw).hexdigest()==PINS[name])
        put('src/'+name, raw)
        pins[name]=sha256(raw).hexdigest()
    put('src/routes.bin', LUT)
    put('src/anchors.bin', anchors)
    put('src/bin/attest.rs',(HERE/'attest.rs').read_bytes())


@contextmanager
def build(root,anchors):
    with tempfile.TemporaryDirectory(prefix='.isolated-',dir=HERE) as tmp:
        work=Path(tmp)
        stage(work,root,anchors)
        env=dict(os.environ,TMPDIR=tmp,CARGO_TARGET_DIR=str(work/'target'),
                 CARGO_NET_OFFLINE='true',RUSTUP_NO_UPDATE_CHECK='1')
        def execute(*args,data=b''):
            return subprocess.run(args,cwd=work,env=env,check=True,input=data,
                                  stdout=subprocess.PIPE,timeout=140).stdout
        rustc=execute('rustc','--version').decode().strip()
        execute('cargo','build','--offline','--release','--quiet')
        def consume(data,*args):
            return execute(str(work/'target/release/closed-consumer'),*args,data=data)
        def stamp(data):
            return execute(str(work/'target/release/attest'),data=data)
        yield consume,stamp,dict(rustc=rustc,cargo_lock_sha256=digest((work/'Cargo.lock').read_bytes()).hex())


def inputs(file):
    def read(name):
        return json.loads(pinned(LEDGER/(name+'.json'),FILES[name]))
    lock=read('TRAIN_LOCK')
    partial=read('PARTIAL')
    final=read('FINAL')
    for x in (lock,partial,final):
        validate(x['authority']=='DENY_ALL' and x['executed'] is False)
    validate(lock['split']=='train' and lock['n']==partial['n']==N and lock['stride']==65)
    validate(len(lock['candidates'])==65 and lock['candidates'][0]!=lock['candidates'][48])
    validate(partial['first']==final['selected_digest']==lock['candidates'][0])
    validate(final['chosen']==48 and final['research_pointer']==0 and
             final['restored_or_retained_parent'] is True and final['eligible_on_this_ledger'] is False)
    validate(final['production_updated'] is partial['production_updated'] is False)
    # No per-example score, labels, text, other split or final['data'] fields are consumed.
    raw=pinned(Path(file),FILES['ff-train.bin'])
    validate(len(raw)==65*N and lock['decisions']==digest(raw).hex())
    a,b=raw[:N],raw[48*N:49*N]
    validate(set(a+b)<=set(LABELS))
    delta=[j for j in range(N) if a[j]!=b[j]]
    validate(delta and set(delta)<=set(lock['order']))
    ids=tuple(bytes.fromhex(lock['candidates'][i]) for i in (0,48))
    origin=digest(b'HLO1:experiment-start',bytes.fromhex(FILES['TRAIN_LOCK']),ids[0],digest(a))
    return (a,b),ids,origin,delta


def row(code):
    r=LABELS[code]
    return r,tuple(Q*int(r==lane) for lane in range(1,8))


def record(code,i):
    r,s=row(code)
    return ROW.pack(i+1,r,0,0,*s)


@dataclass(frozen=True)
class Branch:
    generation:int
    raw:bytes
    frame:bytes
    state:bytes
    checkpoint:bytes


def branch(g,raw,parent,identity,k,delta,previous=None):
    full=packet(g,parent,identity,[row(code) for code in raw])
    if previous is not None:
        # Two deterministic reconstruction paths, in addition to direct all-row packing.
        header=full[:80]
        prefix=previous.frame[80:80+40*k]
        body=header+prefix+b''.join(record(raw[j],j) for j in range(k,N))
        validate(body+digest(body)==full)
        sparse=bytearray(header+previous.frame[80:-32])
        for j in delta:
            sparse[80+40*j:120+40*j]=record(raw[j],j)
        validate(bytes(sparse)+digest(sparse)==full)
    state,checkpoint=expected(full,k,LUT)
    return Branch(g,raw,full,state,checkpoint)


def handoff(old,new,k,count,link):
    return (pack('>4sBBIII',b'HLB1',old.generation,0,N,k,count)+link+
            old.raw+new.raw+old.frame+new.frame+old.state+new.state+
            old.checkpoint+new.checkpoint)


def oracle(old,new,k,count,link):
    proof=handoff(old,new,k,count,link)
    scope=new.state[4:36]
    profile=canonical('cell-capability-profile-v1',1,{
        'role':5,'observation-schema':digest(b'HLB1'),'output-schema':digest(b'HLR1'),
        'state-schema':digest(b'HCI1'),'input-port':digest(b'int8[65,15100]'),
        'output-port':digest(b'HCF1'),'termination-port':digest(b'HCP1'),
        'owner-module':'hepta.rebind','persistence':1,'update-mode':0,'fallback-role':2**64-1,
        'objective':digest(b'offline-rebind'),'resource-budget':digest(b'2/15100/40'),
        'evaluation-profile':scope})
    frontier=digest(proof)
    receipt=canonical('cell-step-receipt-v1',1,{
        'cell':'hepta.rebind:evaluator','generation':new.generation,'scope':scope,'role':5,
        'capability':profile,'input-frontier':frontier,'state-predecessor':digest(old.state),
        'state-successor':digest(new.state),'output':digest(new.checkpoint),
        'uncertainty-ppm':1000000,'ood-ppm':1000000,
        'resource-receipt':digest(pack('>III',N,k,count)),
        'evidence':digest(bytes.fromhex(FILES['TRAIN_LOCK']),digest(old.raw),digest(new.raw),link),
        'status':0})
    return b'HLR1'+frontier+receipt+pack('>I',count)


def measure(consume,v,k):
    full=consume(v.frame)
    cp=consume(v.frame[:80+40*k],'pause',str(k))
    validate(cp==v.checkpoint)
    restored=consume(digest(v.checkpoint)+cp+v.frame,'resume')
    validate(full==v.state+pack('>I',N))
    validate(restored==v.state+pack('>I',N-k))
    return replace(v,state=restored[:456],checkpoint=cp)


def expose(v):
    index=decode(v.state)
    validate(index['observed']==index['proposed'] and index['forced_rejections']==0)
    return dict(generation=v.generation,parent=v.frame[16:48].hex(),identity=v.frame[48:80].hex(),
        raw_sha256=digest(v.raw).hex(),frame_sha256=digest(v.frame).hex(),
        index_sha256=digest(v.state).hex(),checkpoint_sha256=digest(v.checkpoint).hex(),**index)


def refusal(consume,stamp,values,k,count,link):
    a,b,c=values
    rejected=Counter()
    def check(data,reason):
        validate(stamp(data)==('REJECT '+reason+' DENY_ALL\n').encode())
        rejected[reason]+=1
    def hand(x,y):
        return handoff(x,y,k,count,ZERO)
    def field(v,offset,payload):
        z=v.frame[:-32]
        z=z[:offset]+payload+z[offset+len(payload):]
        return replace(v,frame=z+digest(z))
    raw=hand(a,b)
    check(raw[:-1],'shape')
    check(raw+b'\x00','shape')
    for bit in (1,2,4,8,16,32,64,128,255):
        check(raw[:5]+bytes([bit])+raw[6:],'grant')
    for shift in (-1,1):
        check(handoff(a,b,k+shift,count,ZERO),'cut')
        check(handoff(a,b,k,count+shift,ZERO),'cut')
    check(handoff(a,b,k,count,link),'link')
    check(handoff(b,c,k,count,ZERO),'link')
    check(handoff(b,c,k,count,digest(b'different proof')),'link')
    check(hand(field(a,16,digest(b'invented ancestor')),b),'identity')
    check(hand(a,field(b,16,a.frame[16:48])),'identity')
    check(hand(a,field(b,8,pack('>Q',1))),'identity')
    check(hand(a,field(b,48,a.frame[48:80])),'identity')
    check(hand(a,field(b,80+40*k+8,b'\x01')),'row')
    check(hand(a,field(b,80+40*k+12,pack('>i',Q))),'onehot')
    check(hand(a,field(b,89,b'\x01')),'row')
    check(hand(a,replace(b,raw=b.raw[:k]+bytes([254])+b.raw[k+1:])),'source')
    check(hand(a,replace(b,state=a.state)),'index')
    check(hand(a,replace(b,state=b.state[:-1]+bytes([b.state[-1]^1]))),'index')
    check(hand(a,replace(b,checkpoint=a.checkpoint)),'checkpoint')
    check(hand(a,replace(b,checkpoint=b.checkpoint[:-1]+bytes([b.checkpoint[-1]^1]))),'checkpoint')
    for x in values:
        for y in values:
            if x.generation!=y.generation:
                validate(consume(digest(x.checkpoint)+x.checkpoint+y.frame,'resume')
                         == b'REJECT Recovery DENY_ALL\n')
                rejected['native_other_generation']+=1
    return dict(rejected)


def replay(root,file):
    (a,b),ids,origin,delta=inputs(file)
    k,count=delta[0],len(delta)
    # Reference states and migration link are fixed before Rust is compiled.
    first=branch(1,a,origin,ids[0],k,delta)
    second=branch(2,b,ids[0],ids[1],k,delta,first)
    third=branch(3,a,ids[1],ids[0],k,delta,second)
    profiles=[first,second,third]
    forward=oracle(first,second,k,count,ZERO)
    backward=oracle(second,third,k,count,digest(forward))
    anchors=b''.join([bytes.fromhex(FILES['TRAIN_LOCK']),digest(a),digest(b),*ids,
                      *[digest(v.state) for v in profiles],*[digest(v.checkpoint) for v in profiles],
                      digest(forward)])
    validate(len(anchors)==384)
    with build(root,anchors) as (consume,stamp,meta):
        measured=[measure(consume,v,k) for v in profiles]
        old,new,back=measured
        first_receipt=stamp(handoff(old,new,k,count,ZERO))
        validate(first_receipt==forward)
        second_receipt=stamp(handoff(new,back,k,count,digest(first_receipt)))
        validate(second_receipt==backward)
        # Re-open the original generation after both handoffs as an archive read.
        archived=consume(digest(first.checkpoint)+old.checkpoint+old.frame,'resume')
        validate(archived==first.state+pack('>I',N-k))
        negative=refusal(consume,stamp,measured,k,count,digest(first_receipt))
    views=list(map(expose,measured))
    validate(old.frame[80:-32]==back.frame[80:-32])
    validate(old.frame[80:80+40*k]==new.frame[80:80+40*k])
    for field in ('observed','last','proposed'):
        validate(views[0][field]==views[2][field])
    for field in ('scope_sha256','index_sha256','checkpoint_sha256','final_chain','frame_sha256'):
        validate(len({x[field] for x in views})==3)
    for i in range(8):
        validate(len({x['bucket_sha256'][i] for x in views})==3)
    pairs=Counter((LABELS[a[i]],LABELS[b[i]]) for i in delta)
    flow=[dict(source=CLASSES[i],target=CLASSES[j],count=m) for (i,j),m in sorted(pairs.items())]
    return dict(schema='hepta.live-rebind.v1',authority='DENY_ALL',executed=False,
        external_actions=0,production_updated=False,research_pointer=0,withdrawn_candidate=48,
        split='train',labels_consumed=False,source_sha256=FILES,**meta,
        raw_order=['alarm_query','alarm_set','alarm_remove','calendar_query','calendar_set',
                   'calendar_remove','weather_query'],routes=CLASSES,
        per_class_inputs='one-hot Q24 from locked int8 decisions, no logits',
        first_parent_kind='HLO1 experiment origin, no ancestral model asserted',
        origin_digest=origin.hex(),anchors_sha256=digest(anchors).hex(),profiles=views,
        changed=count,flow=flow,prefix=k,first_changed_sequence=k+1,last_changed_sequence=delta[-1]+1,
        common_hcf_rows_sha256=digest(old.frame[80:80+40*k]).hex(),
        unchanged=N-count,per_identity=dict(direct_forwards=N,checkpoint_forwards=k,
            resumed_forwards=N-k,receipts_per_complete_path=5*N),
        archived_exact_index=True,rollback_equal_rows=True,all_index_identities_distinct=True,
        suffix_sparse_and_full_frames_equal=True,verified_typed_handoffs=[forward.hex(),backward.hex()],
        negative=negative,total_negative=sum(negative.values()),
        source_pins={**PINS,**{name:digest((HERE/name).read_bytes()).hex()
                             for name in ('attest.rs','replay.py')},
                     'verify.py':digest((SOURCE/'verify.py').read_bytes()).hex()})


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('replay.py REPOSITORY ff-train.bin')
    print(json.dumps(replay(sys.argv[1],sys.argv[2]),indent=2,sort_keys=True))
