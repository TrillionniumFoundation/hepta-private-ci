"""Exhaust all 16-bit messages on native HIA, then compare all valid scores to pinned CellHeadV1."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import core as c
from ..student_teacher_evidence import rust as rust
from prefix import Q,root

check,m=c.check,c.m
BATCH=8192
VECTOR=Q//4
ROWS=[[4,0,4,4,4,0],[4,4,4,4,4,0]]
FILES=("PLAN.md","__init__.py","rank.hepta","core.py","test_core.py","verify.py","test_verify.py",
       "../student_teacher_jointhead/minimum.py","../student_teacher_jointhead/minimum.json",
       "../student_teacher_objective/ranker.py","../student_teacher_evidence/engine.py",
       "../student_teacher_evidence/rust.py","../student_teacher_sharing/native.py",
       "../student_teacher_sharing/selection.json","../../prefix.py")


def identity():
    return {name:sha256((c.HERE/name).read_bytes()).hexdigest() for name in FILES}


def enumerate_words():
    accepted={}
    rejected=[]
    for k in range(65536):
        message=k.to_bytes(2,"little")
        fields=c.unpack(message)
        if fields is None:
            rejected.append(message)
        else:
            check(c.packet(*fields)==message)
            accepted[message]=c.reference(message)
    check(len(accepted)==4*sum(16**n for n in (1,2,3)))
    return accepted,rejected


def direct(kernel,data):
    result={}
    kernel.calls=kernel.ticks=0
    for frame in data:
        code,answer=kernel.direct(frame,8)
        check(code==0)
        result[frame]=answer
    check(kernel.calls==len(data))
    return result


def via_hia(kernel,accepted,rejected):
    bad=c.negative(kernel)
    start=rust.now()
    for message in rejected:
        check(kernel.direct(message,8)[0]==101)
    invalid=rust.timing(start)
    clock={}
    for tag,words in (("forward",list(accepted)),("reverse",list(reversed(accepted)))):
        start=rust.now()
        values=direct(kernel,words)
        clock[tag]=dict(**rust.timing(start),native_calls_ns=kernel.ticks)
        check(values==accepted)
        start=rust.now()
        ref={word:c.reference(word) for word in words}
        clock[tag+"_python"]=rust.timing(start)
        check(ref==values)
    result=dict(profile=kernel.info,invalid=len(rejected),edge_reject=bad,edge_accept=1,
                each_order=dict(calls=len(accepted),input_bytes=len(accepted)*2,output_bytes=len(accepted)*8))
    return result,dict(**clock,bad_words=invalid)


def rows(frames):
    """Include only active groups. Use the same columns for both weight vectors."""
    for frame in frames:
        many,scope,v=c.unpack(frame)
        for index,group in enumerate(c.GROUPS):
            if max(group)<len(v):
                values=c.features(many,v,group)
                yield frame,index,int(scope),[z*VECTOR for z in values]


def via_rust(binary,expected,full=True):
    sha=sha256(binary.read_bytes()).hexdigest()
    check(sha==c.e.sharing()["rust_binary"] and Q==2**24)
    for i,mode in enumerate(m.MODES):
        w=m.minimal(mode)
        check(ROWS[i]==[4*w[j] for j in c.INDEX]+[0])
        check(not any(v for j,v in enumerate(w) if j not in c.INDEX))
    encoder=root(["sparse-set-choice-v1",c.INDEX,VECTOR])
    start=rust.now()
    inputs=outputs=calls=observed=0
    heads=set()
    table={word:[0]*7 for word in expected}
    def dispatch(batch):
        check(0<len(batch)<=BATCH)
        data=dict(rows=ROWS,encoder=encoder,features=[item[3] for item in batch])
        reply,sent,received=rust.call(binary,data)
        heads.add(reply["head"])
        for (word,index,scope,v),logits in zip(batch,reply["logits"],strict=True):
            check(len(logits)==2 and all(type(h)==int for h in logits))
            check(logits==[sum(x*w for x,w in zip(v,row[:-1],strict=True))//Q for row in ROWS])
            table[word][index]=logits[scope]
        return sent,received
    queue=[]
    for record in rows(expected):
        queue.append(record)
        observed+=1
        if len(queue)==BATCH:
            tx,rx=dispatch(queue)
            inputs+=tx
            outputs+=rx
            calls+=1
            queue=[]
    if queue:
        tx,rx=dispatch(queue)
        inputs+=tx
        outputs+=rx
        calls+=1
    answers={word:c.reply(vals) for word,vals in table.items()}
    check(answers==expected and len(heads)==1)
    if full:
        check(observed==4*sum(16**n*(2**n-1) for n in (1,2,3)))
    check(sha==sha256(binary.read_bytes()).hexdigest())
    return dict(binary=sha,head=heads.pop(),encoder=encoder,weights=ROWS,vector_unit=VECTOR,batch=BATCH,
                calls=calls,candidates=observed,logits=observed*2,input_bytes=inputs,
                output_bytes=outputs),rust.timing(start)


def compare(case,word,answer):
    weights=m.minimal(case.mode)
    many,scope,rows=c.unpack(word)
    check(scope==(case.mode=="scope"))
    chosen,top,_=c.r.rank(case.state,weights)
    check(c.GROUPS[answer[0]]==chosen and top==answer[answer[0]+1])
    for group,x in zip(case.groups,case.features,strict=True):
        check(tuple(x[i] for i in c.INDEX)==c.features(many,rows,group))
        check(c.r.dot(x,weights)==answer[c.GROUPS.index(group)+1])
    return case.counts[case.groups.index(chosen)]


def public(repo,expected):
    env=m.lines.u.environment(repo)
    result={}
    locked=json.loads((m.HERE/"minimum.json").read_bytes())
    for name,literal in (("canonical",False),("literal",True)):
        cases=m.examples(env,literal)
        totals=Counter()
        words=set()
        outputs=[]
        for item in cases:
            frame=c.encode(item.state,item.mode)
            answer=expected[frame]
            totals[item.label()]+=compare(item,frame,answer)
            words.add(frame)
            outputs.append((frame.hex(),answer.hex()))
        caps=m.limits(cases,literal)
        if literal:
            for mode in m.MODES:
                data=locked["solutions"][mode]["literal"]["hits"]
                check(all(totals[k]==v for k,v in data.items()))
        else:
            check(dict(totals)==locked["joint"]==caps)
        result[name]=dict(states=len(cases),words=len(words),outputs=root(outputs),hits=dict(totals),caps=caps)
    return result


def run(chain,hepta,compiler,binary,repo):
    start=rust.now()
    files=identity()
    stamp=rust.now()
    expected,bad=enumerate_words()
    timing=dict(reference=rust.timing(stamp))
    stamp=rust.now()
    with c.compile_hia(chain,hepta,compiler) as kernel:
        timing["build"]=rust.timing(stamp)
        native,timing["hia"]=via_hia(kernel,expected,bad)
    cell,timing["cell"]=via_rust(binary,expected)
    stamp=rust.now()
    audit=public(repo,expected)
    timing["laws"]=rust.timing(stamp)
    check(files==identity())
    result=dict(files=files,hia=native,cell=cell,public=audit,
                accepted=sha256(b"".join(x+y for x,y in expected.items())).hexdigest(),
                rejected=sha256(b"".join(bad)).hexdigest())
    timing["total"]=rust.timing(start)
    return result,timing


if __name__=="__main__":
    check(len(sys.argv)==7)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
