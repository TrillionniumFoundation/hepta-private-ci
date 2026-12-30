"""Reference codec -> three typed spans -> Rust journal -> reload the actual returned spans."""
from pathlib import Path
import sys,io,subprocess,tempfile,zlib,base64
from contextlib import contextmanager
import stage
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'role_growth'))
import codec as c
import grow,roles,matched,reader
from codec import (pack,sha,require,np,FIELD,KNOWN,json,MappingProxyType,ThetaMemory)
DIMS=(623,395,4560)
SIZE=sum(DIMS)*4
JOURNEY=(0,1,2,3,2,1,0)
SKETCH=('adapter.lexicon','base.pulse_orientation','head.role_clock')
CODE=['role_growth/'+k+'.py' for k in ('codec','eval_growth','grow')]+[
    'hia_theta.py','span_cell/reader.py','span_norm/matched.py','span_relation/roles.py',
    'span_relation/fill.py','role_bundle/journal.py']
def h(b):return bytes.fromhex(sha(b))
def f32(a):return np.asarray(a,dtype='<f4').tobytes()
def split(b):
    require(len(b)==SIZE)
    a=DIMS[0]*4
    m=a+DIMS[1]*4
    return b[:a],b[a:m],b[m:]

class Layout:
    def __init__(self):
        self.v=c.load()
        self.lex=sorted(KNOWN)
        self.items=tuple(self.v[-1].address.slots.items())
        self.scales=reader.B['scale']
        require(len(self.items)==3648 and self.scales==4096)
        self.graph=h(pack({p:sha((BASE.parent/p).read_bytes()) for p in CODE}))
        self.layout=h(pack([DIMS,SKETCH,'f32le',self.scales,[c.token(s).hex() for s in self.lex],
                [(b.hex(),i) for b,i in self.items]]))
        self.regions=[h(self.layout+pack([k,d])) for k,d in zip(SKETCH,DIMS,strict=True)]
        self.adapter=f32([KNOWN[k] for k in self.lex])
        self.base=f32(np.r_[np.ravel(reader.B['basis']),np.ravel(FIELD['role_to_side']),
                     FIELD['gain'],FIELD['max_anchor'],FIELD['max_span']])
        require((len(self.adapter),len(self.base))==tuple(4*d for d in DIMS[:2]))
        self.frames=[self.frame(g) for g in range(4)]
    def frame(self,g):
        head=np.zeros((912,5),dtype='<f4')
        v=self.v[g]
        if g:
            n=len(v.weights)
            head[:n,0]=1
            head[:n,1]=list(v.weights.values())
            head[:n,2:2+g]=v.support
        return self.adapter+self.base+head.tobytes()
    def wire(self,frames):
        header=h(frames[0])+self.graph+self.layout+b''.join(self.regions)
        return header+b''.join(b''.join(map(h,split(f)))+f for f in frames)
    def invoke(self,exe,frames):
        run=subprocess.run([exe],input=self.wire(frames),stdout=subprocess.PIPE,check=True)
        cur=io.BytesIO(run.stdout)
        records=[]
        payloads=[]
        for j,g in enumerate(JOURNEY):
            fields=[cur.readline(80).decode('ascii').strip() for _ in range(4)]
            require(all(len(t)==64 and len(bytes.fromhex(t))==32 for t in fields))
            row=dict(zip(('pft','bundle','journal','payload'),fields,strict=True))
            b=cur.read(SIZE)
            require(sha(b)==row['payload'] and b==frames[g])
            records.append(dict(row,index=j+1,model=g))
            payloads.append(b)
        require(not cur.read(1))
        for key in ('pft','bundle','journal'):require(len({r[key] for r in records})==7)
        return records,payloads
    def decode(self,b,g):
        a,m,v=split(b)
        require(a==self.adapter and m==self.base)
        head=np.frombuffer(v,dtype='<f4').reshape(912,5)
        require(np.isfinite(head).all() and not np.signbit(head).any() and
                (head==np.floor(head)).all() and head.max()<=65536)
        n=int(np.count_nonzero(head[:,0]))
        require(n==(0,693,693,912)[g] and (head[:n,0]==1).all() and not head[n:].any())
        if not g:return c.EMPTY,0
        require(not head[:,2+g:].any() and (head[:n,2:]<=2).all() and head[:n,2:].sum(1).min()>0)
        hist=head[:n,2:2+g].astype(int)
        if g==3:require((hist[693:,:2]==0).all() and (hist[693:,2]>0).all())
        require((hist[:693,0]>0).all())
        mem=ThetaMemory(backend='hia')
        for v in hist.T:z=mem.step(v*.5,dt=.27)
        expected=np.rint(np.minimum(1.,z*2.)*65536)
        if not np.array_equal(expected,head[:n,1]):raise ValueError('gain disagrees with HIA replay')
        gains={len(KNOWN)+i:int(x) for i,x in enumerate(head[:n,1])}
        idx=dict(self.items[:4*n])
        ledger=tuple(map(tuple,hist.tolist()))
        ident=sha(pack([g,[(k.hex(),i) for k,i in idx.items()],gains,ledger]))
        require(ident==self.v[g].version)
        return c.FrozenView(c.Book(MappingProxyType(idx)),MappingProxyType(gains),ident,ledger),mem.native_calls
    @contextmanager
    def install(self,b):
        # Only for this isolated, single-threaded CLI. Restore even after an exception.
        a,m,_=split(b)
        require(a==self.adapter and m==self.base)
        lex=dict(zip(self.lex,map(int,np.frombuffer(a,dtype='<f4')),strict=True))
        src=np.frombuffer(m,dtype='<f4').astype(float)
        pulse=src[:387].reshape(3,129)/self.scales
        pulse.flags.writeable=False
        params=dict(FIELD,entries=lex,role_to_side=src[387:391].reshape(2,2).astype(int).tolist(),
                   gain=src[391:393].tolist(),max_anchor=int(src[393]),max_span=int(src[394]))
        require(np.array_equal(pulse,reader.PULSE) and params==FIELD)
        save=grow.KNOWN,roles.FIELD,reader.PULSE,matched.PULSE,roles.PULSE
        try:
            grow.KNOWN=MappingProxyType(lex)
            roles.FIELD=params
            reader.PULSE=matched.PULSE=roles.PULSE=pulse
            yield
        finally:
            grow.KNOWN,roles.FIELD,reader.PULSE,matched.PULSE,roles.PULSE=save
    def consume(self,frames,full=False,cache=None):
        views=[]
        calls=0
        answers=[]
        for b,g in zip(frames,JOURNEY,strict=True):
            v,k=self.decode(b,g)
            views.append(v)
            calls+=k
            with self.install(b):
                txt='Alba praised Miro. Miro quietly praised Dara.'
                pair,_,_=c.read(roles.Relation(txt),'Who did Miro praise?',v)
                answers.append(txt[slice(*pair)])
        require(answers==['Alba','Dara','Alba','Dara','Alba','Dara','Alba'])
        require(views[:3]==views[:3:-1])
        row=dict(native_calls=calls,answers=answers,views=[v.version for v in views])
        if full:
            streams,archive=c.inputs(cache)
            data=json.loads(c.test_bytes(archive))['data']
            old=json.loads((c.HERE/'RESULTS.json').read_bytes())
            with self.install(frames[3]):
                out,docs,info=c.infer(data,streams,views[1:4],views[3])
            require(sha(pack(out))==old['predictions'] and len(out)==11590)
            # Re-evaluate each rollback head, rather than relying solely on identity.
            seen=[[],[],[]]
            with self.install(frames[6]):
                for a in data:
                    for p in a['paragraphs']:
                        d=roles.Relation(p['context'])
                        for t in p['qas']:
                            q=t['question']
                            common=d.scores(q)
                            for j,v in enumerate(views[4:]):
                                seen[j].append(c.read(d,q,v,shared=common)[0])
            for j,l in enumerate(seen):require(l==[t[-1][3-j] for t in out])
            row.update(n=len(out),predictions=sha(pack(out)),rollback_answers=[sha(pack(t)) for t in seen],
                exact_novel={k:old['results']['novel'][k]['exact'] for k in ('old','gen1','gen2','gen3')})
        return row
