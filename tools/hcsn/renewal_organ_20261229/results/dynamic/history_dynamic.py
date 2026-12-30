"""Streaming identity and length audit of outer Git objects. No archive execution."""
from pathlib import Path
import hashlib,json,argparse,re,collections
SERIES=[["audit",8745,8761],["boundary",8775,8821]]
ROWS=json.loads('''[["P8745",453709,"aae6b17b73d90af9ea42033c3d782d46c902989df2b7412b79b8e6a0c5e88e46"],["P8746",2161132,"c54caa8bca54ccdb6a150d69a92bae30914b9c1b5c096743a4315fdaa8f38698"],["P8747",32526,"4afb4aa0184d3bb2861e945e525cc97a96d9fa14d311607f874929a83af7803b"],["P8748",324989,"91f976b297dca473de220af24df3c3efe74e3f8749ea474318c621d1bd7316b3"],["P8749",180310,"f9fdedfe5057215e06b4930f06efd222ba5f1d7b343d6cb8510c371b30e659fe"],["P8750",2353913,"2f8e0f2daf9dde3d88a48bd84171d7bd8a7ad3810ecab3a2e8027a10ca0523a1"],["P8751",331850,"f7e1da390356715350d725e0c84cf431751e9243d25770687b6e921117e25848"],["P8755",347983,"b9f382800df0ea218446cefaf0930da93153a4050dbda11d3d290358233cb743"],["P8756",3487036,"15910ad85e7c138a9ff332d99950e44c445873b20d6e5a2d591c93cb77b12e0d"],["P8759",467717,"3e420d9ccf59749a03e10b767376ff5294bbfc5298b233a4ca578c60a1bde8a1"],["P8760",1499438,"2af7d1792a70f081be8160870ec438460e569d5b846782c7d3616a4161a458cc"],["P8761",65350,"7b86d53fb74607033d3ceab318fb6d6898b1e5adf352f70b88e8fbff35b0e7a2"],["P8775",3875221,"8778da5d3facc96d436d5f26d9d3b7d553f1a5f99a99a8bb84d0c88379ef8f83"],["P8776",4103464,"e1e6ab8c16afed6a7299b57580d36454da7b3f53a97570010292c943a50417fb"],["P8777",5358883,"b75cfd241112f207ae5773486118a97e9a7b01930aabe4e5408613bc95b378c7"],["P8778",4053335,"46a7d07b414dde6923f13917e2eba94cd9381f354215e8a3f3c4be7b2865f4a6"],["P8779",4128625,"03c96f42925a9ffee7f5e2b0448ec46bb2f0e3c4363681837bef3d130f50e303"],["P8781",80788,"7cc1f552a726dcd7b54e9a94addc8b70b231605f56668a6c987d8275386e88e9"],["P8782",236989,"465835ee960459ba3dff506175950fbe07e9c3ceafc06c859e8e80a851933512"],["P8783",403198,"b48d680961183c78b0ee467e61f60d5a696662f9b7899544461a041bc5f468a8"],["P8784",314731,"8311f706e59752f511002a728282d797d12405620f33e740ef08a0346fa919b1"],["P8785",284768,"c4f754367bc4118a83c2d0a545566f5c6431e0e04c1e006b054dc8b37776f07d"],["P8786",48450,"c63872218d7baa86e030e46571c14db1e1114f158fa434267e97d6e8daf7e4b6"],["P8787",20112,"def632e1c9cda0af45940ff276156607eb32028f0dcc29956cdd210af1acde0a"],["P8790",48758,"b294d130eb91b5bfab1cf815313fc36fb8d8001fa52d59b28692e51144bd729d"],["P8791",836257,"df8c24f55a5d2c3b7591863520470f68ad73c27d260f5223956353afbb7fdb24"],["P8792",987323,"d6514d2fbda7783c940f688c0ddbe1e0327b473b6b89decd577e52f6567bb463"],["P8794",286310,"8c78b974d7eedda7d04045c724e570b44fe2f878b53d0939eba0446d3926e56e"],["P8795",122204,"8e4acecb41a7ccb17ac031befd6b8e46e8a26375ecc00f71362619bf3ab9898e"],["P8796",1781056,"5c1093d472dbd2ec2e6e482744de37d3eb138b0bd2695dcc804adda0deafc3bd"],["P8797",232647,"6a1bb084cfffc1646345de000feb78126435243a4992ddd09717d0f43b82b82f"],["P8798",391975,"42640e87a252f8d85e824ee86a5d94e95e6fac1e554b581b8fc1563073698817"],["P8799",158476,"455aa556578dd9559ded74c0c8cb8424daf3215b03aa228bcfef64e509ccb97c"],["P8800",33718,"c0c0a300d2e7fcc0682acf11e2770ad03131ab4f9ac55fab3206dc1424f43e5f"],["P8801",221810,"fc0eda78ab362022b337ef7792129ed7fe1b4fe5b209e83edc4d1096f501aa0c"],["P8802",11931,"ccdf793bd015fc7dc9a1bd6a7f6c09fe165b69b6a40a624bb39a91207109d50d"],["P8803",11051,"bb28c8d835585893e0fe630b60353196e44c71d82be4884de8583127538389d8"],["P8804",854654,"2ec499b9c470322bf5bc3f6c3e34e2106697314bcc0679a943fe6f0f89ed8cd4"],["P8805",610982,"9d0d94ffa956f93b63b62b5af8f9af1881240cdcd6b1e3eb3b44d1b5bda2727a"],["P8806",177521,"49c2d3693beb4d139a1ed99dd5c5e6db2b41f94a8a418400a698f4fc54a0d4a9"],["P8807",488624,"174d9e5eb963d1a3c12a994c92951774199e99f21c7ed085a093b0806bc7c1a8"],["P8808",1016938,"40cd1abbd9550ee323be41b4d8b4925fbe6b47db3368492b81a7699ec260471c"],["P8809",49434,"f6ba19139f8e9d45c04271727e9e7712a54d4feacd2747018626bc4bec3d68e0"],["P8810",150488,"1510b6b48590f3620cb69e763b14b7b28b8ca32143e83c5bc7341dc535c38a04"],["P8811",57263,"3ef57bf3f40c09d7e8bda203e1178880baf9754f9647bb0413ab77823ec9a6b5"],["P8812",1185395,"a170d61112dec69a778b6ba63949f3e792e8dd7c19b13eecf268933db4c20648"],["P8813",18904,"bb97da42f73fc805074c3cc2b89b81ac8aa6049249ab48e7ae2128737b6adfee"],["P8814",1078230,"e553cdf108a41c169563b2a7e8e3cc3db4bbf1c596bd448ba8f9b6b13cefd44b"],["P8815",914390,"ae048a91f40ad3ef3ef7a9cb5b195f48089693bd718eea45d8035a79be0bfb35"],["P8816",53616,"98a25ae6728b2462d160016b7eba8ef7ab9184516b16a75b1218b03569d08faf"],["P8817",360566,"c4b3675ff39a6ed7c3d9ef4038c6ac926ec778d6d7d98e99ad7a9a1fa0b4563b"],["P8818",15399,"60f1c5062523678a179adfef4568ac05772da5d95d264a3fe6a5da89ed8839b9"],["P8820",40143,"64e5184f1d5d5de6c98c7ba0849b384abcc367611581c63ddcad84ceac677dc0"],["P8821",42666,"58f961bfa34a30c2cfc3dfa1f28b9fc6261f90a327b5b7eae8b43e5664d26d02"]]''')
FINGERPRINT='dac305bafe59ea1ae339b806907a098e7d3be54dbffcbb47d4926f5af4b2bfb4'
def check(value):
    if not value:raise ValueError('integrity or coverage')
