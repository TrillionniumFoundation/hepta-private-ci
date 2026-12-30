"""Synthetic no-label equivalence probes for HCSN gate portability."""
from gate_export import *
from collections import Counter
import subprocess,tempfile,time
import process_guarded as g
def fixtures():
    for noun in ['umbrella','briefcase','pencil','ticket stub']:
        x=noun.capitalize()
        for a,b in [('locker','office'),('shed','greenhouse'),('red basket','blue chest')]:
            start=f'The {x} is in the {a}.'
            filler='A chime rings.'
            for tail in [[],[filler],[filler,filler],[filler]*3,[f'It moved into the {b}.'],
                         [f'The {noun} stays.'],[f'The {noun} disappears.',filler],
                         [f'The {x} moved from the {a} into the {b}.'],[f'It remains in the {a}.',filler],
                         [f'The {noun} turns into a toy.'],[f'It moved to the {b}.',filler]]:
                yield noun,[start,*tail]
    yield 'coin;token',['The tokens are on a mat.','They move into the pouch.','The noisy river flows.']
    yield 'map',['A map is on a table.','The desk moves.','A map stays.']
    yield 'pen',['A bell rings.']
    yield 'paper',['A box opens.','Someone notices the paper.','The paper is in a small desk drawer.']
    yield 'ball',['The ball moves to the floor, then it falls into a tray.']
    yield 'keys',['A key appears.','A key rests on the shelf.','It disappears.']
def serialize(cases):
    return ''.join('|'.join([n,*s])+'\n'for n,s in cases).encode()
def reference():
    parent,p,e,vals,meta=export()
    original=Tracker(p,e,variant(parent,24),False,True)
    raw=Tracker(p,e,variant(parent,63),False,True)
    old=Gate(parent,p,e,[score(COEFS,k)for k in range(4096)],False)
    new=Gate(parent,p,e,vals,False)
    v,_=local(parent,p,e)
    cases=list(fixtures());b=serialize(cases)
    data=create(P/'paragraphs.txt',b)
    traces=[[],[]];views=[[],[]];seen=Counter();diff=Counter()
    for n,s in cases:
        x=original.track(s,n);y=raw.track(s,n)
        keys=list(bits(p.extract(tuple(s),n),y,False))
        for a,answers in enumerate([old.track(s,n),new.track(s,n)]):
            for j,(k,u,z,r)in enumerate(zip(keys,x,y,answers,strict=True)):
                left=score(COEFS,k);right=score(v,k);which=score(g.GUARD,k)+BIAS
                got=z if (right if a and which>0 else left)>0 else u
                guard(got==r)
                if not a:seen[k]+=1
                if a and got!=(z if left>0 else u):diff[k]+=1
                traces[a].append(f'{k}|{left}|{right}|{which}|{u}|{z}|{r}\n')
                views[a].append(r+'\n')
    guard(set(diff)==set(TARGETS))
    d=meta['certificate']['checks'][0]['decision']
    expected=[]
    for j in range(2):
        expected.append(','.join(map(str,[len(cases),len(traces[j]),data['sha256'],d,sha(''.join(traces[j]).encode()),sha(''.join(views[j]).encode())])))
    return dict(input=data,packet_rows=len(cases),trace_rows=len(traces[0]),unique_addresses=len(seen),
                diffs=dict(diff),binary=meta['material']['sha256'],expected=expected,edges=sum(len(s)for n,s in cases))
def pc():
    r=reference()
    dump(P/'gate_reference.json',r)
    times=[]
    with tempfile.TemporaryDirectory(dir=P) as tmp:
        t=Path(tmp)
        subprocess.run(['javac','--release','8','-d',tmp,'ProcessField.java','GateHost.java'],check=True)
        def call(op,input='paragraphs.txt',w='process_gates.bin'):
            start=time.monotonic_ns()
            x=subprocess.check_output(['java','-cp',tmp,'org.hepta.gate.GateHost',w,input,tmp,op],timeout=25).decode().strip()
            times.append((time.monotonic_ns()-start)//1000)
            return x
        def expected(i):return str(i)+','+r['expected'][i%2]
        guard(call('select')=='REJECTED' and not (t/'receipt').exists())
        guard(call('init')==expected(0))
        a=(t/'receipt').read_bytes()
        guard(call('init')=='REJECTED'and call('undo')=='REJECTED')
        fork=t/'variant';fork.write_bytes((P/'paragraphs.txt').read_bytes()+b'pen|The pen rests.\n')
        guard(call('select',fork)=='REJECTED')
        bad=t/'bad';bad.write_bytes((P/'process_gates.bin').read_bytes()[:-1])
        guard(call('select',w=bad)=='REJECTED'and (t/'receipt').read_bytes()==a)
        guard(call('select')==expected(1))
        guard(call('select')=='REJECTED'and call('retain')==expected(1))
        guard(call('undo')==expected(2))
        guard(call('retain')=='REJECTED'and call('select')=='REJECTED'and call('reopen')==expected(2))
        (t/'receipt').write_bytes(b'!')
        guard(call('reopen')=='REJECTED'and call('init')=='REJECTED')
    return dict(valid=5,negative=len(times)-5,jvm_processes=len(times),calls_us=times,reference=r)
if __name__=='__main__':
    z=pc()
    print(dump(P/'gate_pc.json',z))
    print(z)
