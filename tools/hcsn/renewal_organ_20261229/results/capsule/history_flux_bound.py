"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
CAP=96<<20
def decode(x):
    if x.startswith(b"\x1f\x8b"):
        d=zlib.decompressobj(31)
        out=d.decompress(x,CAP)
        check(d.eof and not d.unused_data and not d.unconsumed_tail)
        return out
    if x.startswith(b"\xfd7zXZ\0"):
        d=lzma.LZMADecompressor(memlimit=CAP)
        out=d.decompress(x,max_length=CAP)
        check(d.eof and not d.unused_data)
        return out
    raise ValueError("unknown frame")
def members(x):
    consumed=n=0
    seen=set()
    def take(name,size):
        nonlocal consumed,n
        n+=1
        consumed+=size
        check(0<=size<=CAP and consumed<=CAP and n<=12000)
        p=PurePosixPath(name)
        check(not p.is_absolute() and ".."not in p.parts and "\\" not in name and len(name)<4096 and name not in seen)
        seen.add(name)
    if x.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(x))as z:
            for row in z.infolist():
                if row.is_dir():continue
                take(row.filename,row.file_size)
                check(row.compress_type in (0,8) and not row.flag_bits & 1)
                with z.open(row) as f:y=f.read(row.file_size+1)
                check(len(y)==row.file_size and row.CRC==zlib.crc32(y))
                yield row.filename,y
    else:
        with tarfile.open(fileobj=io.BytesIO(x),mode="r:")as t:
            for row in t:
                if row.isdir():continue
                check(row.isfile()and not row.sparse)
                take(row.name,row.size)
                y=t.extractfile(row).read(row.size+1)
                check(len(y)==row.size)
                yield row.name,y
def content(root,ref):
    code,oid,n,digest=ref
    b=(root/oid).read_bytes()
    check(len(b)==n and sha(b)==digest and hashlib.sha1(("blob %d\0"%n).encode()+b).hexdigest()==oid,code)
    return b

REFS=[["E4160","17a559cfba5dc9b7f9a3e4e111afe85faeaa937d",439,"044a7d28f05357dc2463d3d7024cec6b2af1433086852cbd90fccfd36a892d28"],["E8242","2eead68ecfd94028d72c783b355b83e14f1cd3ae",381,"518a5ebc619c241f2c2b584210f36c240b97ea7dd6e23b6ef7cff1ba94a36a77"],["E10533","3c29a03686dc28b1f92ec17e9cea068207416de8",65,"f375ccf030aa99ec8db2aaedb1265fe7e8ae8d2f94c4eff2a30e5560c9e78faf"],["E11852","43d2bc2b98593bff0cb480cddd13086732d55f39",439,"505ed26f5d1b5e26f0d65b545db31e6cd074e41d597503d7d55374285ba9eaa6"],["E16499","5e8ebd2d9dd9f25cdb91b6f4c9aeff31f0bf7e05",15811,"7a44e1215b1dfbb65890cf1dd240516749ff3e5315b4a8cebaa996422c0b0039"],["E17039","61ab50deb0040d6616b4bff214a6846384950082",3353,"ea2fba60d5aeb1ae3b64fb2e035e7154cb7430ecbe08d0fc01e4c777f7aa73dc"],["E18047","67805845e57b3026557943f6e0a07829bb732ab9",3208,"333dfca1ef755c3bf7cc68d130d35da5834722b2e9ef87e58ec9f9f407191b5d"],["E19804","7183df84c09f4aeac4e0998386e506c56cada56f",16512,"3bb54cd4bab7a43a5be976bcc8435bec980d35438c38570cb7ef423fad8a9f48"],["E22805","828d5bf249cc154a5daf52a280fd3c0086286503",30563,"ca5385169b53eb99d7d7840f61e532d86a90589fcb22fc74fcf40bfed73e081b"],["E26194","95b861a4aa94c80afc5a939207d9fc6173f721be",80000,"1f8fec22708958bc793a09be84578c259115ba0d79edbbc8971d44c6b1f08152"],["E26349","96a8ae72a820af10d9de9a9145d6248deb190e8d",1008,"3a70f7636a53adf916768ba4ac01fe565bd1c8b3d9bcb912525b4725b5216591"],["E29398","a7ecda9cc1d35c0e8b108ee338f2c585bb93e692",67474,"108bbe7491515ce920023a263f708b15062232a218396148e1d3cd5739726de3"],["E32712","bb2e4732ea26003ff3aa5303a72a63c910234301",13588,"9e73b8a755a476919a8b3fb6d8049f84610043ea2bf73c5da35110c692f59188"],["E33255","be5144d67b7671efadff08dc8585b0f6036f2576",80000,"8868eb94a9dc9a7dcec189f62c2915307a98ba13b31c2fac70ebc9f8a37ac252"],["E35168","c907ca039d3ccd5e93bdeacada7534c0a3a1a3e7",3128997,"777afeb771586d0a0d6cf9be7839d06109ca6c5177bed85c4777ee4b93a37620"],["E36142","ceb1c8601eeefb98867e00e841c88742df0858b4",1639,"6aa505aa6ff006a404dd160786f421e56ea0a6add3e68def9499c04d3923a689"],["E41381","ec6398be601e8b6f84fe2cd6fddc49418a64d173",249,"90a3a4a0bc4406cb67892aa309f8792c0dd36904480980adee669122665889e6"],["E41583","ed8656794e9543f5945e6fb12349d549080ce837",242869,"b2236de6cb34711f523716be3c18c0783bde8152b0f8f8db652b0782bf67508a"],["E43414","f839c742b011278732edcb0dde77bcef65360a9d",1127905,"d06513b3613b1eaae7563086b15999d21636e94919a5e5516b26c26a6fdbd48c"],["E44044","fbf1f8a3ba7397461968318f564750050e80d7cf",745146,"dc233c6ee9c746839fc3cf11a306f6ad997dbb863936543bd77c935887ede28d"]]
COUNT=20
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
    check(bits.bit_length()<=len(ordered) and previous["covered"]==42302)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))




