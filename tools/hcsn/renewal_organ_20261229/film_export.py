"""Compile a numeric movie-graph and edit bank for a separate consumer.
No reference answers or expected predictions enter the binary.
"""
from pathlib import Path
import sys,struct,json,time,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_adapt import base,keys,mm,check,BODY
from film_graph import P,EDGE,key,number
from mq_facts import digest
PINS=['e62340b87843316f97f01542836654ab642968450c54db41820f084d14bf7c77',
      '00c472ae88113ddf9d395c0a9e4e58e2755806d8415ed97aa4c0ff97be27abfd']
def slot(bank,i,r):
    page,j=mm.address((key(i),r))
    a,b=bank.lookup(page)[2*j:2*j+2]
    hi,lo=(v*mm.Q//mm.S for v in (a,b))
    n=hi*mm.Q+lo
    check(mm.pack(n)==(a,b),'packing')
    return n
def compile_inputs(d,edited,out):
    before=time.monotonic()
    check(base.body()[0]==BODY,'parent')
    out.mkdir(mode=0o700)
    states=[]
    for tag,pin in zip(('state1.json','state4.json'),PINS):
        p=edited/tag
        check(base.file(p)==pin,'weights')
        states.append(json.loads(p.read_bytes()))
    engine=mm.CarryNative()
    g=base.Cinema(base.read(d,'kb.txt'),engine)
    model=base.Roles(base.read(d,'vanilla_train_templates.txt'),
        (base.HERE/'film_routes.txt').read_text(),base.HERE/'weights'/'mq_synapse.json')
    paths=states[1]['paths']
    codes={x:i for i,x in enumerate(paths)}
    check(paths==states[0]['paths'] and paths==[None]+sorted(set(model.exact.values())),'codes')
    check(states[1]['keys'][:len(states[0]['keys'])]==states[0]['keys'],'address inheritance')
    mapping={(i,tuple(q)):j for (i,q),j in states[1]['keys']}
    count=0
    with (out/'inputs.bin').open('xb') as f:
        def put(s,*a):f.write(struct.pack('>'+s,*a))
        put('5I',0x48434338,len(g.words)-1,g.info['ranges'],g.end-1,len(paths)-1)
        for s in paths[1:]:
            put('B',len(s))
            f.write(s.encode('ascii'))
        for idx in sorted(g.domain):
            for r in sorted(g.domain[idx]):
                a,n=divmod(slot(g.bank,idx,P[r]),mm.Q)
                check(a and n and a+n<=g.end,'range')
                put('iBii',idx,ord(r),a,n)
        for j in range(1,g.end):put('I',slot(g.bank,j,EDGE))
        put('I',len(mapping))
        for obj in states:
            bank=mm.Parent({},engine)
            bank.pages={(p,v):tuple(t) for p,v,t in obj['pages']}
            active=0
            for (level,value),j in mapping.items():
                n=slot(bank,j,'P'+str(101+level))
                check(n<len(paths),'route')
                active+=bool(n)
                put('B',n)
            check(active in (3494,3672),'active')
        q=base.read(d,'blind_questions.jsonl')
        put('I',len(q))
        for row in q:
            subj,form=base.project(json.loads(row))
            idx=g.code.get(subj,0)
            code=model.parse(form,g.domain[idx])['pulse'] if idx else None
            addresses=[0,0,0]
            if idx and form not in model.exact:
                for level,seq in keys(form):
                    if level==2 and not any(x in 'ADWGYLTRV' for x in seq):continue
                    addresses[level]=mapping.get((level,seq),0)
            put('iB3H',idx,codes[code],*addresses)
            count+=1
    check(count==78186,'size')
    binary=out/'inputs.bin'
    return dict(bytes=binary.stat().st_size,identity=base.file(binary),graph=g.info,body=BODY,
        n=count,inputs=base.PINS,checkpoints=PINS,program=base.file(Path(__file__)),
        seconds=time.monotonic()-before)
if __name__=='__main__':print(json.dumps(compile_inputs(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
