"""Causal dyadic projection with a sharp all-interval Brier cap, evaluated offline.
The public historical inputs are read as data. No model fit or execution of retrieved artifacts.
"""
import argparse,itertools,random
from statistics import fmean
import ctypes, hashlib,json,math,struct,tempfile,sys
from pathlib import Path
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def check(cond,reason='verification'):
    if not cond:raise ValueError(reason)
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('project_brier',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='c4992a38eb05e9fcf3c2d1e63e626979331cad2436f92334d67d05b99fc7139f'
FROZEN={"core":"778b2126181a878bb63e5ebbce0702dcb0d3bcc4616f7fd67a94be9005fa07ed","object":"e1b130f6738c24e242a387bcfa558577a1817c810c374850aab537d06c1efb8a","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"51260d5c3fcf5e26ecedeff646adb19ef4e564ed99e33f86e79dfa53963f183b","bytes":21912,"rebuilt_twice":True}
FILES={
  "R14173": "43afb68242bafec0900062d0d81d3c034955ee86",
  "R14174": "a176239be6026db867185f74c890cd72b947ee2d",
  "R14179": "3fafca893c951967c376603d0d3eb7b8dca0f753",
  "R14175": "1103cee350f6e13a8b1d76fd36240db789ab1552",
  "R14177": "6d3160e8583ea5e11304e8ae2b40cda97cd1b523",
  "R14196": "d6fab91ca7d932c0ab1a3f8f292ffcb4e3adf57b"
}
Q=1<<24
S=Q*Q
PLAN=[0,2*Q-1,S//4096,S//256,S//16,S//4,S]
def reference(p,c,b,k,q=Q):
    if not (0<=p<=q and 0<=c<=q and 0<=b<=k<=q*q):
        return 0,0,0,0,1
    m=p if c>=p else q-p
    u=min(abs(c-p), math.isqrt(m*m+b)-m)
    z=p+u if c>=p else p-u
    d0=z*z-p*p
    d1=(q-z)**2-(q-p)**2
    check(max(d0,d1)<=b)
    check(u==abs(c-p) or (2*m+u+1)*(u+1)>b)
    return z,min(k,b-d0),min(k,b-d1),u,0

class Projection:
    def __init__(self,dll):
        self.total=0
        self.traces=hashlib.sha256()
        self.call=None
        if dll:
            check(sha(dll.read_bytes())==FROZEN['elf'])
            self.so=ctypes.CDLL(str(dll.resolve()))
            self.call=self.so.project_brier
            self.call.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
            self.call.restype=ctypes.c_uint64
    def predict(self,p,c,b,k):
        src=struct.pack('<4Q',p,c,b,k)
        expected=reference(p,c,b,k)
        if self.call:
            buf=ctypes.create_string_buffer(src)
            out=ctypes.create_string_buffer(40)
            check(self.call(buf,32,out,40)==0 and buf.raw[:-1]==src)
            vals=struct.unpack('<5Q',out.raw)
            check(vals==expected,'native')
        else:
            vals=expected
        self.traces.update(src+struct.pack('<5Q',*vals))
        self.total+=1
        return vals

def sanity(model):
    cnt=0
    for q in (1,2,4,8,16):
        for p,c in itertools.product(range(q+1),repeat=2):
            lo,hi=sorted((p,c))
            # independently enumerate the full feasible set before looking at the formula
            costs=[(max(z*z-p*p,(q-z)**2-(q-p)**2),abs(z-p),z) for z in range(lo,hi+1)]
            for b in range(q*q+1):
                grid=reference(p,c,b,q*q,q)
                expect=max((dist,z) for need,dist,z in costs if need<=b)
                check(expect==(grid[3],grid[0]))
                # Maximality at this q is on the coarse subgrid. Native works on the full grid.
                f=Q//q
                full=model.predict(p*f,c*f,b*f*f,S)
                check(full[3]//f==grid[3])
                cnt+=1
    for p,c in itertools.product([0,1,Q//2,Q-1,Q],repeat=2):
        for k in PLAN:
            for b in sorted({0,k//2,k}):
                model.predict(p,c,b,k)
    rng=random.Random(770179)
    for _ in range(4096):
        p,c=rng.randrange(Q+1),rng.randrange(Q+1)
        k=rng.randrange(S+1)
        model.predict(p,c,rng.randrange(k+1),k)
    bad=0
    for j,value in itertools.product(range(4),[2**64-1,2**63,S+1]):
        case=[Q,0,0,S]
        case[j]=value
        check(model.predict(*case)==(0,0,0,0,1))
        bad+=1
    check(model.predict(0,Q,2,1)==(0,0,0,0,1))
    return dict(enumerated=cnt,invalid=bad+1,stress_calls=model.total)

def load(base):
    data={}
    for label,b in FILES.items():
        body=(base/b).read_bytes()
        check(hashlib.sha1(b'blob %d\0'%len(body)+body).hexdigest()==b)
        data[label]=list(map(json.loads,body.splitlines())) if label in ('R14175','R14179') else json.loads(body)
    return data
def logrisk(errs):
    return math.log(fmean(math.exp(2*x) for x in errs))/2
def scores(errs):
    return [fmean(errs),logrisk(errs)]
def qualification(series,y):
    results=[]
    for column in ([r['parent'][8] for r in series],[r['candidate_q24'] for r in series]):
        errs=[(max(0,min(p,Q))-target*Q)**2 for p,target in zip(column,y,strict=True)]
        results.append((sum(errs),math.fsum(math.exp(2*e/S) for e in errs)))
    return all(d<c for c,d in zip(*results))

def audit(data):
    ids={r['repo']:r['y'] for r in data['R14196'] if len(r.get('y',[]))==16}
    check(len(ids)==11 and len(data['R14179'])==176 and len(data['R14175'])==11)
    ref=data['R14173']['references']
    rust=data['R14174']
    check(set(ref)=={'host','reduced'} and rust['agreed']==dict(inputs=11,take=11,prior=11,active=11,candidate=11,hidden=0,logits=0) and rust['compared']==11 and rust['complete_pass'])
    check(rust['matched_reconstructions']==dict(host=0,reduced=11))
    traces=[]
    comps={}
    for index,item in enumerate(data['R14175']):
        seq=data['R14179'][16*index:16*(index+1)]
        y=ids[item['repo']]
        check(all(v in [0,1] for v in y))
        for name,key,n in [('q','inputs',32),('h','hidden',1024),('logits','logits',28)]:
            values=[v for t in seq for v in t[name]]
            check(len(values)==16*n and sha(struct.pack('<%dq'%len(values),*values))==item[key],key)
        take=qualification(seq[3:7],y[4:8])
        check(take==item['take'] and item['prior']==(1+sum(y[:4]))/6)
        prev=[0]*8
        for j,r in enumerate(seq):
            check(r['repo']==item['repo'] and r['input_number']==j+1)
            check(r['generation']==1+int(j>=8) and r['previous']==prev,'generation or delay')
            old=r['parent']
            now=r['logits']
            check(old[:8]+old[9:]==now[:8]+now[9:])
            check(now[8]==(r['candidate_q24'] if take and j>=8 else old[8]))
            prev=[2*x-Q for x in now[8:12]]+now[4:8]
        ytest=y[9:16]
        cols=dict(never=[u['parent'][8] for u in seq[8:15]],admit=[u['logits'][8] for u in seq[8:15]],
                  always=[u['candidate_q24'] for u in seq[8:15]],last=[v*Q for v in y[8:15]])
        for label,col in cols.items():
            check(all(0<=v<=Q for v in col) and [v/Q for v in col]==item['estimates'][label])
            observed=scores([(v/Q-y1)**2 for v,y1 in zip(col,ytest,strict=True)])
            check(max(abs(a-b) for a,b in zip(observed,item['test'][label]))<1e-13,'published scores')
            comps.setdefault(label,[]).append(observed)
        traces.append((cols,ytest))
    summary={k:[fmean(col) for col in zip(*v)] for k,v in comps.items()}
    return traces,dict(panel=11,qualified=sum(r['take'] for r in data['R14175']),distinct_inputs=len(set(r['inputs'] for r in data['R14175'])),
                       paired_vector_sha256=33,causal_steps=176,readouts=77,rust_reconstruction_report=rust['matched_reconstructions'],
                       Brier_risk_by_method=summary)

def apply(model,k,parent,proposed,y):
    b=k
    track=[]
    loss=[]
    keep=0
    changed=0
    for p,c,label in zip(parent,proposed,y,strict=True):
        # The predictor has no label argument and returns both possible settlement states.
        v,n0,n1,u,reject=model.predict(p,c,b,k)
        check(not reject and u==abs(v-p))
        keep+=int(p!=c and v==c)
        changed+=int(p!=v)
        err=(v-Q*label)**2
        d=err-(p-Q*label)**2
        check(d<=b)
        b=(n0,n1)[label]
        check(b==min(k,k-max([0]+[sum(track[l:])+d for l in range(len(track)+1)])))
        track.append(d)
        loss.append(err/S)
    all_deltas=[sum(track[j:z]) for j in range(len(y)) for z in range(j+1,len(y)+1)]
    check(max(all_deltas)<=k)
    return sum(track),max(all_deltas),loss,keep,changed

def measure(model,traces):
    results={}
    for policy in ['admit','always']:
        by_cap=[]
        for k in PLAN:
            columns=[]
            peak=0
            for cols,y in traces:
                columns.append(apply(model,k,cols['never'],cols[policy],y))
                for alternative in itertools.product((0,1),repeat=len(y)):
                    result=apply(model,k,cols['never'],cols[policy],alternative)
                    peak=max(peak,result[1])
            diffs,real_max,loss,full,changed=zip(*columns)
            by_cap.append(dict(max_q48=k,cap=k/S,brier=fmean(map(fmean,loss)),risk=fmean(map(logrisk,loss)),
                better=sum(d<0 for d in diffs),same=diffs.count(0),worse=sum(d>0 for d in diffs),
                peak_real=max(real_max)/S,peak_fixed_counterfactual=peak/S,
                worst_stream_mean=max(diffs)/(S*7),best_stream_mean=min(diffs)/(S*7),
                full_proposal_steps=sum(full),altered_steps=sum(changed)))
        results[policy]=by_cap
    return results
def evaluate(base,dll):
    model=Projection(dll)
    data=load(base)
    checks=sanity(model)
    traces,reference_rows=audit(data)
    outcomes=measure(model,traces)
    return dict(script_sha256=sha(Path(__file__).read_bytes()),source_sha256=SRC,pinned_build=FROZEN,
        mode='compiled' if dll else 'reference',calls=model.total,io_sha256=model.traces.hexdigest(),
        files=FILES,original=reference_rows,tests=checks,actual_episodes=11*2*len(PLAN),
        frozen_input_episodes=11*2*len(PLAN)*128,frozen_input_intervals=11*2*len(PLAN)*128*28,
        results=outcomes)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--deps',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=args.out.resolve().parent) as work:
        dll=None
        if args.deps:
            stamp,dll=build(args.deps,Path(__file__).resolve().with_name('project_brier.hepta'),Path(work))
            check(stamp==FROZEN,'frozen compiler result')
        results=evaluate(args.cache,dll)
    with args.out.open('x') as f:
        json.dump(results,f,indent=2,sort_keys=True)
        f.write('\n')
    print(results['mode'],results['calls'],results['io_sha256'])