def replay(ids,root,recorded):
    h=hashlib.sha256(json.dumps(ROWS,separators=(',',':')).encode())
    check(h.hexdigest()==FINGERPRINT)
    check(len(ROWS)==len(ids)==len(set(ids.values()))and set(ids)=={r[0]for r in ROWS})
    totals={}
    for key,n,digest in ROWS:
        oid=ids[key]
        check(re.fullmatch('[a-f0-9]{40}',oid)and re.fullmatch('[a-f0-9]{64}',digest))
        check(0<=n<=6*1024*1024)
        if not recorded:
            f=root/oid
            check(not f.is_symlink()and f.is_file()and f.stat().st_size==n)
            content=hashlib.sha1(b'blob '+str(n).encode()+b'\0')
            checksum=hashlib.sha256()
            with f.open('rb')as src:
                while chunk:=src.read(65536):
                    content.update(chunk);checksum.update(chunk)
            check(content.hexdigest()==oid and checksum.hexdigest()==digest)
        part=[row[0]for row in SERIES if row[1]<=int(key[1:])<=row[2]]
        check(len(part)==1)
        t=totals.setdefault(part[0],dict(count=0,bytes=0))
        t['count']+=1;t['bytes']+=n
    return dict(group=totals,identities=len(ROWS),bytes=sum(r[1]for r in ROWS),
        check_mode='receipt_only'if recorded else 'local_bytes',manifest_sha256=FINGERPRINT,
        payload_sha256_unique=len({r[2]for r in ROWS}),full_archive_decompression=False)

