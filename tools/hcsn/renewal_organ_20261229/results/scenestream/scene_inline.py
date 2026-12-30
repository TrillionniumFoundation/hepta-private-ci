"""Drop-in one-pass interface. Keep the 268-byte index inside unused slots 494..505."""
import ctypes as C, json, os, sys, tempfile
from pathlib import Path
from collections import Counter, defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from scene_stream import (SOURCE,ROOM,INPUT,PRED,CHILD,checked,digest,group,template,
                          measure,V,State,Codes,Order,COUNT)
from scene_legacy import bind
OFFSET=494*24
END=OFFSET+C.sizeof(Codes)+C.sizeof(Order)

class OrderView:
    """Only queries read 488..491. The underlying state stays immutable."""
    def __init__(self,data,owner):
        self.data=data
        self.a=owner
        self.first=Order.from_buffer(data,OFFSET+C.sizeof(Codes))
    def __getitem__(self,i):
        if 488*3<=i<492*3:
            k,s=divmod(i-488*3,3)
            t=self.first[4*(self.a-1)+k]
            return (int(t>0),0,t)[s]
        return self.data[i]

class Stream:
    def __init__(self,src,roomlib):
        if not __debug__ or sys.byteorder!='little' or C.sizeof(V)!=8:raise RuntimeError('require native little-endian 64-bit, no -O')
        os.environ['TMPDIR']=tempfile.tempdir=str(HERE)
        for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
        for path,files in ((src,SOURCE),(roomlib,ROOM)):
            for name,sig in files.items():checked(path/name,sig)
        sys.path[:0]=[str(src),str(roomlib)]
        from story_scene import Scene,BLOCKS
        from story_cell import ident,LOC,text,TOKENS
        from story_organ import set_up,seal
        from room_native import Kernel
        self.old=set_up(src/'story_field.json',src/'lexical_head.json',src/'eventfield.b64')['main']
        assert seal(self.old.w)==CHILD
        self.scene=Scene(self.old.w,self.old.eng,self.old.codebook,False)
        self.names=TOKENS
        self.ident,self.text,self.rooms=ident,text,LOC
        self.lib,self.sha=bind()
        self.native=Kernel(roomlib/'build0'/'room9.so')
        self.f=C.cast(self.old.eng.fn,V)
        self.r=C.cast(self.native.fn['fast32'],V)
        self.w=self.scene.field
        assert max(max(b)for b in BLOCKS.values())<494 and END<=C.sizeof(State)
    def scan(self,story):
        """Build without a question. Only the return tuple is needed afterwards."""
        s,ns,buf=template(self.scene,story,'')
        assert all(0<d<488 and 0<=x<494 and 0<=g<494 for op,d,x,g,k,t in s)
        z=State()
        st=COUNT()
        code=self.lib.scan(self.f,self.r,self.w,buf,len(s),z,Codes.from_buffer(z,OFFSET),
                           Order.from_buffer(z,OFFSET+C.sizeof(Codes)),st)
        if code:raise ValueError(('scan',code))
        return z,ns,bool(s)
    def loc(self,snapshot,a,b=0):
        """a=1..25. b=0 current, b=1..9 predecessor. No change of the snapshot."""
        if not (type(a) is int and 1<=a<=25 and type(b) is int and 0<=b<=9):raise ValueError('indices')
        c=Codes.from_buffer(snapshot[0],OFFSET)[a-1]
        c1,y=self.native.step('fast32',c,10,b)
        assert c==c1
        return y
    def all_locations(self,snapshot):
        """25 groups [current, before 1, ..., before 9]. Zero means unknown."""
        ex=(C.c_uint8*250)()
        n=U64()
        assert self.lib.sparse(self.r,Codes.from_buffer(snapshot[0],OFFSET),ex,C.byref(n))==0
        return bytes(ex)
    def ask(self,snapshot,q):
        z,ns,has=snapshot
        if not has:return ''
        u=self.text(q)
        target=group(u)
        if target in ('past','present','list'):
            p=[self.ident(x)for x in u.split()if self.ident(x)]
            if not p or not 1<=p[0]<=25:return ''
            a=p[0]
            if target=='list':
                if a>21:return ''
                return self.scene.decode(q,OrderView(z,a),ns)
            b=0
            if target=='past':
                if len(p)!=2 or p[-1]not in self.rooms:return ''
                b=p[-1]-25
            y=self.loc(snapshot,a,b)
            return self.names[25+y] if y else ''
        return self.scene.decode(q,z,ns)

U64=C.c_uint64