def native(exe,compiled):
    layout=Layout()
    rows,buffers=layout.invoke(exe,layout.frames)
    fake=layout.frames.copy()
    bad=bytearray(fake[1])
    offset=SIZE-4*DIMS[2]+4
    val=int.from_bytes(bad[offset:offset+4],'little')
    bad[offset:offset+4]=f32([int(np.frombuffer(val.to_bytes(4,'little'),dtype='<f4')[0])^1])
    fake[1]=bytes(bad)
    fraudulent,outs=layout.invoke(exe,fake)
    require(rows[0]==fraudulent[0] and rows[1]['bundle']!=fraudulent[1]['bundle'])
    try:layout.decode(outs[1],1)
    except ValueError as err:require(str(err)=='gain disagrees with HIA replay')
    else:raise ValueError('incorrect Q16 level was accepted')
    payload=b''.join(buffers)
    report=dict(graph=layout.graph.hex(),layout=layout.layout.hex(),authority='DENY_ALL',
        external_actions=0,revision=stage.REVISION,compiled=compiled,dimensions=DIMS,
        bytes_per_view=SIZE,rows=rows,concat=sha(payload),inference=layout.consume(buffers),
        semantic_negative=dict(bundle=fraudulent[1]['bundle'],byte_offset=offset,
                accepted_by_owner=True,accepted_by_hia=False))
    return report,base64.b64encode(zlib.compress(payload,9))+b'\n'