from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import tarfile,io,zlib
def selected(ids,root,key,target):
    oid=ids['P'+str(key)]
    f=root/oid
    check(not f.is_symlink() and f.is_file() and f.stat().st_size<6*1024*1024)
    raw=f.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==oid)
    de=zlib.decompressobj(wbits=31);body=de.decompress(raw,32*1024*1024)
    check(de.eof and not de.unused_data and not de.unconsumed_tail)
    with tarfile.open(fileobj=io.BytesIO(body),mode='r:')as t:
        for i,m in enumerate(t):
            check(i<129 and m.size<=1500000 and not m.sparse)
            if m.isfile()and Path(m.name).name==target:
                yield json.loads(t.extractfile(m).read())
def single(ids,root,k,n):
    a=list(selected(ids,root,k,n));check(len(a)==1)
    return a[0]
def barrier(ids,root):
    a=single(ids,root,8821,'RAW.json')
    with localcontext()as c:
        c.prec=100
        gaps=[];counter=[]
        for row in a['constant_drive_records']:
            g=D(row['reset_gap_minus_delta'])
            check(g>0 and row['passed'])
            gaps.append(g)
        for row in a['euler_counterexamples']:
            overshoot=D(row['euler_center'])-D(row['upper_center'])
            margin=D(row['upper_center'])-D(row['latent_exact_center'])
            check(overshoot>0 and margin>=0 and abs(overshoot-D(row['euler_overshoot']))<D('1e-70'))
            counter.append(dict(step=float(row['step']),overshoot=float(overshoot),exact_margin=float(margin)))
    return dict(archived_drives=len(gaps),minimum_recorded_gap_slack=float(min(gaps)),euler=counter)

