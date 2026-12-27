"""One native endpoint observes a single vocabulary view, with four independent Cell logs."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from four_build import VOCAB
from native_life import Q,Z,as_counts,child,exact,need,packet,stats

VIEWS = range(4)
MODES = ("gold","script","single","free","once")
WINDOWS = ((0,16),(16,32),(32,48),(48,64),(64,142),(64,142),(64,142))


def digest(v):
    return sha256(packet(v)).hexdigest()


def validate(p):
    need(set(p)=={"profile","view","words","train"} and p["profile"]==VOCAB,"token profile")
    i = p["view"]
    need(type(i) is int and i in VIEWS,"view")
    width = 1+len(range(i,245,4))
    words = p["words"]
    need(len(words)==142 and all(type(v) is int and 0<v<2**width and v%2==1 for v in words),"views")
    need(p["train"] and set(p["train"])<=set(MODES),"conditions")
    for rows in p["train"].values():
        need(len(rows)==64,"train count")
        for s,q in rows:
            need(all(type(v) is int and 0<=v<16 and v.bit_count()<=2 for v in (s,q))
                 and (not s or not q or s==q),"admissions")


def eligible(words,pairs,tool,round_id):
    if round_id>=6:
        return []
    labels = [q if round_id==5 else s or q for s,q in pairs[:min(64,16*round_id)]]
    return [(words[i],(label>>tool)&1) for i,label in enumerate(labels) if label]


def one_window(binary,home,sess,inputs,previous,admissions):
    need(sess["n"]==len(inputs)>0,"nonempty")
    with child(binary,home,"cut",sess) as (send,read):
        send(inputs[0])
        tag,calls,reads,current = read()
        need((tag,calls,reads)==("pending",1,0) and
             (previous is None or previous==current),"head")
    answers = []
    scores = []
    with child(binary,home,"resume",sess) as (send,read):
        for x in inputs:
            send(x)
            label,score,source,checkpoint = read()
            w = sess["w"]
            expected = w[-1]+sum(c for j,c in enumerate(w[:-1]) if x>>j&1)
            need(expected==score and -Q<=score<=Q and label==int(score>0),"binary selection")
            answers.append([label,score,source,checkpoint])
            scores.append(score)
        need(read()==["resumed",len(inputs)-1,1,len(inputs)],"execution count")
    with child(binary,home,"inspect",sess) as (send,read):
        for row in answers:
            send(row)
        need(read()==["ready",len(inputs),current],"read before admission")
        # The terminal records are in the host. Only now expose counters to the Rust update port.
        retained = admissions()
        counts = as_counts(stats(retained))
        send(counts)
        generation,head,proposed,receipt = read()
        need(digest(counts)==receipt and proposed==exact(retained),"update")
        changed = proposed!=sess["w"]
        need(generation==sess["generation"]+int(changed) and (head!=current)==changed,"promotion")
    length = sum((home/k).stat().st_size for k in ("journal","witness","control"))
    summary = [generation,head,receipt,digest(answers),len(retained),length,int(changed)]
    return scores,proposed,summary


def cell(binary,base,p,mode,tool):
    w,g,prior = Z,1,"0"*64
    rounds,stream = [],[]
    old = None
    tag = f"books-{mode}-{p['view']}-{'ABCD'[tool]}"
    for step,(a,z) in enumerate(WINDOWS,1):
        session = dict(domain=tag,round=step,generation=g,prior=prior,w=w,n=z-a)
        with TemporaryDirectory(dir=base) as temp:
            def retained():
                return eligible(p["words"],p["train"][mode],tool,step)
            scores,w,meta = one_window(binary,Path(temp),session,p["words"][a:z],old,retained)
            g,old,prior = meta[:3]
            rounds.append(meta)
            stream.extend(scores)
    need(w==Z and not any(stream[-78:]),"complete erasure")
    return dict(tool=tool,panels=rounds,scores=b64encode(struct.pack("<298i",*stream)).decode())


def run(binary,packet_path,base):
    raw = packet_path.read_bytes()
    p = json.loads(raw)
    validate(p)
    exe = binary.resolve(strict=True)
    results = dict(view=p["view"],input=sha256(raw).hexdigest(),
                   executable=sha256(exe.read_bytes()).hexdigest(),panels={})
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in sorted(p["train"]):
            begin = clock()
            handles = [pool.submit(cell,exe,base,p,mode,j) for j in VIEWS]
            views = [handle.result() for handle in handles]
            results["panels"][mode] = dict(cells=views,ns=clock()-begin)
    return results


if __name__=="__main__":
    os.umask(0o077)
    exe,source,base,out = map(Path,sys.argv[1:])
    z = run(exe,source,base)
    b = packet(z)+b"\n"
    with out.open("xb") as dst:
        dst.write(b)
    print(len(b),sha256(b).hexdigest())
