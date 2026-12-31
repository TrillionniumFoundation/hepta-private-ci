"""Direct HXB1 row writer with bounded signed coefficients."""
import argparse,ctypes,hashlib,json,struct,sys,tempfile
from pathlib import Path
def sha(raw):return hashlib.sha256(raw).hexdigest()

def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('write65',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='58bdf3a3d151b88ea7ebe37e4722576f071dccfddce2a833286ff093def34d98'
FROZEN={"core":"eb15d8564de997c2664d5c81f86ff3a4bf7c11fe7c16bdedefce228a297897ac","object":"acedabec0e9640b97ffcc21bb9027a9645a0eb96eb1eaee596a6994b260298cd","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"10b92550718037e674292f0d3f4e047771230d99baf97ab25da9a4ddb24d08b0","bytes":17808,"rebuilt_twice":True}
"""Four-symbol physical HXB1 edits, no archived code execution or text corpus."""
import struct,math,hashlib,json,sys,ctypes,tempfile,re
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
ALPHABET=bytes((10,32,33,36,38,39,44,45,46,51,58,59,63))+bytes(range(65,91))+bytes(range(97,123))
N=len(ALPHABET)
HEADER=struct.Struct("<4sB4Hd")
def check(x,label="verification"):
    if not x:raise ValueError(label)
def sha(x):return hashlib.sha256(x).hexdigest()
def unpack(data):
    magic,width,*sizes,unit=HEADER.unpack_from(data)
    check(magic==b"HXB1" and width==8 and math.isfinite(unit) and unit>0)
    p=HEADER.size
    bb=data[p:p+130]
    bias=struct.unpack("<65e",bb)
    check(all(math.isfinite(x)for x in bias))
    p+=130
    layers=[]
    for h,total in enumerate(sizes,1):
        layer={}
        maximum=-1
        for _ in range(total):
            key=int.from_bytes(data[p:p+h],"little")
            n=data[p+h]
            p+=h+1
            symbols=data[p:p+n]
            scale=data[p+n]
            coeff=struct.unpack_from("<%db"%n,data,p+n+1)
            p+=2*n+1
            check(maximum<key<N**h and 1<=n<=N and sorted(set(symbols))==list(symbols)and max(symbols)<N and scale>0)
            maximum=key
            layer[key]=(scale,dict(zip(symbols,coeff)))
        layers.append(layer)
    check(len(data)==p)
    return tuple(map(F,bias)),F(unit),layers
def pack(net):
    b,unit,layers=net
    pieces=[HEADER.pack(b"HXB1",8,*map(len,layers),float(unit)),struct.pack("<65e",*map(float,b))]
    for h,layer in enumerate(layers,1):
        for key,(scale,z)in sorted(layer.items()):
            ids=sorted(z)
            pieces.extend((key.to_bytes(h,"little"),bytes([len(ids),*ids,scale]),struct.pack("<%db"%len(ids),*[z[i]for i in ids])))
    return b"".join(pieces)
def index(s):
    return sum(N**i*ALPHABET.index(c)for i,c in enumerate(reversed(s[-4:])))
def scores(net,s):
    b,unit,layers=net
    result=list(b)
    key=index(s)
    for h,layer in enumerate(layers,1):
        if len(s)<h:break
        scale,z=layer.get(key%N**h,(0,{}))
        for i,x in z.items():result[i]+=unit*(scale*x)
    return result
def proposed(net,phrase):
    for t in range(4,len(phrase)):
        prefix=phrase[t-4:t]
        code=index(prefix)
        sym=ALPHABET.index(phrase[t])
        scale,z=net[2][-1].get(code,(0,{}))
        values=scores(net,prefix)
        gap=values[sym]-max(x for j,x in enumerate(values)if j!=sym)
        current=scale*z.get(sym,0)
        need=math.ceil((2-gap)/net[1])+current
        yield prefix,code,sym,scale,current,need,gap
TARGETS=[b"HIA neuron\n",b"HIA cell\n",b"PFT field\n",b"Theta phase\n"]

def build_read(deps,src,work):
    check(sha(src.read_bytes())==READ_SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('read65',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

READ_SRC='46953967a2eb3a91f36c41f74552e651c45ffcc8d4d1e00150cf70e111bbb4fe'
FROZEN_READ={"core":"387f26487afa9c72632c52ec464573372c77f8be4ba800dbe415ee0cef0d3ae4","object":"6f9bfb52c6430829113deb499581246919b0b0fbdbcfac770d4f6844603c41a0","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"607e1a60ebc8084c95f0b939e029be76bae6c2ebc930a99b3150c727515dcc60","bytes":17808,"rebuilt_twice":True}

class Reader:
    def __init__(self,dll):
        self.sha=hashlib.sha256()
        self.f=ctypes.CDLL(str(dll.resolve())).read65
        self.f.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        self.f.restype=ctypes.c_uint64
        self.calls=self.bad=self.flips=0
        self.max_error=F(0)
    def run(self,words):
        data=struct.pack("<325Q",*words)
        inp=ctypes.create_string_buffer(data)
        out=ctypes.create_string_buffer(b"\xfe"*536,536)
        check(self.f(inp,2600,out,536)==0 and inp.raw[:-1]==data)
        *raw,pick,bad=struct.unpack("<67Q",out.raw)
        self.sha.update(data+out.raw)
        self.calls+=1
        self.bad+=bad
        return raw,pick,bad
    def boundaries(self):
        empty=[0]*325
        check(self.run(empty)[1:]==(0,0))
        for j in (0,1,2,3,4,160,161,164,320,321,324):
            x=empty.copy()
            x[j]=2**64-1
            check(self.run(x)[1:]==(0,1))
        x=[2**53,*[65535]*4]*65
        check(self.run(x)[1:]==(0,0))
    def evaluate(self,net):
        b,unit,layers=net
        scale=1<<36
        origin=1<<52
        u=round(unit*scale)
        check(u==24622422)
        den=max(unit.denominator,*(t.denominator for t in b))
        num=int(den*unit)
        check(all((t*scale).denominator==1 for t in b))
        bias=[int(t*den)for t in b]
        template=[y for t in b for y in [origin+int(t*scale),0,0,0,0]]
        tested=changed=ties=shallow=0
        for h,keys in enumerate([[0],*layers]):
            for key in keys:
                words=template.copy()
                integer=[0]*65
                for n in range(1,h+1):
                    factor,row=layers[n-1].get(key%65**n,(0,{}))
                    for j,w in row.items():
                        integer[j]+=factor*w
                        words[j*5+n]=factor*256+w%256
                got,pick,bad=self.run(words)
                check(not bad)
                exact=[v+x*num for v,x in zip(bias,integer)]
                want=[template[j*5]+(x+4*32640)*u for j,x in enumerate(integer)]
                check(want==got and pick==max(range(65),key=want.__getitem__))
                exact_arg=max(range(65),key=exact.__getitem__)
                changed+=pick!=exact_arg
                order=sorted(exact,reverse=True)
                gap=order[0]-order[1]
                ties+=gap==0
                shallow+=gap*scale<=4*32640*den
                self.max_error=max(self.max_error,max(map(abs,integer))*abs(F(u,scale)-unit))
                tested+=1
        self.flips+=changed
        return dict(candidate_logit_classes=tested,top_changes=changed,exact_top_ties=ties,
                    gaps_at_or_below_double_roundoff=shallow)
    def generate(self,net,phrase):
        prefix=phrase[:4]
        biases,unit,layers=net
        for _ in range(len(phrase)-4):
            words=[]
            k=index(prefix)
            for i,b in enumerate(biases):
                words.append((1<<52)+int(b*(1<<36)))
                for j,l in enumerate(layers,1):
                    factor,d=l.get(k%65**j,(0,{}))
                    words.append(256*factor+d.get(i,0)%256)
            values,top,bad=self.run(words)
            check(not bad and top==max(range(65),key=values.__getitem__))
            prefix+=bytes([ALPHABET[top]])
        check(prefix==phrase)
    def summary(self):
        return dict(calls=self.calls,bad=self.bad,flips=self.flips,max_error=float(self.max_error),
                    absolute_error_bound=4*32640/(2*(1<<36)),digest=self.sha.hexdigest())

class Writer:
    def __init__(self,dll):
        self.sha=hashlib.sha256()
        self.f=ctypes.CDLL(str(dll.resolve())).write65
        self.f.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        self.f.restype=ctypes.c_uint64
        self.calls=self.bad=0
    def raw(self,need,scale,i,z):
        raw=struct.pack("<68Q",need,scale,i,*z)
        rr=ctypes.create_string_buffer(raw)
        out=ctypes.create_string_buffer(b"\xfe"*544,544)
        check(self.f(rr,544,out,544)==0 and rr.raw[:-1]==raw)
        u,d,status,*octets=struct.unpack("<68Q",out.raw)
        ok=1<=need<=65025 and 0<=i<65 and scale<=255 and max(z)<=255
        if scale==0:ok=ok and set(z)=={128}
        if ok:
            factor=scale or min(255,math.ceil(F(need,127)))
            n=math.ceil(F(need,factor))
            shift=max(n-127,0)
            coeff=[x-128-shift for x in z]
            coeff[i]=n-shift
            ok=all(-128<=v<=127 for v in coeff)
        self.calls+=1
        self.sha.update(raw+out.raw)
        if not ok:
            self.bad+=1
            check(status==1 and out.raw[:16]+out.raw[24:]==b"\xfe"*536)
            return None
        check(status==0 and u==factor and d==shift and octets==[x%256 for x in coeff])
        return u,d,{j:v if v<128 else v-256 for j,v in enumerate(octets)if v}
    def verify(self):
        for scale in range(256):
            i=scale%65
            for k in (1,126,127,128,254,255,256):
                m=k*(scale or 255)
                for n in (m-1,m,m+1):
                    self.raw(n,scale,i,[128]*65)
            x=[128]*65
            x[(i+1)%65]=0
            check(self.raw((scale or 255)*128,scale,i,x) is None)
        for i in range(68):
            data=[1,1,0]+[128]*65
            data[i]=2**64-1
            check(self.raw(*data[:3],data[3:])is None)
        for i in range(65):
            x=[128]*65
            x[i]=129
            check(self.raw(1,0,i,x)is None)
    def summary(self):
        return dict(calls=self.calls,rejected=self.bad,digest=self.sha.hexdigest())
def encode_row(key,row):
    scale,z=row
    keys=sorted(z)
    return key.to_bytes(4,"little")+bytes([len(keys),*keys,scale])+struct.pack("<%db"%len(keys),*[z[i]for i in keys])
def commit(base,children,edit,proof):
    b,unit,layers=base
    changed=dict(layers[-1])
    rules={}
    for phrase in children:
        for tag,c,sym,scale,current,need,gap in proposed(base,phrase):
            if c in rules and rules[c]!=sym:raise ValueError("incompatible four-symbol context")
            rules[c]=sym
    receipt=[]
    for tag,c,sym,scale,current,need,gap in proposed(base,edit):
        if c in rules:
            if rules[c]!=sym:raise ValueError("incompatible four-symbol context")
            continue
        rules[c]=sym
        if gap>=2:continue
        old=changed.get(c,(0,{}))[1]
        check(need>0,"domain")
        result=proof.raw(need,scale,sym,[old.get(i,0)+128 for i in range(65)])
        check(result is not None,"infeasible")
        factor,shift,z=result
        record=(factor,z)
        changed[c]=record
        row=encode_row(c,record)
        oldbytes=encode_row(c,(scale,old))if scale else b""
        receipt.append(dict(address=c,symbol=sym,required=need,prior_scale=scale,
                 scale=factor,shift=shift,prior_sha256=sha(oldbytes),new_row=row.hex()))
    network=(b,unit,layers[:-1]+[changed])
    # Reload the exact byte format before any functional test.
    child=unpack(pack(network))
    check(child==network)
    check(child[:2]==base[:2]and child[2][:-1]==layers[:-1])
    modifications={k for k in set(changed)|set(layers[-1])if changed.get(k)!=layers[-1].get(k)}
    check(modifications=={v["address"]for v in receipt})
    check(sum(map(len,child[2]))<=65+65**2+65**3+65**4)
    for row in receipt:
        c=row["address"]
        # Non-target logit differences are invariant even when the original byte scale saturates.
        i=row["symbol"]
        old=layers[-1].get(c,(0,{}))[1]
        z=changed[c][1]
        delta=[row["scale"]*z.get(k,0)-row["prior_scale"]*old.get(k,0)for k in range(65)if k!=i]
        check(set(delta)=={-row["scale"]*row["shift"]})
        if row["shift"]:
            # No alternative scale keeping every other absolute coefficient can reach this threshold.
            other=[x*row["prior_scale"]for j,x in old.items()if j!=i]
            check(not any(127*u>=row["required"]and all(x%u==0 and -128<=x//u<=127 for x in other)for u in range(1,256)))
    replay=[greedy(child,x)for x in children+[edit]]
    return child,dict(patch=receipt,replay=replay,digest=sha(pack(child)),bytes=len(pack(child)),
                      changed=len(modifications),all_other_classes=sum(65**k for k in range(5))-len(modifications))
def greedy(net,text):
    prompt=text[:4]
    margins=[]
    probabilities=[]
    for _ in range(len(text)-4):
        v=scores(net,prompt)
        x=max(range(65),key=lambda i:v[i])
        margins.append(v[x]-max(t for i,t in enumerate(v)if i!=x))
        probabilities.append(1/math.fsum(math.exp(float(y-v[x]))for y in v))
        prompt+=bytes([ALPHABET[x]])
    check(prompt==text and min(margins)>=2,"retained target")
    return dict(text=prompt.decode("ascii"),steps=len(prompt)-4,minimum_margin=float(min(margins)),minimum_probability=min(probabilities))
def branches(raw,engine,reader,outdir=None):
    net=unpack(raw)
    check(pack(net)==raw)
    a,b,c,t=TARGETS
    runs={}
    for name,first in [("neuron",a),("cell",b)]:
        support=[]
        stage=net
        entries=[]
        for phrase in [first,c,t]:
            stage,r=commit(stage,support,phrase,engine)
            support.append(phrase)
            entries.append(r)
        native=reader.evaluate(stage)
        for text in support:reader.generate(stage,text)
        before=sha(pack(stage))
        try:commit(stage,support,b if name=="neuron"else a,engine)
        except ValueError as e:check(str(e)=="incompatible four-symbol context")
        else:raise ValueError("missed conflict")
        check(sha(pack(stage))==before)
        repeated,retry=commit(stage,support,first,engine)
        check(repeated==stage and not retry["patch"])
        footprint={r["address"]for step in entries for r in step["patch"]}
        restored=stage[2][-1].copy()
        for k in footprint:
            if k in net[2][-1]:restored[k]=net[2][-1][k]
            else:del restored[k]
        check(pack((net[0],net[1],net[2][:-1]+[restored]))==raw)
        runs[name]=dict(native=native,rounds=entries,covered_four_symbol_keys=len(footprint),
             unchanged_classes=sum(65**k for k in range(5))-len(footprint),collision_rejected=True,
             identical_reissue=True,restored_parent_sha256=sha(raw))
        if outdir is not None:
            with (outdir/(name+".hxb")).open("xb")as f:f.write(pack(stage))
    return runs
def lexicon(program,vocab):
    def norm(t):return tuple(re.findall("[a-z0-9]+",t.lower().replace("'","").replace("’","")))
    aliases={}
    keys=set()
    for row in vocab.splitlines():
        k,items=row.split("\t")
        check(k not in keys)
        keys.add(k)
        for s in items.split("|"):aliases.setdefault(norm(s),set()).add(k)
    check(len(keys)==73)
    rows=[]
    for i,row in enumerate(program.splitlines()):
        j,needed,extra=row.split("\t")
        core=needed.split()
        check(i==int(j) and len(core) in (1,2))
        weights={k:12 if len(core)==1 else 10 for k in core}
        for item in extra.split():
            k,v=item.split(":")
            check(k not in weights)
            weights[k]=int(v)
        check(set(weights)<=keys)
        low=-5*len(core)+sum(min(v,0)for v in weights.values())
        high=-5*len(core)+sum(max(v,0)for v in weights.values())
        check(-40<=low<=high<=40)
        rows.append((low,high))
    check(len(rows)==77)
    def read(s):
        x=norm(s)
        features=set()
        for i in range(len(x)):
            for j in range(i+1,len(x)+1):features.update(aliases.get(x[i:j],set()))
        if "atm"in features:features.add("withdraw")
        if "cheque"in features:features.add("cash")
        return features
    pairs=["close my account","activate my card","cancel a transfer","change my pin"]
    paired=[read(s)==read("do not "+s)and bool(read(s))for s in pairs]
    return dict(rows=len(rows),concepts=len(keys),forms=len(aliases),nonunique_forms=sum(len(r)>1 for r in aliases.values()),
                drive_numerator_limits=[min(a for a,b in rows),max(b for a,b in rows)],denominator=40,
                negative_pair_identical=paired)
def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:check(False,"nonfinite"))
def roll(previous,ordered):
    check(ordered==sorted(set(ordered))and len(ordered)==44762)
    def pair(mask):
        old=[x for k,x in enumerate(ordered)if not (mask>>k&1)]
        rem=[x for k,x in enumerate(ordered)if (mask>>k&1)]
        return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                    remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=len(ordered) and previous["covered"]==41915)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))


REFS=[["B34045","c2b729be09c2241188de6f41c696627763075296",2778,"d7ec1d30b0ccc9e0c0bc6831a46d0abffe087917b3e481e199d606fac13a8a50"],["B42856","f4ebfba19ccd276e4414bf4367216ac5fcb49912",112326,"e59f930ce22c2e70e3c1a4f50e3a92e4a9354cb3fdfd45d00c1866eddad976e4"],["B43203","f6f91cbf7e1a57e2ada195f8506835edfd332a92",11158,"3699ca30b7abc5e946ba5e916f0223b4f17688c4c6bb5d1767a1b8f88e066c17"],["xref7","f29573095fea26f0661771c27399d9c9ce40fae5",5071,"76f7aa66f912840847152366089448a34b11e331ed281eb9480acc94a996bf12"],["xref8","9773baeb8ac511b1c1edf69b6c3a0d14145e2339",2165,"b2d986e5a21ea15e40233e1ce8cf3b02113e6c4520a19cd267a894102bcb8fe6"],["xref21","859b43783f3668f49af8179cb2224a77a6f81150",6887,"9801aab1868c12d3515fdbee24df53e2c08a9a1fa6e0f6cbf7a297bc9a976dbc"],["xref22","fcc8b5a662be018ce6cce4f1cd741e3fb168a27e",5332,"3b7e3b3f200624fcbf7402987d9645c29550889f5b4e4f4937613fa03a74b35a"],["xref23","88d7260855829faaaf5bfc41002e38ad12b9f6c3",8780,"ad27d351bcb93810c5ff39a4461fd9506d3cc776bca2f340e8280f260ca949da"],["xref24","6aa17683e7ac84fb00d3a458c57711b22924c4c2",5796,"2d161129638ebdda21fe85dc4ca5980e16be648f49dff02f971eccea415f90a8"],["xref25","177123ec911268c6aaced5e8ce018139b0b8bcf4",4742,"8d25bd8d2f154139c8971d3de7f1c8c0ff6276dbf2f6a96f73c370853f99067c"],["xref26","bab6189055a1a373d944ddedd46b986a0c20969f",6101,"96e1adc63f36d0fed0b2a1bcf493781edd41a2b66f832272c5a978fbfbe3e438"],["xref27","df905331b42aa317043bea68ece7efa6ce871d90",6282,"42cb76852894ad0a25e11cbda01656d3892418a6ddc1d6ab71911fdf5760f96b"]]
COUNT=3
def audit(cache,engine,reader,dest):
    data={}
    for key,oid,n,dig in REFS:
        v=(cache/oid).read_bytes()
        check(len(v)==n and sha(v)==dig and hashlib.sha1(("blob %d\0"%n).encode()+v).hexdigest()==oid)
        if key=="B42856":data[key]=v
        elif key in ("xref24","xref25"):data[key]=parse(v)
        else:data[key]=v.decode("utf-8")
    raw=data["B42856"]
    prior=data["xref24"]
    check(data["xref25"]["sha"]==sha(raw) and sha(raw)in data["xref22"])
    check("<4sB4Hd" in data["xref23"]and "HXB1" in data["xref23"]and "HXB1" in data["xref21"])
    check("0.875" in data["xref22"] and "WIDTH = 0.012" in data["xref26"])
    check("WIDTH=75" in data["xref7"] and "features" in data["xref8"])
    check([x["sha"]for x in prior["cases"]if x["width"]==8]==[sha(raw)])
    net=unpack(raw)
    cells=[len(l)for l in net[2]]
    coeff=[sum(len(w)for s,w in l.values())for l in net[2]]
    check(cells==prior["cells"] and coeff==prior["coeff"])
    # Even at coordinate-wise error 0.04, 4u+f has the right sign on both sides.
    # exp(2*0.842)>4.2 by the cubic Taylor lower bound, hence tanh(0.842)>8/13.
    x=4*(F(1,2)-4*F(4,100))-F(518,1000)
    check(x==F(842,1000)and sum((2*x)**j/math.factorial(j)for j in range(4))>F(21,5))
    engine.verify()
    controls=engine.summary()
    reader.boundaries()
    parent=reader.evaluate(net)
    runs=branches(raw,engine,reader,dest)
    return dict(readout=dict(parent=parent,identity=FROZEN_READ,source=READ_SRC,total=reader.summary()),cells=cells,coefficients=coeff,alphabet=N,unit=float(net[1]),
            source_bytes=len(raw),parent_sha256=sha(raw),protected_class_space=sum(65**k for k in range(5)),
            native=dict(pins=FROZEN,source=SRC,controls=controls,all_calls=engine.summary()),branches=runs,
            semantic_map=lexicon(data["B34045"],data["B43203"]))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("cache","deps","previous","ledger"):p.add_argument(k,type=Path)
    p.add_argument("--emit",type=Path,help="create a fresh private output directory containing both binary daughters")
    args=p.parse_args()
    if args.emit is not None:args.emit.mkdir(mode=0o700)
    updates=roll(parse(args.previous.read_text()),parse(args.ledger.read_text()))
    with tempfile.TemporaryDirectory()as x:
        pin,dll=build(args.deps,Path(__file__).with_name("write65.hepta"),Path(x))
        check(pin==FROZEN)
        sub=Path(x)/'reader'
        sub.mkdir()
        readpins,readfile=build_read(args.deps,Path(__file__).with_name('read65.hepta'),sub)
        check(readpins==FROZEN_READ)
        report=audit(args.cache,Writer(dll),Reader(readfile),args.emit)
    print(json.dumps(dict(**updates,refs=REFS,bytes_new=sum(v[2]for v in REFS[:COUNT]),audit=report),indent=2))
if __name__=="__main__":main()