EDITED={"dense103":[[0,0.9999999999999999],[1,1.0000000000000013],[2,1.0000000000000002],[3,1.0000000000000038],[4,0.9999999999998908],[5,1.0000000000012916],[6,0.9999999999893063],[7,1.0000000000647677],[8,0.9999999998140102],[9,0.9999999980641275],[10,1.0000000405129674],[11,0.9999995650283711],[12,1.00000344026689],[13,0.9999782336070667],[14,1.0001140783090938],[15,0.9994946217389881],[16,1.0019192679900333],[17,0.9936835346194577],[18,1.0181741116011171],[19,0.9539529806948099],[20,1.103324784236991],[21,0.7938197704427221],[22,1.366642336058307],[23,0.41938303238743324],[24,1.8146907152160552],[26,2.043030322961607],[27,0.14126351588401762],[28,1.4201237400293958],[29,1.1961619101381005],[30,0.2009772227449231],[31,2.134136086464881],[33,1.388391897626462],[34,1.434669724831535],[36,1.8880528032082946],[37,0.9432722134948299],[39,2.5004441789599996],[41,0.924994029368247],[42,1.6422730179989404],[43,0.9543116240385203],[45,2.0443198831059277],[46,1.0639218247886744],[47,0.5226373059239887],[49,3.3062245944259994],[52,1.860338152811118],[54,3.60480471547591],[60,10.101496496637768],[78,8.855107040396625],[82,1.0936506628627647],[86,5.697669831059341],[90,2.764706159521543],[94,5.271754309821917],[97,0.5469094198106417],[100,5.484446463461291],[105,4.397796680848779],[110,6.300141158177825],[117,4.832815181861194],[121,9.836027000761275],[139,5.999442500026666],[143,2.7965558818980045],[145,3.6097746358818132],[150,4.544546900194329],[154,4.122153369900631],[158,3.0970850466016158],[161,4.020866237804437],[166,5.41129638297736],[171,4.214827227732073],[175,4.667490062556885],[180,3.538687020896035],[184,8.117230706228353],[202,3.2027695812283845],[206,9.814909943844775],[214,4.46101859543239],[216,3.2195352005685334],[221,3.84333132128517],[222,1.3859843906865283],[223,0.29890886539073513],[226,3.179108770244137],[227,1.164111572713826],[230,3.067422417859228],[232,0.6856085658876779],[233,1.8499939047245428],[234,1.3550604928554233e-15],[235,2.0795445301647266],[237,1.7328608746970247],[238,0.5793931812503701],[239,1.1917893223990983],[240,0.9293378362366843],[241,1.0213337369675413],[242,0.994663399356811],[243,1.0011161775852373],[244,0.9998031358537947],[245,1.0000295556088195],[246,0.9999961779482901],[247,1.0000004326182887],[248,0.9999999561703006],[249,1.0000000041016879],[250,0.999999999629277],[251,1.0000000000344618],[252,0.9999999999963979],[253,1.0000000000004832],[254,0.9999999999998994],[255,1.0000000000000415],[256,0.9999999999999403]],"adaptive96":{"nodes":[-40.0,-33.3,-26.6,-19.9,-13.2,-6.5,0.20000000000000284,6.899999999999999,13.600000000000001,20.300000000000004,27.0,-10000.0,-1000.0,-100.0,-10.0,0.0,10.0,100.0,1000.0,10000.0,-316.5,-194.5,-429.0,-2807.2162039411755,-232.0,-278.0,-512.4805876960932,-5190.858072213385,-133.0,-1581.6490410074473,-375.5,384.67551997098667,-163.5,-838.007785377717,-2085.6604415162083,-7278.953843983154,-253.5,-616.2634446331343,609.9819990662943,-65.5,2407.3267346320504,-342.5,208.03253294528915,-211.5],"weights":[[0,0.9999999999999989],[1,0.9999999999999997],[2,0.9999999999997282],[3,1.000000000005224],[4,0.9999999999450975],[5,1.0000000004750846],[6,0.9999999963086367],[7,1.000000026093136],[8,0.9999998335986826],[9,1.0000009438596564],[10,0.9999953134435444],[11,1.0000200046684906],[12,0.9999283227126079],[13,1.0002069162638176],[14,0.9995658137231622],[15,1.0003854084276027],[16,1.0017260319471082],[17,0.9886875804993565],[18,1.040514179277239],[19,0.890017137045056],[20,1.244766254527559],[21,0.5402499302286855],[22,1.7359146422067824],[24,2.12952092298753],[26,1.5649344471398177],[27,1.0776155329219528],[28,0.3052053426388491],[29,2.0350968256552044],[31,1.743810356227611],[32,0.41792349016417124],[33,1.7200170369585],[35,1.944284825452943],[36,0.812503006742703],[38,2.6759182620662036],[40,0.298306148653789],[41,2.8217451231930837],[44,2.719867534635244],[45,0.7753667026238737],[47,0.5428100355488781],[48,3.3288536705375757],[52,4.326040383390884],[55,1.5025213261920753],[59,8.463236132102724],[77,8.97565712022886],[83,4.2128070754124245],[86,2.0201419982723836],[89,4.031253416687542],[93,4.071882844383232],[97,3.2679495201589415],[100,3.895244497477009],[105,5.375617251355789],[110,4.9439527131223215],[116,6.4286124068450405],[121,7.292823460221057],[140,10.567867270961882],[148,5.825292547166479],[151,1.6623204985726692],[154,3.24768044179742],[157,3.299555147992822],[160,2.444921972401046],[163,3.8227219039803613],[167,3.9583222692141287],[171,4.203448732135053],[174,0.3397409535688815],[176,5.427906855508174],[183,9.304725112301211],[203,10.333885075203398],[208,4.0586587676705745],[214,6.0388947179362065],[218,2.182069266933163],[221,4.141745086354829],[225,3.54507655713247],[227,0.7841879993504454],[229,3.151001824148279],[232,2.59568396005695],[234,1.6890755507941457],[236,2.2354533209446634],[238,1.5293352897834356],[239,0.8375687748570915],[240,0.998734872455459],[241,1.0342995396754342],[242,0.9765105449979294],[243,1.0103093702206456],[244,0.9965415493165346],[245,1.0009424684805783],[246,0.9997848436289721],[247,1.0000419298911123],[248,0.9999929382291897],[249,1.000001035457228],[250,0.9999998672304155],[251,1.0000000150809545],[252,0.9999999983706498],[253,1.0000000002092404],[254,0.9999999999594281],[255,1.0000000000162015],[256,0.9999999999776824]]},"checkpoint61":[[0,1.0],[1,1.0000000000000238],[2,0.9999999999827833],[3,1.0000000193877185],[4,0.9999996946182041],[5,1.0000036668174146],[6,0.999959808167052],[7,1.0003829631085448],[8,0.997520012705953],[9,1.0113428450437847],[10,0.960728419842267],[11,1.1081430258708753],[12,0.7557129841537045],[13,1.460359298787182],[14,0.27289959939259234],[15,1.9530318230580346],[17,1.75018682606004],[18,0.7983842223574712],[19,0.5277094597615588],[20,1.9664460454856774],[22,1.5026525532885922],[23,1.3015205554480078],[25,2.2464846256334257],[27,1.5650938780940116],[28,0.6314391319721648],[29,1.6018867961623693],[31,1.9928368299166275],[32,0.7853685170504064],[33,1.3953085864930308e-16],[34,2.6730711546800703],[36,0.3398658613456528],[37,2.7589631751611767],[40,3.0303324950528383],[41,0.12949431989821827],[43,2.481455166967859],[45,2.1632163354757874],[48,3.3330884778946444],[50,1.3847368822481396],[53,3.8395914134247215],[57,5.793726699877727],[74,3.665985522034498e-17],[76,2.1041964976534767e-18],[77,15.37823858776659],[84,0.7628026731806467],[90,11.152587580540342],[100,2.048384714550733e-17],[102,13.781786918236897],[138,5.177394317698906e-15],[140,75.53877278512894],[216,2.2665870056378633e-20],[219,19020829935042.668],[222,18664500656124.766],[247,4.733509543675225],[248,1.3528374717009403e-15],[250,0.23793874327594702],[251,2.9718711169959606],[252,1.203128754946208e-15],[253,1.0467838691140678],[254,0.9958860476114473],[255,1.000993599517663],[256,0.9989425891568005]]}
import numpy as np
def bundle(d):
    q=parse(decode(d[22805]))
    f={k:base64.b64decode(v,validate=True)for k,v in q["files"].items()}
    check(len(f)==10 and set(f)==set(q["sha256"]))
    check(all(sha(b)==q["sha256"][k]for k,b in f.items()))
    meta=parse(f["build_results.json"])
    check(sha(f["arrays.npz"])==meta["arrays_sha256"])
    check(parse(d[36142])["training_steps"]==0)
    from numpy.lib.format import read_magic,read_array_header_1_0
    arr={}
    for name,b in members(f["arrays.npz"]):
        fp=io.BytesIO(b)
        check(name.endswith(".npy") and read_magic(fp)==(1,0))
        shape,order,t=read_array_header_1_0(fp,max_header_size=4096)
        check(not t.hasobject and t.str=="<f8")
        x=np.frombuffer(fp.read(),t).reshape(shape,order="F"if order else "C")
        check(np.isfinite(x).all())
        arr[name[:-4]]=x
    check(len(arr)==17)
    return arr,meta