def checks(st):
    from story_scene import Scene
    # An alias in the old ledger can corrupt a history answer even when the subject never moved.
    actors=st.names[1:9]
    lines=[f'{a} gave the apple to {b}.'for a,b in zip(actors,actors[1:])]
    q='Where was Emily before the garden?'
    assert st.old.infer(lines,q,True)==actors[-1]
    assert st.scene.infer(lines,q,True)==st.ask(st.scan(lines),q)==''
    # An unchanged location code cannot reproduce first acquisition order or its lexical result.
    seq=['Mary got the milk.','Mary got the football.','Mary dropped the milk.','Mary got the milk.']
    q='What is Mary carrying?'
    z=st.scan(seq)
    assert st.scene.decode(q,z[0],z[1])=='football,milk'
    assert st.ask(z,q)==st.scene.infer(seq,q,True)=='milk,football'
    # Old transfer=False semantics do not immediately copy the receiver's position.
    seq=['Mary went to the bedroom.','John went to the kitchen.',
         'Mary got the apple.','Mary gave the apple to John.']
    q='Where is the apple?'
    strict=Scene(st.old.w,st.old.eng,st.old.codebook,True)
    assert st.ask(st.scan(seq),q)==st.scene.infer(seq,q,True)=='bedroom'
    assert strict.infer(seq,q,True)=='kitchen'
    # Same location states. Directed spatial query depends on the separate spatial graph.
    s1=st.scan(['The kitchen is north of the bedroom.'])
    s2=st.scan(['The kitchen is south of the bedroom.'])
    q='How do you go from the bedroom to the kitchen?'
    rev='How do you go from the kitchen to the bedroom?'
    assert st.all_locations(s1)==st.all_locations(s2)==bytes(250)
    assert st.ask(s1,q)==st.ask(s2,rev)=='n' and st.ask(s2,q)==st.ask(s1,rev)=='s'
    # The event order is chronological after the stable parser sort, not necessarily the input order.
    s3=st.scan(['Mary went to the bedroom in the evening.','Mary went to the kitchen in the morning.'])
    assert st.loc(s3,1)==1 and st.loc(s3,1,1)==2
    # Empty, repeats and 0 are distinct supported cases.
    assert st.all_locations(st.scan([]))==bytes(250)
    seq=['Mary went to the kitchen.','Mary went to the bedroom.',
         'Mary is no longer in the bedroom.','Mary went to the bedroom.']
    assert st.loc(st.scan(seq[:3]),1)==0
    assert st.loc(st.scan(seq),1,1)==2
    return dict(alias=True,acquisition=True,transfer=True,spatial=True,sort=True,
                empty=True,unknown=True,repeat=True)

def run(src,roomlib,inpath):
    st=Stream(src,roomlib)
    adversarial=checks(st)
    rows=[json.loads(x)for x in checked(inpath,INPUT).splitlines()]
    assert len(rows)==20000 and all(set(row)=={'question','story'}for row in rows)
    stories=defaultdict(list)
    for i,row in enumerate(rows):stories[tuple(row['story'])].append(i)
    results=[None]*len(rows)
    n=Counter()
    cost=defaultdict(Counter)
    for story,indices in stories.items():
        frozen=measure(cost,'scan_inline',st.scan,story)
        z=frozen[0]
        before=bytes(z)
        for i in indices:results[i]=measure(cost,'ask',st.ask,frozen,rows[i]['question'])
        ex=measure(cost,'sparse_all',st.all_locations,frozen)
        assert before==bytes(z)
        # Unoverlaid reference buffers, all targets expanded by fast32 without any shortcut.
        s,ns,buf=template(st.scene,story,'')
        standalone,ids,order,stats=State(),Codes(),Order(),COUNT()
        assert st.lib.scan(st.f,st.r,st.w,buf,len(s),standalone,ids,order,stats)==0
        assert before==bytes(standalone)[:OFFSET]+bytes(ids)+bytes(order)+bytes(standalone)[END:]
        st.lib.expand.argtypes=[V]*4
        full=(C.c_uint8*250)()
        assert st.lib.expand(st.r,ids,standalone,full)==0
        assert ex==bytes(full)
        n.update(dict(stories=1,indices_equal=1,all_equal=250,retained_immutable=1))
    outsha=digest(b''.join((json.dumps(x,ensure_ascii=False)+'\n').encode()for x in results))
    return dict(tests=adversarial,counts=n,rows=len(rows),input=INPUT,child=CHILD,output=outsha,
                output_matches_sealed=outsha==PRED,timing=cost,bridge_sha=st.sha,
                field_bytes=C.sizeof(State),offset=OFFSET,end=END,extra_bytes=0,
                source=digest(Path(__file__).read_bytes()))
if __name__=='__main__':
    print(json.dumps(run(*[Path(x).resolve()for x in sys.argv[1:]]),sort_keys=True,indent=1))
