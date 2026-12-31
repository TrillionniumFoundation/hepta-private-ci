"""Observable task checks independent of PFT authoring strings. All operations are integer-only."""
from pathlib import Path
import sys,itertools,hashlib,struct,json,tempfile
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from tasks import reader,physical,FIELDS,CLOCK,native,check,Session,np
from consume import START,Emitter,digest

TERMS=(('加','plus','add','增加'),('乘以','mul','乘','times'),('上限','min','atmost','取小'),
       ('下限','max','atleast','取大'),('减去','take','扣除','remove'),('差距','相差','distance','diff'))
def reference(i,a,b):
    return (a+b,a*b,min(a,b),max(a,b),max(0,a-b),abs(a-b))[i]

def legacy(folder):
    # Check the old full-page pin and a deliberately masked view with the original reader.
    sys.path[:0]=[str(D.parent/'quantity_binding')]
    from observe import Read
    import grid_model
    (m,b,q,inv,c),_=grid_model.load()
    previous=b[37].copy().ravel()
    r=Read(b,'primary',previous)
    tests=[]
    for i,pin in enumerate(FIELDS['versions'],5):
        page=physical(folder/(str(i)+'.f32'),37,pin)
        v=np.frombuffer(page,'u1').copy()
        try:Read(b,'primary',v)
        except ValueError as exc:check(str(exc)=='binding version','identity')
        else:raise ValueError('old reader accepted overlay')
        v[START*8:]=0
        check(np.array_equal(v,previous),'restore')
        rr=Read(b,'primary',v)
        check(r.digest==rr.digest and np.array_equal(r.weights,rr.weights),'legacy')
        opts=' '.join(r.classes)
        selections=[{k:True for k in sub} for d in range(3) for sub in itertools.combinations(r.features,d)]
        check(all(r.choice(opts,t)==rr.choice(opts,t) for t in selections),'choices')
        tests.append(dict(version=i,legacy_raw_refused=True,masked=r.digest,choices=len(selections)))
    return tests

def suite(q,v):
    answers=hashlib.sha256()
    count=0
    programs=0
    for length in (1,2,3):
        for sequence in itertools.product(range(v),repeat=length):
            programs+=1
            for j in range(256):
                result=j
                line=str(j)
                for offset,i in enumerate(sequence):
                    w=(113*j+67*i+31*offset)%256
                    line+=' | '+TERMS[i][(j+offset)%4]+' '+str(w)
                    result=reference(i,result,w)
                got=q.answer(line)
                check(got==result,'task')
                answers.update(struct.pack('<Q',got))
                count+=1
    return dict(count=count,compositions=programs,answers=answers.hexdigest())

def failures(r,q,v):
    cases=['','1','-1 | plus 2','256 | min 1','8 | max 999','1 | multiply 2','5 | + 1',
           '12 | plus 4.9','2 | mul 2 | mul 2 | mul 2 | mul 2','5 | ADD 1 |',
           '3 | 乘以 １','6 | add 7 | 乘以','7 | a 8','x | take 5','3 | add 1 end']
    if v==5:cases+=['3 | diff 4']
    for s in cases:
        try:q.answer(s)
        except ValueError:pass
        else:raise ValueError('accepted invalid query')
    # Corrupt a single score column in the disposable table and demand an actual refusal.
    orig=r.W[:,0].copy()
    r.W[:,0]=0
    try:r.generate('add')
    except ValueError as e:check(str(e)=='tie','abstain')
    else:raise ValueError('no rejection')
    r.W[:,0]=orig
    return len(cases)

def run(work,folder,full=False):
    check(not {'vocabulary','edit','parameter_field'}&sys.modules.keys(),'author imports')
    out=[]
    last=None
    for v in (5,6,5):
        src=reader(folder,v,full and v==6)
        with tempfile.TemporaryDirectory() as h:
            functions,proof=native(work,Path(h),src)
            client=Session(src,functions)
            for i,f in functions.items():
                for a in range(256):
                    for b in range(256):check(f(a,b)==reference(i,a,b),'primitive')
            control=suite(client,5)
            if last is None:last=control
            check(control==last,'protected compositions')
            mixed=suite(client,v) if v==6 else control
            invalid=failures(src,client,v)
            check(client.answer('8 | 增加 2 | 乘以 5 | 上限 43')==43,'demo')
            out.append(dict(version=v,proof=proof,pairs=len(proof)*65536,aliases=len(client.route),control=control,
                            all=mixed,rejected=invalid,forced_tie_rejected=True))
    check(out[0]==out[2] and out[0]['proof']=={k:out[1]['proof'][k] for k in range(5)},'rollback')
    return dict(steps=out,provenance='sequential' if full else 'projection',legacy=legacy(folder))

if __name__=='__main__':
    check(len(sys.argv) in (3,4),'arguments')
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),len(sys.argv)>3),sort_keys=True,indent=1))