def kernel(arr,key):
    a,s,v=(arr[key+"_"+k]for k in ("log_weights","slopes","features"))
    n=len(a)
    check(a.shape==s.shape==(n,) and v.shape==(n,3))
    check(np.all((s>=0)&(s<=1)) and np.all((v>=0)&(v<=1)))
    return a,s,v

def ratios(terms):
    out=np.zeros(257)
    for i,w in terms:
        check(type(i)is int and 0<=i<257 and out[i]==0 and math.isfinite(w)and w>0)
        out[i]=w
    return out

def materialize(source,name="adaptive96"):
    # Only original atoms are retained. Keep the exact dyadic weight ratio separate.
    a,s,v=source
    item=EDITED[name]
    factors=ratios(item["weights"]if isinstance(item,dict)else item)
    keep=factors>0
    return (a[keep],s[keep],v[keep]),factors[keep]

def calculate(k,u,multiplier=None):
    # Float64 diagnostic. The certificate uses the original dyadic inputs.
    a,s,v=k
    if multiplier is None:multiplier=np.ones_like(a)
    active=multiplier>0
    h=a[active]+np.log(multiplier[active])-u[:,None]*s[active]
    p=np.exp(h-h.max(axis=1,keepdims=True))
    p/=p.sum(axis=1,keepdims=True)
    y=p@v[active]
    g=y*(p@s[active])[:,None]-p@(v[active]*s[active,None])
    return np.c_[y,g]

