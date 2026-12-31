"""Q31 mass transitions, remainders and independent ledger review."""
import argparse,ctypes,hashlib,json,struct,sys,tempfile
from pathlib import Path
def sha(raw):return hashlib.sha256(raw).hexdigest()
def check(cond):
    if not cond:raise ValueError("verification")
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('carry31',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='1f729c0c76bc5eecc149c9bf0c6478ef783557894174342dfad5edef6bd82ca9'
FROZEN={"core":"fb2d20828db346974c2699ac5b6cbbb33b163206b3fd52f22fb26f907ea6b45f","object":"6c9734dc85e6213cc6c89bf16bdf00bc5790fa7b3ec02cdeb951f0b4a0060773","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"1a44712f16bf172636f538ef427f0a1bf1d4111d2a3d2f40b8720e17c4e22015","bytes":13712,"rebuilt_twice":True}

from fractions import Fraction as Fr
from math import cos,sqrt,pi,exp,expm1,fsum,ceil,isfinite
from statistics import mean,median
from collections import Counter
import csv,io
Q=1<<31

class Carry:
    def __init__(self,path):
        self.f=ctypes.CDLL(str(path.resolve())).carry31
        self.f.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        self.f.restype=ctypes.c_uint64
        self.sha=hashlib.sha256()
        self.calls=self.rejected=0
    def __call__(self,base,a,b,carry):
        raw=struct.pack("<4Q",base,a,b,carry)
        inp=ctypes.create_string_buffer(raw)
        out=ctypes.create_string_buffer(b"\xff"*24,24)
        check(self.f(inp,32,out,24)==0 and inp.raw[:-1]==raw)
        got=struct.unpack("<3Q",out.raw)
        hi,lo=divmod(a*b+carry,Q)
        expect=(base+hi,lo,0) if base<=2*Q and max(a,b)<=Q and carry<Q else (0,0,1)
        check(got==expect)
        self.sha.update(raw+out.raw)
        self.calls+=1
        self.rejected+=got[2]
        return got

def legendre(x):
    a,b=1.,x
    for j in range(2,17):a,b=b,((2*j-1)*x*b-(j-1)*a)/j
    return b,16*(a-x*b)/(1-x*x)
def write():
    # Fixed profile from the old protocol, no measured transitions or reported outputs.
    xs=[]
    ws=[]
    for j in range(16):
        x=-cos(pi*(j+.75)/16.5)
        for _ in range(10):
            p,d=legendre(x)
            x-=p/d
        xx,dx=legendre(x)
        check(abs(xx)<3e-14)
        xs.append(1.5*(1+x))
        ws.append(3/((1-x*x)*dx**2))
    def row(x):
        v=.6**2*.75
        return [w*exp(-((y-x+.12*.75)**2)/(2*v))*(-expm1(-2*x*y/v))/sqrt(2*pi*v) for y,w in zip(xs,ws)]
    return xs,ws,row(.38),[row(x)for x in xs]

def close(a,b):
    check(abs(a-b)<1.e-13)
def dist(x,y):
    check(len(x)==len(y))
    return sum(abs(a-b) for a,b in zip(x,y))
def transpose(m):
    return list(zip(*m,strict=True))
def legacy(d,mac):
    r=d["R12135"]
    results=d["xref2"]
    cases=d["xref3"]["cases"]
    protocol=d["xref4"]
    check(len(cases)==len(r["call_roles"])==int(d["xref6"]["expected_invocations"])==330)
    check(protocol["fixed_profile"]==dict(nodes=16,cutoff=3.,duration=.75,sigma=.6,relative_drift=-.12,initial_margin=.38))
    check(not protocol["kernel_preparation_native"] and not protocol["integer_literal_derivative_claimed"])
    axes,ws,m,K=write()
    inputs=r["mass"]
    matrix=r["transition"]
    check(len(K)==len(m)==16)
    def quant(x):
        return round(x*Q)
    maxdiff=0.
    for a,b in zip([axes,ws,m,*K],[r["grid"],r["weights"],inputs,*matrix],strict=True):
        for x,y in zip(a,b,strict=True):
            maxdiff=max(maxdiff,abs(x-y))
            close(x,y)
            check(quant(x)==quant(y) and int(x*Q)==int(y*Q))
    mi=list(map(quant,m))
    T=[[quant(x)for x in row]for row in K]
    check(sum(mi)<Q and max(map(sum,T))<Q)
    w=dict(q=Q,initial=mi,transition=T)
    words=struct.pack("<272I",*mi,*sum(T,[]))
    acc={}
    for test,role in zip(cases,r["call_roles"],strict=True):
        base,a,b=test["arguments"]
        check(test["function"]=="renewal_mac_q31")
        key=role["kind"]
        if key=="forward":
            i,j=role["source"],role["target"]
            check((a,b)==(int(m[i]*Q),int(K[i][j]*Q)))
            index=(key,j)
        elif key=="real_state_vjp_lane":
            i,j=role["source"],role["target"]
            value=role["sign"]*r["cotangent"][j]
            check(value>0 and (a,b)==(int(K[i][j]*Q),int(value*Q)))
            index=(key,i,role["sign"])
        else:
            check(key in ("accepted_domain_edge","rejected_domain_edge"))
            index=None
        x,y,z=mac(base,a,b,0)
        expected=test["expected"]
        if z:check(expected==dict(status="trapped") and index is None)
        else:check(expected==dict(status="returned",values=[x]))
        if index:
            check(base==acc.get(index,0))
            acc[index]=x
    old=[acc["forward",j]for j in range(16)]
    signed=[acc["real_state_vjp_lane",j,1]-acc["real_state_vjp_lane",j,-1]for j in range(16)]
    check(old==r["forward_q31"] and signed==r["adjoint_q31"])
    ref=[sum(Fr(x)*Fr(v)for x,v in zip(inputs,row))for row in transpose(matrix)]
    signed_ref=[sum(Fr(x)*Fr(v)for x,v in zip(row,r["cotangent"]))for row in matrix]
    for targets,readout,tag in [(ref,old,"forward"),(signed_ref,signed,"real_state_vjp")]:
        for raw,x,v in zip(targets,readout,results[tag],strict=True):
            check(float(raw)==v["exact_binary_factor_shadow"] and x/Q==v["quantized"])
            err=abs(raw-Fr(x,Q))
            check(float(err)<=v["proved_component_bound"])
            close(float(err),v["absolute_error"])
    old_l1=sum(abs(raw-Fr(i,Q))for raw,i in zip(ref,old))
    signed_error=max(abs(raw-Fr(i,Q))for raw,i in zip(signed_ref,signed))
    close(float(old_l1),results["forward_l1_error"])
    close(float(signed_error),results["vjp_linf_error"])
    # Reject malformed residues and test all four edge dimensions in native code.
    for j,limit in enumerate((2*Q,Q,Q,Q-1)):
        for z in (limit-1,limit,limit+1,2**64-1):
            vals=[2*Q,Q,Q,Q-1]
            vals[j]=z
            mac(*vals)
    return w,dict(derived_words_sha256=sha(words),old_calls=330,accepted=324,rejected=6,max_derivation_difference=maxdiff,
            old_l1=float(old_l1),old_signed_linf=float(signed_error),
            max_row_q31=max(map(sum,T)),min_exit_q31=Q-max(map(sum,T))),ref
def step(state,T,r,mac=None):
    out=[]
    for col in transpose(T):
        a=0
        if mac is None:
            a,r=divmod(r+sum(b*c for b,c in zip(state,col)),Q)
        else:
            for b,c in zip(state,col):
                a,r,z=mac(a,b,c,r)
                check(not z)
        out.append(a)
    return out,r
def evolve(d,w,ref,mac):
    F=d["R12135"]
    T=w["transition"]
    mi=w["initial"]
    M=max(map(sum,T))
    hold=[]
    for j,row in enumerate(T):
        basis=[int(k==j)for k in range(16)]
        new,r=step(basis,T,Q//2)
        if new==basis:hold.append(j)
    check(hold)
    def witness(start):
        m=[int(k==start)for k in range(16)]
        age=0
        r=Q//2
        while sum(m):
            m,r=step(m,T,r,mac)
            age+=1
            check(age<=(Q-1)//(Q-M)+1)
        return age
    lives={str(j):witness(j)for j in hold}
    real=F["mass"]
    floor_m=[int(x*Q)for x in real]
    floor_T=[[int(x*Q)for x in row]for row in F["transition"]]
    simple_step=lambda m:[sum((a*b)//Q for a,b in zip(m,c))for c in transpose(floor_T)]
    once=step(floor_m,floor_T,Q//2,mac)[0]
    check(simple_step(floor_m)==F["forward_q31"])
    schemes={"floor":floor_m,"reset":mi,"rolling":mi}
    residues=Q//2
    result={}
    discarded=0
    one_l1=lambda s:float(sum(abs(Fr(u,Q)-v)for u,v in zip(s,ref,strict=True)))
    mismatches=[]
    checkpoint={1,4,16,64,128,256,512,1024}
    for t in range(1,1025):
        old=schemes["rolling"]
        prev=residues
        real=[fsum(u*v for u,v in zip(real,c))for c in transpose(F["transition"])]
        schemes["floor"]=simple_step(schemes["floor"])
        schemes["reset"]=step(schemes["reset"],T,Q//2)[0]
        direct,rem=step(old,T,prev)
        if sum(old):
            new,residues=step(old,T,prev,mac)
            check((new,residues)==(direct,rem))
        else:new,residues=direct,rem
        schemes["rolling"]=new
        check(sum(old)>=sum(new))
        discarded+=sum(a*sum(b)for a,b in zip(old,T))-sum(new)*Q
        check(discarded==residues-Q//2 and abs(discarded)<=Q//2)
        mismatches.append(dist(real,[v/Q for v in new]))
        if t in checkpoint:
            result[t]={k:dict(l1=dist(real,[v/Q for v in row]),words=sum(row))for k,row in schemes.items()}
    rho=max(map(fsum,F["transition"]))
    check(rho<1)
    check(all(err<=8/Q*rho**j+24/Q*(1-rho**j)/(1-rho)for j,err in enumerate(mismatches,1)))
    return dict(old_factors_with_carry_l1=one_l1(once),nearest_factors_carry_l1=one_l1(step(mi,T,Q//2)[0]),
            static_single_word_fixed_points=hold,rolling_lifetimes=lives,
            max_no_drop_steps=(Q-1)//(Q-M),rho=rho,uniform_l1_bound=24/(Q*(1-rho)),
            max_seen_l1=max(mismatches),checkpoints=result)

def check(ok,message="verification"):
    if not ok:raise ValueError(message)

REFS=[["B10833","3dcda82bdfa699b4d38033cb8be2cf62786db817",10083,"b9f1a93bb9a918a6c5fa9d6a6a917c8c3c8e16a043ead7f4755b56e68aa5ac62"],["B10902","3e24ce77ffdbc4b14546bdc07371612c8a1d2f79",1294,"54b48896ef13e2cbdfb3472f85f6392c10f101dfd0c79a58f10cb09b8df883cc"],["B12686","48a091c47fea4ffa19af975de74c284d02eca4e7",10968,"4203d1a76c30e3c7bd1b544f4d695fb0880e0ebb87984eabef1c61487fc6b80c"],["B16766","60172320fa2441e23728310e94545f276ae62913",1154,"c23c72855a515ec0a20c2bca50ea0dfc1e1e39037973f25c032e5a04b23fd7a3"],["B25186","90087480725968578f0838d481724ac95c6b501b",1154,"3d1bde4a406bb40c40e4f92bfd470c3ae128d87af87e68f4d838431c9adfedef"],["B29580","a8f87684f92a3733b71e5560f6e529b7747689e1",530,"564cb60bf97109bfdf20f22278b6e9ad04d0f8ac30224f8c147c64be6cd30b83"],["B30031","ab99e760c2ecb17f7df4bdf20945919ace813bb4",1799,"5e55e899ef63d78638bffa57b1ba7f248f048b8dd17900b84c86eebc74ec4862"],["B30896","b08d6ab7281f6902d272c8079da1deb938c97cdd",1328,"f19ce589b29350e464d165518f3ece57b9108016a1c1829349870a7d8abd57be"],["B40642","e7f55774f9e249a60bdaa768719269b00cd4b922",2541,"ed002798dce3407d45abcd39e24178f8dce2a4dfe5b6409e85aba68aac6e9fd7"],["B41178","eb5b97d1097ab49ba514c683b22ca35221858c8d",16369,"37783c0ef9c07394962a41b5ba6a0746faf18b168ff17d9a3e320c2216de3106"],["B7351","2a0e7ad296e584388e219cb562bd5ec250bea14a",1319,"836f9c7baa14caef0c402156136c07d7d228aa27387959debd57316ae1e0511b"],["B8988","333fa24ccadac004b431a33fc201fa85667fd862",1331,"001dd9e4b54056ad8802364fd49094f19726fba701e022b926139013d41e5f5e"],["B9115","33f7e3a7f9046f38576b184a15269df7697e10bd",931,"b487f82928d8fb6087f7b1b864311d29b2031cba36dbe16b4e56ea8944e1460f"],["R10249","7c5ba1df6128352a1bd61f3c21019980ee4a3232",856,"9a7a60d19a381cbcf23891e02405f38d55c010be32242604de95b06a785e0087"],["R10253","90aa711280fa335546b8dfc028b757c588a71b43",1151,"b9d6ada2bd5849f2aa72c5f1657f6d952e17392f945d9c8a97c43df9e07abbc4"],["R10258","19cfbaef2248bae9a4e113089a04f772e80b82ab",1336,"428ad1e11bcec55a4f4d716deb48aa149e11c3cd5ed5823d73bbfaccbb8509f8"],["R10269","61aff4b8df3808192321de96237758f313c3a99b",816,"5e153eca9c6440f334668c4ac7df0e5e4d3148efaeded08b64626ae1f16d9a3c"],["R10275","a374f3a3930b95124fa8d8adcdcda331d9c2242e",632,"fe6b25756903af961cc3bc5667f47f5c9c763e0b90269513b81581b41987a65b"],["R11311","6fea91be0dbb833604465133f1c18620ef3c47d4",1235,"bfab5c6577909d5b0563c8a8c62194fc93373149d64a0f1d9ef2edf206eafa6e"],["R11313","e8d8d28b9e33aeec1bf4bb9f3d0cb4c42b1338f9",1233,"95cc6363469e6cf9c40bc7f9ab63a993816deb4dce65c5920469dcd9d4a1691d"],["R11315","3f988b3b67aa5a5704382001c4021c0ce5790caf",1231,"9d7696733e5a186373f2aa66b105b447f2a7e21ad7cc7ce5e5c105ab4e7aa3f5"],["R11317","00cd01d42f916a02d2a7632b8fb657529d59ed29",1236,"47df4494f89d43ac88d60a82ad71052b1312d4426b772a93ea13dcd5833d2377"],["R11319","a2dd60c90b29477955d851903e2776ef6bb30415",1218,"027289dcdd67891eab1376ba9da72587c32a052bd827c6225bfc57d496409236"],["R11321","97c97e862734b94cc53c8e4632740cea991ffd23",1213,"e9096d81050238f7fd22d0250f7d33384ddbb40d9ec2445454894224a78171c7"],["R11323","83aca5ed8a4e42394b64b0677ae182a026db27a0",1218,"7a3ce75fced6548d3f0630b35dd9e2f40f906c16a3d924d04185bc7706616c6f"],["R11325","02e847675d3406ea5fb8436edab480b3b4bff1eb",1213,"eace9075e9550d653751b13101afba093a6bafc10b1b54bb6035518d4f0fcb7c"],["R11327","d34a74e9410f8b17db7f6d4c2a13cf9f81577f71",1217,"3c89464bb716472c6033fdd3dbdd2913df4838c9c896ff7feb84901cf3bc2728"],["R12069","7bf4d28482077837d93725dd718d9165ac5242f9",828,"841e004daad4eee33360ea4fa98b7c547ff50d8c7dc12a3153756ff5854a1bc6"],["R12108","e31c65f7f4857dd1fecdbc0e1a345afa06fa2d18",791,"b60d77c5b290603d60e59b899ee4605fe2c2cbbd3c8e8f3411056b6193b4cb9a"],["R12135","c977d8eec69b099ccff5a9b7fa4fd9b1e51711e9",35976,"d847b682cb6801db84f77735e7174265dfb39e3b52bf0704a06f148895d21a27"],["R12963","894c14a9f9d63d7cab0022c77e23ca2eea7cfe32",2604,"b2d3f9ff9de21b246355cddfcc5a48f7db155af1f5bf9af19fe81ee8928d8791"],["R12968","a772a94cecfe67ea1eeb8acae68ee23b6bdba3c3",4270,"d9587c0ba737779eedab837519088e72a753bf3962aeaf46694bdc6d9513d6ad"],["R13005","6c8b67df5822e97f5a2a4938b6edc848683c3276",32457,"41bf6746feec4e0b86a881498e0a4a7b92b6ae90a0784117eaead3e7c1f24433"],["R13514","57d5f3971b95147b4de86979b1f59c88536e4fa1",849,"11c7a6f97fc318436c8cd994cddd226f0d938ec52dd7b51a96e20645cd02ad51"],["R13515","9cd247a9e5a1d6bba6d80e1c8d8c390f2191f0b1",9970,"6941142cb4d6e9cd94bcdec5921851ff5fcceceffa9a8a664c604c8bee5a0031"],["R13524","7f4f1ea7a07949b38e680e8ef9727e640373f7b8",1338,"2ca64dfbe4c643025b831c5e1add72521eafd26ae8277efede773b374f571655"],["R13528","fdf634c28a1e7f3828a0da031898cdfec098eab4",1336,"cc895e66db10890b986e608093739e391fb34ec13b3f2172635414a749f37e23"],["R13531","3510bafff31a539af7c35d3ddc3cabab5fb4a386",1338,"6a7204b63dd5570cf2a7ff6f9c2b9dd21b7e963966109e6f02b7ee9567b52378"],["R13749","32d2b2d184ab926088b19bfdc241ff1063246d4a",4480,"d5b9263aedd77853c8da3b1edbb7de89cf57d1d1301ab9dda5eab8494df0909b"],["R14383","faab73f30ac877d7d9a905eb44c6222c1d6f6e02",368,"725f4223bf982df93cfffaf34ad975ed564b2ad997311618dd6d11f561c7b333"],["R14393","58ffbbcd8d795d7680956828faedc24f60177ae3",286,"cc014e0d213fd1b97c0a52c9b7fe825b1638af19be2639da578e49cfcc066cbc"],["R14896","e783cf0beeba37a06c99ec6e8f459c20f4326b0e",768,"50d9745a8af59f9e95b115692a5c63915a9f4be6315611a49f2e61232575a0f9"],["R15053","ba4c347aeaf533092506ffbd3b3446117e7f5db8",1592,"5fa58523405888368aa49bf01144cc082d9ce64bf6fa50bb6e21ada7f7455c6b"],["R15201","a3c4020d0eadd4dbcf7b99f6aa6413f6d139815a",6212,"7627c183740ad166b67857ff1f5a3a5c473a6aaedd09a936085a023fbae0e3d5"],["R15312","92b6fbb5bc855a181b8888cf8c29f9691f9d3c8d",1243,"41990befef5568f62f84e2ddfa7ca6fed411d9ab66e4d495e2a18d58719d54ae"],["R15357","c57e326a8c0943e69048cf2d6bd59eab9a2c08d7",1815,"8a29cea93639d4c9bc7ee5c5f42d26b647f5cd8e4e89f7d5614ad572e50e80f9"],["R15361","4b4ac4d0c865a55d31f7834826e5a5a6ac8fe3fa",3741,"3a08f825e24f4d2a56250fd044515f9a0d0857ce53a91df0c29b34577ef34b6d"],["R15910","a0ef34ec6c7bced26fd82b80da5205caf45e5da5",1551,"017c20914c35043a22da1f629f93fe31a1a25c3a936c8ee8710f8bfe8a216d02"],["R15911","a02c5c036a77d0843f73f3b53f67887c2feab54e",1459,"289d69634fe97a824f24f670d2933a7714bd35e31ff5cd6c66329eba9c322928"],["R15922","7a2178c405f37ae45b212c0fca8bc40e4e81a9cf",717,"fa54204a019b04569a3c681b02b781ca7896d66422bf55a36efbf864dadd9c75"],["xref2","e5804d64d461e25bdf7eeab2dc52c543723050d3",15093,"4e6c8ae6724be8349cd9f3171eae92a58f7d317200af4b1954cca74e0fc4be3a"],["xref3","f6362ac868f73734e0c77f2ba4ff04618e5b34cb",77179,"13c32ddda9bec502ca4f943f2dffb2624dcac25284e1f2bc74dcdc9e6f9291c9"],["xref4","a1f41c83e06a7228c6c1a53711285b39ce7ef5eb",944,"1e7252e5ca3738903514af0271d8f7da0e2eca9fb8900a40f83a0e704e280fbd"],["xref5","ac0bb178827da87d6527161330e9fb758fc06f71",5467,"0bccdbfbf08e8ada873a1e8a29d34db0c4dbf92a2ddaddfccfccf204868947a0"],["xref6","8dc51196f375d5e920cbcc96e01f2ca5ba8339fd",228,"4a4f14e040a5c6d041f053acb478d4fa8c4f61b63be1685d59f51adbe4caf4ee"],["xref9","59dab6edb6b18a70d4256b121b604c09f97dce2c",10761,"b845123311f07017f55002984da677ef2cdf8341cde0d9b994c4f1930d575bdd"],["xref10","73331adfff655f3dcfc85f7b2f1025f731392b5b",41372,"ba0b06e325e5be0362a2ba22f8daa9e9764ec50506ec4e26c645f86d37505177"],["xref11","b8d5bdc2d4483ae7847603f4c16f45ffb8d1ea82",10717,"044dd727995df9dc5d94927a0f53ac3ad2a33931046882a5f2517971931c9280"],["xref12","f9c1f53298d39190dcb0a4a4af33e50de0485f7c",10021,"bdd0ea45398d05f90bc59404c0f682fdf679dc3a95a08828be927b23b99f02e1"],["host0","a70758bf1cb9b5d5110f250db719fbae5106bc9b",15120,"ccbf8819d76aac9b25da7ace8f7ad87f70e8f5232c7faade1511ca201b17f1b2"],["host1","7aac1688b98f8420b8af22b3b184e65226cf1409",15120,"9eecd02fe230ae8a250fb90dbb022afd4229e8067447b1cfe61c5f9642e442c0"],["host2","5fe8773478e7b09c02507da18d73afc5c322d688",15118,"c607dbdcd963683e523f1c635684fdc15476527e774dff6d7b1ecdd74ec1a813"]]
COUNT=50
def inputs(root):
    out={}
    for code,oid,n,digest in REFS:
        raw=(root/oid).read_bytes()
        check(len(raw)==n and sha(raw)==digest)
        check(hashlib.sha1(("blob %d\0"%n).encode()+raw).hexdigest()==oid)
        text=raw.decode()
        check(text.strip() and "\x00" not in text)
        if code.startswith(("R","host"))or code in {"xref2","xref3","xref4","xref5","xref6","xref10"}:
            value=parse(text)
            check(isinstance(value,dict) and value)
        else:value=text
        out[code]=value
    for code,name in zip(["R12135","xref2","xref3","xref4","xref5","xref6"],["reference_inputs.json","reference_results.json","workload.json","protocol.json","renewal_mac_q31.hia.json","cost_policy.json"]):
        n,digest=next(r[2:]for r in REFS if r[0]==code)
        check(out["R12108"][name]==dict(sha256=digest,bytes=n))
    return out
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
    check(bits.bit_length()<=len(ordered) and previous["covered"]==41865)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))


def other(d):
    import re
    parsed=[]
    for id in ["B16766","B25186","B29580","B30031","B40642","B7351","B9115"]:
        z=d[id]
        check("\nOK\n" in z)
        parsed.extend(map(int,re.findall(r"\bRan (\d+) tests?",z)))
    check(len(parsed)==7 and "(check-sat)" in d["B41178"])
    try:parse(d["B12686"])
    except json.JSONDecodeError:pass
    else:raise ValueError("expected incomplete record")
    records=d["xref10"]["slots"]
    check(len(records)==81 and d["xref10"]["window_count"]==224)
    fields=sorted(records[0])
    for line,x in zip(csv.DictReader(io.StringIO(d["B10833"])),records,strict=True):
        check(sorted(line)==fields)
        for k,v in line.items():
            check(k in x or k=='first_dev_crossing_s')
            y=x.get(k)
            if type(y)in (int,float):check(float(v)==y)
            else:check(v==(""if y is None else str(y)))
        check(x["status"]=="ok" and x["quality_gate"]==(x["balanced_accuracy"]>=.9 and x["brier"]<=.1))
    all_arms={}
    for regime in sorted({x["regime"]for x in records}):
        by_arm={}
        for arm in sorted({x["arm"]for x in records}):
            rows=[x for x in records if x["arm"]==arm and x["regime"]==regime]
            check(sorted(x["seed"]for x in rows)==[601,1601,2601])
            by_arm[arm]=dict(ba=mean(x["balanced_accuracy"]for x in rows),brier=mean(x["brier"]for x in rows),
                passed=sum(x["quality_gate"]for x in rows),median_fit_s=median(x["full_fit_s"]for x in rows))
        all_arms[regime]=by_arm
    stream={}
    for source in ("B8988","B10902","B30896"):
        rows=list(csv.DictReader(io.StringIO(d[source])))
        check(len(rows)==8 and len({u["task"]for u in rows})==1)
        cnt=int(rows[0]["rows"])
        check(all(int(u["rows"])==cnt and int(u["seed"])==13 and abs(int(u["before"])-int(u["after"]))<=int(u["changed"])<=cnt for u in rows))
        by={(u["controller"],int(u["scale"])):u for u in rows}
        check(len(by)==8)
        full=[by["filter",k]for k in (8192,32768,131072,524288)]
        for u in full:check(0<=float(u["mean_l2"])<=float(u["max_l2"])<=float(u["upper"]) and int(u["changed"])==0)
        stream[rows[0]["task"]]=dict(rows=cnt,changes_8192={c:int(by[c,8192]["changed"])for c in ("none","tap","filter")},
                       maintained=[int(u["maintained_bound"])for u in full],l2_8192_max=float(full[0]["max_l2"]))
    admissions=[d["R"+str(n)]for n in range(11311,11328,2)]
    check(all(a["archive_bytes"]>0 and a["files"]>0 for a in admissions))
    profile={}
    for j,i in enumerate((13531,13524,13528)):
        u=d["R"+str(i)]
        size=u["size"]
        base=d["host"+str(j)]
        check(base["size"]==size and u["ids"]==[base["weights"][0],base["weights"][4]])
        check(u["inputs"]==d["R13531"]["inputs"] and all(len(row)==32 for row in u["inputs"]))
        projected=d["R13005"]["models"][size]
        lane=d["R15312"][size]
        ex=projected["expected"]
        check(ex["parameters"]==base["numel"] and ex["bytes"]==4*ex["parameters"])
        check(ex["verified_active_tensors"]==ex["verified_original_tensors"]==base["tensors"])
        check(ex["first_changed"]==projected["width"]**2 and lane["width"]==projected["width"])
        check(lane["bytes"]==32*projected["width"]+16)
        profile[size]=dict(numel=base["numel"],first_changed=ex["first_changed"],stem_bytes=projected["stem_bytes"],
                           parent_id_matches=ex["active"]==base["weights"][0][0],guard_bytes=lane["bytes"])
    return dict(legacy_test_count_entries=parsed,incomplete_json_retained=1,admission_files=sum(x["files"]for x in admissions),
         occupancy_archive=all_arms,stream_archive=stream,physical_profiles=profile)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    for key in ("cache","deps","previous","ledger"):a.add_argument(key,type=Path)
    args=a.parse_args()
    d=inputs(args.cache)
    updates=roll(parse(args.previous.read_text()),parse(args.ledger.read_text()))
    with tempfile.TemporaryDirectory()as t:
        identity,dll=build(args.deps,Path(__file__).with_name("q31_carry.hepta"),Path(t))
        check(identity==FROZEN)
        mac=Carry(dll)
        weights,matches,ref=legacy(d,mac)
        long=evolve(d,weights,ref,mac)
        audit=dict(legacy=matches,dynamics=long,auxiliary=other(d),derived_q31=weights,
                  native=dict(identity=identity,source=SRC,calls=mac.calls,rejected=mac.rejected,trace_sha256=mac.sha.hexdigest()))
    print(json.dumps(dict(**updates,refs=REFS,bytes_new=sum(u[2]for u in REFS[:COUNT]),audit=audit),indent=2))
if __name__=="__main__":main()
