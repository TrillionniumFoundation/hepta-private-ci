"""Build five direct HIA decoders. Verify their native output, then replay TRAIN only."""
import json,sys,subprocess,tempfile,ctypes as C
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import semantic_port as p,semantic_train as st
from semantic_port import sha,require
from bank_core import build
ORIGIN='617f00ab2369067ea302a609510c1e3674610da632d9bfc27fcff065268f5d5e'
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
class Port(p.Port):
    def __init__(self,head,d):
        require(d in (3,5,7,10,24),'radius')
        super().__init__(head,0)
        for phase,x in enumerate(self.input):
            for i in range(40):
                x[7+12*i:17+12*i]=[d if (i+3*phase)%5<2 else -d]*10
def load(path,identity):
    require(sha(path.read_bytes())==identity,'image')
    f=C.CDLL(str(path.resolve())).streamframe
    f.argtypes=[C.c_void_p,C.c_size_t]*2
    f.restype=C.c_uint64
    return f
def check_stream(f,d,evil=False):
    p.f=f
    z=Port('gate',d)
    # 4096 masks, then independent words and per-component noise at every beat.
    state=1019
    def rand():
        nonlocal state
        state=(1664525*state+1013904223)&0xffffffff
        return state
    n=0;wrong=0
    for m in range(5120):
        if m<4096:
            w=[m%64,m//64,0,0]
        else:
            w=[rand()>>22 for _ in range(4)]
            for i in range(40):
                z.input[m%5][7+12*i:17+12*i]=[rand()%(2*d+1)-d for _ in range(10)]
        raw=z.step(w)
        n+=1
        wrong+=int(raw[312:316]!=w)
        if evil:continue
        require(raw[232:236]==w==raw[312:316],'recovery')
        b=p.params
        mask=(w[0]&63)+64*(w[1]&63)
        target=[sum(y for j,y in enumerate(v)if mask&(1<<j))for v in b['scores'].values()]
        target[23]+=b['selector_bias']
        x=[v-1024*(v>=512)for v in w]
        target.extend(sum(v*y for v,y in zip(x,row))for row in b['coords'])
        require(raw[236:271]==target==raw[316:351],'projection')
    return dict(calls=n,selected_word_errors=wrong,port=z.audit)
def replay(deps,root,training,origin,bank,old):
    global worker,metric,refine
    pins=json.loads((HERE/'semantic_pins.json').read_bytes())
    base=Path(root).resolve()
    for k,h in pins.items():require(sha((base/k).read_bytes())==h,'code')
    require(sha(Path(bank).read_bytes())==p.BANK and sha(Path(origin).read_bytes())==ORIGIN,'input')
    p.params=json.loads(Path(bank).read_bytes())
    p.names=tuple(p.params['scores'])+tuple('coord.'+str(i)for i in range(9))
    js=HERE/'frontier_generate.cjs'
    front=HERE/'frontier.json'
    expected=json.loads((HERE/'frontier_generate.json').read_bytes())
    require(front.read_bytes()==subprocess.check_output(['node',HERE/'endpoint_frontier.cjs',bank]),'certificate')
    table={};reports={}
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        tmp=Path(td)
        for z in expected:
            d=z['d']
            src=tmp/f'tap{d}.hepta';so=tmp/f'tap{d}.so'
            cmd=['node',js,bank,front,origin,str(d),src]
            require(json.loads(subprocess.check_output(cmd))==expected,'generation')
            meta=build(deps,src.read_text(),so)
            require(z['program']==meta['source'] and meta['compiler']==COMPILER,'implementation')
            table[d]=load(so,meta['elf'])
            reports[d]=dict(build=meta,synthetic=check_stream(table[d],d))
        prev=build(deps,Path(origin).read_text(),tmp/'prev.so')
        oldf=load(tmp/'prev.so',prev['elf'])
        control={d:check_stream(oldf,d,True)for d in table}
    # All code has already been loaded. The anonymous reference hashes below
    # are used after an arm completes and are never made available to act().
    compare=json.loads(Path(old).read_bytes())
    sys.path.insert(0,str(base/'results/blocks'))
    import world_worker as worker,world_metric as metric,world_refine as refine
    st.metric=metric
    seq=[z for g in ('MNIST','Random','Version2')for z in metric.group_rows(Path(training),g,'train')]
    require(len(seq)==168 and sum(len(w['steps'])for w in seq)==2592,'scope')
    worker.Model().act(dict(board=[[0.,.1,0.],[.5,.1,.5]],side=.1524,text='Move 1 above 2.',decoration='digit'),'initial')
    def no_io(event,args):
        if event in ('open','os.listdir','os.scandir','subprocess.Popen','os.system','socket.connect'):
            raise RuntimeError('IO during inference')
    sys.addaudithook(no_io)
    Native=p.model_factory(worker,refine)
    p.Port=Port
    for d,f in table.items():
        p.f=f
        for arm in ('initial','edited'):
            results,_=st.run(seq,Native('gate',d),arm)
            expected=compare['arms'][arm+'_gate3']
            normalized=json.loads(json.dumps(results))
            require({k:v for k,v in normalized.items()if k!='port'}==
                    {k:v for k,v in expected.items()if k!='port'},'trajectory or cost')
            reports[d][arm]={k:results[k]for k in ('actions_sha','boards_sha','per_step_frames_sha','native_frames','port')}
    print(json.dumps(dict(reference=prev,old_out_of_domain_integer_control=control,heads=reports),
                     sort_keys=True,separators=(',',':')))
if __name__=='__main__':replay(*sys.argv[1:])