def discover(k,stress):
    # Optional deterministic construction. Coefficient files are fixed separately.
    from scipy.optimize import nnls
    a,s,v=k
    N=len(a)
    def features(x):
        logs=a[None,:]-x[:,None]*s
        logs-=logs.max(axis=1)[:,None]
        p=np.exp(logs)
        p=p/np.sum(p,axis=1)[:,None]
        u=np.column_stack([np.ones(N),v])
        u=np.column_stack([u,s[:,None]*u])
        return (p.T[:,:,None]*u[:,None,:]).reshape(N,-1).T
    def solve(grid):
        B=features(grid)
        w,r=nnls(B,B.sum(axis=1),maxiter=2000)
        return w
    def sparse(w):return [[int(i),float(w[i])]for i in np.nonzero(w)[0]]
    grid=np.r_[np.linspace(-40.,27.,11),stress]
    fixed=np.r_[grid,-np.geomspace(40.,1e4,40),np.geomspace(27.,1e4,40)]
    x=grid.copy()
    probes=np.r_[np.linspace(-430,-10,841),np.geomspace(1,1e4,900),-np.geomspace(1,1e4,900)]
    F=features(probes)
    for it in range(25):
        w=solve(x)
        if it==24:break
        gap=np.abs(F@(w-1)).reshape((-1,8)).max(axis=1)
        x=np.r_[x,probes[gap.argmax()]]
    return dict(checkpoint61=sparse(solve(grid)),dense103=sparse(solve(fixed)),
                adaptive96=dict(nodes=x.tolist(),weights=sparse(w)))