def independent(report,encoded,cache=None):
    layout=Layout()
    require(report['graph']==layout.graph.hex() and report['layout']==layout.layout.hex())
    require(len(encoded)<=100000 and encoded.endswith(b'\n'))
    z=zlib.decompressobj()
    data=z.decompress(base64.b64decode(encoded[:-1],validate=True),SIZE*7+1)
    require(z.eof and not z.unused_data and not z.unconsumed_tail)
    require(len(data)==SIZE*7 and sha(data)==report['concat'])
    buffers=[data[i:i+SIZE] for i in range(0,len(data),SIZE)]
    for b,r,g in zip(buffers,report['rows'],JOURNEY,strict=True):
        require(r['payload']==sha(b) and r['model']==g and b==layout.frames[g])
    more=layout.consume(buffers,True,cache)
    require(all(report['inference'][k]==more[k] for k in report['inference']))
    return dict(more,concat=report['concat'],authority='DENY_ALL',external_actions=0)

if __name__=='__main__':
    if sys.argv[1:2]==['check'] and len(sys.argv) in (2,3):
        result=independent(json.loads((BASE/'NATIVE.json').read_bytes()),
                           (BASE/'READBACK.z.base64').read_bytes(),sys.argv[2] if len(sys.argv)==3 else None)
        require(result==json.loads((BASE/'REPLAY.json').read_bytes()))
        print(json.dumps(result,sort_keys=True))
    elif sys.argv[1:2]==['native'] and len(sys.argv)==3:
        with tempfile.TemporaryDirectory() as t:
            report,out=native(*stage.compile_owner(Path(sys.argv[2]).resolve(),Path(t)))
        require(json.loads(pack(report))==json.loads((BASE/'NATIVE.json').read_bytes()))
        require(zlib.decompress(base64.b64decode(out))==zlib.decompress(
                base64.b64decode((BASE/'READBACK.z.base64').read_bytes())))
        print(report['concat'])
    else:raise SystemExit('native CHECKOUT | check [INPUT_CACHE]')
