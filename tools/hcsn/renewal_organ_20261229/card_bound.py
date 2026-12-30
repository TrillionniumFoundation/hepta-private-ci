"""Local-only acceptance test on the unmodified card_v2 arithmetic and grammar."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sqlite3
import string
import sys


def check(ok,why):
    if not ok:
        raise ValueError(why)


def choices(state):
    if state==0:
        yield from ((0,i) for i in (string.ascii_letters+string.digits+" ").encode())
        yield (3,0xe4)
        yield from ((2,i) for i in range(0xe5,0xea))
    elif state in (2,3):
        yield from ((1,i) for i in range(0xb8 if state==3 else 0x80,0xc0))
    elif state==1:
        yield from ((0,i) for i in range(0x80,0xc0))


def coverage():
    # At each bit alignment, preserve one representative per 10-bit prefix and UTF-8 state.
    found={}
    for j in range(6,14):
        k,o=divmod(5*j-12,8)
        n=(o+17)//8
        tail={0:b"",1:b"\x80",2:b"\x80\x80",3:b"\xb8\x80"}
        pre={0:b"",1:b"\xe4\xb8",2:b"\xe5",3:b"\xe4"}
        ix={(s,0):p.rjust(k,b"A") for s,p in pre.items()}
        for b in range(n):
            nxt={}
            for (s,key),prefix in ix.items():
                for state,code in choices(s):
                    lo=max(o-8*b,0)
                    hi=min(o+10-8*b,8)
                    bits=hi-lo
                    ident=(key<<bits)|((code>>(8-hi))&((1<<bits)-1))
                    nxt.setdefault((state,ident),prefix+bytes([code]))
            ix=nxt
        for (state,t),v in ix.items():
            pay=(v+tail[state]).ljust(14,b"A")
            check(len(pay)==14 and pay.decode().strip()==pay.decode() and
                  pay.decode().isprintable(),"literal witness")
            found.setdefault(t,(j,pay))
    check(set(found)==set(range(1,1023)),"10-bit support")
    for target,(j,pay) in found.items():
        digits=f.frame(0,(1,0,pay))
        check(32*digits[j]+digits[j+1]==target,"actual frame alignment")
    return sorted(set(v for _,v in found.values()))


def command(key,pay):
    body=pay.decode()
    cn=int(not key.isascii())
    text=key+("「"+body+"」" if cn else ' "'+body+'"')
    return text,(reg.EXPECTED[key],cn,pay)


def summarize(rows):
    digits=set(); transitions=set(); labels=set(); lengths=set()
    for slot,words in enumerate(rows):
        op,cn,p=f.unframe(slot%2,words)
        bits="".join(format(x,"05b") for x in words)
        header=format(10+slot%2,"04b")+format(op,"03b")+str(cn)+format(len(p),"04b")
        content="".join(format(x,"08b") for x in p.ljust(14,b"\0"))
        check(len(bits)==140 and bits[:124]==header+content,"header or data")
        labels.add((op,cn)); lengths.add(len(p))
        for j,x in enumerate(words):
            if j*5<12:
                continue
            if j*5+5<=12+8*len(p):
                digits.add(x)
            if j*5+10<=12+8*len(p):
                transitions.add((x,words[j+1]))
    check((0,0) not in transitions and (31,31) not in transitions,"structural zeros")
    return dict(records=len(rows),used_symbols=len(digits),adjacent_pairs=len(transitions),
                operation_languages=len(labels),lengths=sorted(lengths))


def regression(source):
    # A passive tap copies the submitted numeric rows. All original checks remain enabled.
    captured=[]
    propagate=run.propagate
    def tap(p,engine,rows,execute):
        captured.extend(rows)
        return propagate(p,engine,rows,execute)
    try:
        run.propagate=tap
        actual=run.fixture("local",False)
    finally:
        run.propagate=propagate
    ref=json.loads((source/"results/card_comparison.json").read_text())["results"]["control"]
    check(actual==dict(ref,qt_reopened=0),"legacy arithmetic or local counts")
    with TemporaryDirectory() as folder:
        export=Path(folder)/"generations.json"
        reg.research(export)
        check(export.read_bytes()==(source/"weights/card_generations.json").read_bytes(),"legacy lineage")
    return dict(original_control_except_qt=True,original_generations_byte_exact=True,
                original_trajectory=actual["trajectory"],original_symbols=actual["latent_symbols"],
                coverage=summarize(captured))


def lexical_limits(eng,field):
    rows=[]; truth=[]
    for key in f.KEYS:
        for n in range(1,15):
            p=("汉"*(n//3)+"x"*(n%3)).encode()
            text,rec=command(key,p)
            check(len(p)==n and f.parse(eng,field,text)==rec,"UTF-8 lengths")
            for slot in range(2):
                digits=f.frame(slot,rec)
                check(f.unframe(slot,digits)==rec,"frame")
                rows.append(digits); truth.append(rec)
    for start in range(0,len(rows),256):
        block=rows[start:start+256]
        result=store.validate(sql.run_local(store.packet(block)),block)
        check(result==truth[start:start+256],"SQL lengths")
    unique={tuple(f.frame(0,command(k,b"A")[1])) for k in f.KEYS}
    check(len(unique)==14,"aliases")
    invalid=['play music ""','play music "a12345678912345"','播放音乐「汉汉汉汉汉」',
             'play music " A"','play music "A "','play music "A\tB"',
             '播放音乐「㐀」','PLAY MUSIC "A"','play music "A" cancel','播放音乐「A」「B」']
    for text in invalid:
        try:
            f.parse(eng,field,text)
        except ValueError:
            continue
        raise ValueError("invalid syntax")
    check(f.parse(eng,field,'play music "A  B"')==(4,0,b"A  B"),"internal spaces")
    return dict(prefixes=len(f.KEYS),literal_bytes=14,slots=2,all_rows=len(rows),
                same_literal_distinct_frames=len(unique),syntax_rejected=len(invalid))


def run_bound(eng,field):
    # Every witness is carried all the way through the original delivery code.
    payloads=coverage()
    cases=[command(f.KEYS[(13*i+i//28)%28],pay) for i,pay in enumerate(payloads)]
    count=len(cases)
    for n in range(1,15):
        p=("汉"*(n//3)+"z"*(n%3)).encode()
        cases.extend(command(f.KEYS[2*(n-1)+slot],p) for slot in range(2))
    records=[]; batches=[]
    for start in range(0,len(cases),256):
        block=cases[start:start+256]
        out,log=run.deliver(eng,field,[t for t,_ in block],"local",False)
        check(out==[r for _,r in block],"end-to-end mismatch")
        records.extend(f.frame(i%2,r) for i,r in enumerate(out))
        batches.append(log)
    summary=summarize(records[:count])
    check(summary["adjacent_pairs"]==1022 and summary["used_symbols"]==32,"end to end")
    return dict(witnesses=summary,all=summarize(records),batches=batches,
                sums={k:sum(r[k] for r in batches) for k in
                      ("comparisons","symbols","resumed","sql_reopened")})


def sql_windows():
    # Independently compare every 15-bit input and every alignment against bit strings.
    with closing(sqlite3.connect(":memory:")) as db:
        sqltext="""WITH RECURSIVE u(v) AS (SELECT 0 UNION ALL SELECT v+1 FROM u WHERE v<31),
        s(offset) AS (VALUES(0),(1),(2),(3),(4))
        SELECT a.v,b.v,c.v,offset,((a.v*1024+b.v*32+c.v)>>(7-offset))&255
        FROM u a,u b,u c,s"""
        n=0
        for a,b,c,off,out in db.execute(sqltext):
            bits=format(a,"05b")+format(b,"05b")+format(c,"05b")
            check(type(out)==int and int(bits[off:off+8],2)==out,"SQL unpack")
            n+=1
    check(n==5*32**3,"windows")
    return n


def main():
    global run,f,store,reg,sql
    p=argparse.ArgumentParser()
    p.add_argument("package",type=Path)
    p.add_argument("source",type=Path)
    p.add_argument("--native",type=Path)
    args=p.parse_args()
    root=args.package.resolve()
    sys.path.insert(0,str(root))
    import card_run as run,card_field as f,card_store as store,card_registry as reg,edge_sql as sql
    run.demo.verify()
    names=("card_run.py","card_store.py","card_field.py","card_registry.py")
    check(all((root/k).read_bytes()==(args.source/k).read_bytes() for k in names),"source mismatch")
    output=dict(manifest=sha256((root/"SHA256SUMS").read_bytes()).hexdigest(),
                sql_windows=sql_windows(),legacy=regression(args.source))
    eng=f.h.CarryNative(args.native) if args.native else f.h.CarryAssembly()
    _,field,info=run.lab(eng)
    check(info["candidate"]==f.digest(field),"field")
    output.update(backend=eng.backend,field=f.digest(field),lengths=lexical_limits(eng,field),
                  numeric=run_bound(eng,field),additional_calls=eng.calls,services=0,devices=0)
    print(json.dumps(output,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