from decimal import Decimal,localcontext,Context,ROUND_FLOOR,ROUND_CEILING
import math
def certify(logits,slopes,values,edited,threshold=10**14):
    # B scales exact binary inputs. All proof sums after endpoint exponentials are integer.
    P=120
    B=1<<P
    unit=10**24
    def fixed(x):
        p,q=float(x).as_integer_ratio()
        check(B%q==0)
        return p*(B//q)
    coeff=[fixed(z)-B for z in edited]
    atom=[fixed(z)for z in slopes]
    weights=[(B,)+tuple(fixed(z)for z in row)for row in values]
    check(all(0<=z<=B for z in atom))
    check(all(0<=z<=B for v in weights for z in v))
    check(all(z>=-B for z in coeff) and max(coeff)>-B)
    logs=[fixed(z)for z in logits]
    order=32
    def axis(negative):
        t=[B-z if negative else z for z in atom]
        cache={}
        ctx=Context(prec=55)
        def endpoint(q):
            if q in cache:return cache[q]
            lo=[];hi=[]
            with localcontext(Context(prec=210)) as work:
                for w,s in zip(logs,t):
                    v=(Decimal(w-q*s)/B)
                    check(v.as_integer_ratio()[0]*B==v.as_integer_ratio()[1]*(w-q*s))
                    z=v.exp(context=ctx)
                    lo.append(int(z.next_minus(context=ctx).scaleb(240).to_integral_value(rounding=ROUND_FLOOR)))
                    hi.append(int(z.next_plus(context=ctx).scaleb(240).to_integral_value(rounding=ROUND_CEILING)))
            cache[q]=lo,hi
            return lo,hi
        def bound(a,b):
            _,high=endpoint(a)
            lo,hi=endpoint(b)
            r=b-a
            base=sum(lo)
            check(base>0)
            def ceil(n,d):return (n+d-1)//d
            num=unit*r**(order+1)*sum(x*abs(y)*s**(order+1)for x,y,s in zip(high,coeff,t))
            tail=ceil(num,(base*math.factorial(order+1))<<(P*(order+2)))
            if tail>threshold and r>1:return tail
            xy=[(z*d,(u-z)*abs(d),s,v)for z,u,d,s,v in zip(lo,hi,coeff,t,weights)if d!=0]
            g=[]
            for j in range(order+2):
                A=C=D=F=extra=0
                tmp=[]
                for h,e,s,(a0,b0,c0,d0) in xy:
                    A+=h;C+=h*b0;D+=h*c0;F+=h*d0;extra+=e
                    tmp.append((h*s,e*s,s,(a0,b0,c0,d0)))
                g.append(max(abs(A)<<P,abs(C),abs(D),abs(F))+(extra<<P))
                xy=tmp
            bound=tail
            for m in range(order+1):
                num=max(g[m]<<P,g[m+1])*r**m*unit
                den=(base*math.factorial(m))<<(P*(m+3))
                bound+=ceil(num,den)
            return bound
        def cut(a,b):
            cost=bound(a,b)
            if cost>threshold and b>a+1:
                k=(a+b)//2
                return cut(a,k)+cut(k,b)
            return [(a,b,cost)]
        return cut(0,10000)
    axes=[axis(sign)for sign in (False,True)]
    peak=max(c for x in axes for a,b,c in x)
    return dict(scale=unit,degree=order,max_value=2*peak,max_derivative=6*peak,
                intervals=[len(x)for x in axes],worst=[max(x,key=lambda z:z[-1])for x in axes])

def verify_flux(arr,meta):
    co,fine=kernel(arr,"coarse"),kernel(arr,"fine")
    check(len(co[0])==129 and len(fine[0])==257)
    fields=[]
    for name,k in [("coarse",co),("fine",fine)]:
        for cat,info in (("grid","excitation"),("stress","stress_excitation")):
            x=arr[info]
            obs=calculate(k,x)
            old=np.c_[arr[name+"_"+cat+"_value"],arr[name+"_"+cat+"_derivative"]]
            z=np.max(np.abs(obs-old))
            check(z<3e-11)
            fields.append(int(np.size(old)))
    check(sum(fields)==252)
    x=np.r_[arr["excitation"],arr["stress_excitation"]]
    y=np.array([-150.5])
    baseline,extra=calculate(fine,x),calculate(fine,y)
    cmp={}
    for name,v in EDITED.items():
        coeff=v["weights"]if isinstance(v,dict)else v
        r=ratios(coeff)
        # A posteriori proof on the supplied dyadic coefficients, independent of fit.
        small,factors=materialize(fine,name)
        check(len(factors)==len(coeff))
        eq=calculate(small,x,factors)
        check(np.array_equal(eq,calculate(fine,x,r)))
        check(np.max(np.abs(eq-baseline))<1e-10)
        probe=calculate(fine,y,r)
        delta=np.max(np.abs(probe-extra))
        result=dict(active=len(coeff),probe_absolute_error_rounded=float("%.6g"%delta),
                    diagnostic_points=21,checked_value_and_derivative_below_1e_10=True)
        if name=="checkpoint61":
            check(delta>.14)
        else:
            result["certificate"]=certify(*fine,r,10**13)
            check(result["certificate"]["max_derivative"]<10**14)
        cmp[name]=result
    return dict(archive_scalars_checked=sum(fields),historical_coarse_fine_difference=meta["coarse_fine_maximum_absolute_difference"],
        range=[-10000,10000],source=257,models=cmp,probe=-150.5)

def additional(d):
    q=parse(d[16499])
    results={}
    for k,x in q["runs"].items():
        check(k in ("0.1B","0.5B","1B")and x["positions"]==264)
        check(x["native_hia_projection_dots"]==40*x["positions"])
        check(x["score_count"]==36*x["positions"] and x["shared_reads"]==14*x["positions"])
        check(x["protected_or_rollback_changes"]==x["issued_external_actions"]==x["native_integer_mismatches"]==0)
        check(x["full_head_accumulator_bound"]<2**63 and x["projection_accumulator_bound"]<2**63)
        check(x["feature_max_error"]<q["absolute_tolerance"])
        pairs=[]
        for name,a in x["actions"].items():
            t=x["head_errors"][name]
            check(name in ("ACT","fee_ACT")and a["agree"]==a["gap_over_twice_l2_bound"]==264)
            check(a["min_finite_gap"]>2*t["l2_envelope"])
            pairs.append(dict(arm=name,coarse=a["gap_over_twice_coarse_bound"],l2=a["gap_over_twice_l2_bound"],
                              residual_gap=a["min_finite_gap"]-2*t["l2_envelope"]))
        results[k]=pairs
    ix=parse(decode(d[43414]))
    e=ix["entries"]
    check(len(e)==ix["summary"]["files_read"]==12594 and not ix["errors"])
    check(sum(v["bytes"]for v in e)==ix["summary"]["bytes_read"])
    check(all(v["read_blob_sha1"]==v["sha"]and v["blob_matches_tree"]for v in e))
    z=parse(decode(d[44044]))
    changed=sum(len(v["leaf_changes"])for v in z["nodes"])
    check(changed==2388 and not z["unexpanded"])
    received=parse(d[19804])["records"]
    check(len(received)==27)
    for t in received:
        check(t["advanced"]==(t["rc"]==0) and len(bytes.fromhex(t["response_hex"]))=={0:192,10:0,20:0,21:81,22:192}[t["rc"]])
    loaded=parse(decode(d[26194]+d[33255]+d[29398]))
    check(not loaded["failures"] and len(loaded["rows"])==192 and len(loaded["groups"])==96)
    check(all(z["query2_snapshot_exact"] and z["valid"]and z["exact_semantics"]for z in loaded["rows"]))
    check(all(z["exact"]for z in loaded["groups"]))
    check(sum(len(z["outcomes"])for z in loaded["rows"])==384)
    candidate=parse(decode(d[35168]))
    check(len(candidate["times"])==1201 and len(candidate["training"])==4)
    check(type(parse(d[32712]))is dict)
    for j in [8242,17039,41381,10533]:check(len(d[j].decode())>0)
    check(d[41583].startswith(b"\x89PNG\r\n\x1a\n"))
    check(d[4160]!=d[11852] and len(d[4160])==len(d[11852])==439)
    check(d[18047][:4]==d[26349][:4])
    return dict(projection=results,physical_actions=0,other_capture_rows=len(received),
                advanced=sum(z["advanced"]for z in received),full_response_but_no_advance=sum(len(z["response_hex"])==384 and not z["advanced"]for z in received),bundle_groups=96,bundle_rows=192,
                historical_map_items=len(e),changed_leaves=changed,tree_transport_errors=len(z["transport_errors"]))

def run():
    a=argparse.ArgumentParser()
    for k in ("data","ledger","previous"):a.add_argument(k,type=Path)
    a.add_argument("--rediscover",action="store_true")
    u=a.parse_args()
    state=roll(parse(u.previous.read_bytes()),parse(u.ledger.read_bytes()))
    data={int(k[0][1:]):content(u.data,k)for k in REFS}
    arr,meta=bundle(data)
    if u.rediscover:
        rebuilt=discover(kernel(arr,"fine"),arr["stress_excitation"])
        print(canonical(dict(candidate=rebuilt,agrees_with_fixed=rebuilt==EDITED)).decode())
        return
    state.update(refs=REFS,bytes_new=sum(v[2]for v in REFS[:COUNT]),flux=verify_flux(arr,meta),additional=additional(data))
    print(canonical(state).decode())
if __name__=="__main__":run()