def closest(a,b,r,budget):
    # Integer lattice. Eliminate y using 2x+y=r. Dual signs reduce l1 to four halfspaces.
    lo,hi=-budget,budget
    for s in (-1,1):
        for t in (-1,1):
            k=s-2*t;v=budget-t*r
            if k>0:hi=min(hi,v//k)
            else:lo=max(lo,-((-v)//k))
    if lo>hi:return None
    x=max(lo,min(hi,(a+2*(r-b)+2)//5))
    y=r-2*x
    check(abs(x)+abs(y)<=budget and 2*x+y==r)
    return (x,y)

def projection(ids,root):
    checked=0
    for n in range(9):
        for r in range(-19,20):
            cand=[(x,r-2*x)for x in range(-n,n+1)if abs(x)+abs(r-2*x)<=n]
            for a in range(-4,5):
                for b in range(-4,5):
                    z=min(cand,key=lambda q:(q[0]-a)**2+(q[1]-b)**2)if cand else None
                    check(closest(a,b,r,n)==z);checked+=1
    # Exact decimal idealization only. Archive uses binary64 and an inner safety margin.
    opt=(F(101,300),F(-11,150));delta=(F(1,25),F(1,50))
    check(sum(map(abs,opt))==F(41,100) and 2*opt[0]+opt[1]==F(3,5))
    v1=[];v2=[]
    for trial in selected(ids,root,8786,'raw_evidence.json'):
        v=trial['cases']['budget_rejection_with_feasible_alternative']
        check(v['budget']==.41)
        pre=v['request']['weights'][0]
        check(pre==[.3,-.1,0.] and v['request']['keep_boundaries']==[[0.,0.,1.]]and v['request']['target_boundary']==[2.,1.,.5])
        z=v['rejected_candidate']['rows'][0]['delta']
        check(max(abs(x-y)for x,y in zip(z,[.04,.02,0.]))<1e-12)
        v1.append(sum(abs(x+y)for x,y in zip(pre,z)))
    for trial in selected(ids,root,8781,'RAW_CASES.json'):
        cases=trial['cases']
        v=cases['old_budget_counterexample_closed']['result'];r=v['rows'][0]
        check(v['accepted']and r['requested_editable_budget']==.41 and abs(r['rhs'][-1]-.6)<1e-12)
        err=max(abs(x-float(y))for x,y in zip(v['candidate_weights'][0],(*opt,0)))
        check(err<1e-10 and cases['minimum_l1_conflict']['budget']==.29)
        v2.append(err)
    check(len(v1)==len(v2)==2)
    q=2**24;A=round(F(3*q,10));B=round(-F(q,10));R=round(F(3*q,5));cap=41*q//100
    x,y=closest(A,B,R,cap)
    check(closest(A,B,R,29*q//100)is None)
    return dict(first_rejected_l1=v1,exact_decimal_solution=list(map(str,opt)),version2_max_coordinate_errors=v2,
        integer_enumerations=checked,q24=dict(original=[A,B],rhs=R,cap=cap,selected=[x,y],budget_slack=cap-abs(x)-abs(y),
        target_conversion_error=float(F(R,q)-F(3,5)),infeasible_at_029=True))

def sensitivity(ids,root):
    r=single(ids,root,8787,'raw_evidence.json')['cases']['implicit_derivative']
    def flat(l):
        for a in l:
            if type(a)is list:yield from flat(a)
            else:yield a
    v=[z for k in ('inputs','bias','weights')for z in flat(r['reverse'][k])]
    d=[z for k in ('input_direction','bias_direction','weight_direction')for z in flat(r[k])]
    check(len(v)==len(d)==len(r['finite_difference'])==15)
    adjoint=sum(x*y for x,y in zip(v,d))
    forward=sum(x*y for x,y in zip(r['cotangent'],r['tangent']))
    err=max(abs(x-y)for x,y in zip(v,r['finite_difference']))
    check(abs(adjoint-forward)<1e-12 and abs(err-r['maximum_vjp_fd_error'])<1e-12)
    spans=[]
    for entry in single(ids,root,8794,'SENSITIVITIES.json'):
        left,right=entry['paired_identifications'];h=entry['difference_step']
        fd=[(p-m)/(2*h)for m,p in zip(left['parameters'],right['parameters'])]
        check(len(fd)==5 and max(abs(x-y)for x,y in zip(fd,entry['finite_difference']))<1e-10)
        delta=max(abs(x-y)for x,y in zip(fd,entry['analytic']))
        check(abs(delta-entry['maximum_absolute_difference'])<1e-10)
        gains=[]
        for arm in (left,right):
            jac=arm['observation_jacobian'];check(len(jac)==5 and all(len(row)==16 for row in jac))
            op=max(sum(map(abs,row))for row in jac)
            check(abs(op-arm['local_label_to_parameter_linf_amplification'])<1e-6)
            # The sign vector of a maximal row attains the induced infinity norm.
            row=max(jac,key=lambda col:sum(map(abs,col)))
            sign=[(x>0)-(x<0)for x in row]
            check(abs(sum(a*b for a,b in zip(row,sign))-op)<1e-9)
            gains.append(op)
        spans.append(dict(archived_step=h,abs_delta=delta,induced_linf=gains,
                    linear_q24_halfstep_bound=max(gains)/2**25))
    return dict(reverse_vs_archived_fd=err,forward_adjoint_difference=abs(adjoint-forward),event_prefix=spans)
def extra_report(ids,root):
    return dict(project=projection(ids,root),sensitivity=sensitivity(ids,root),barrier=barrier(ids,root))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--receipt',action='store_true')
    a=p.parse_args();ids=json.loads(a.index.read_text())
    out=replay(ids,a.cache,a.receipt)
    out.update(extra_report(ids,a.cache))
    print(json.dumps(out,sort_keys=True,indent=1))
