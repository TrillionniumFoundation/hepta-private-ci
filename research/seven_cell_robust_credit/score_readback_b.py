"""Kill the B scoring process immediately after its durable commit, then query in new processes."""
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from cache_tasks import PRICE,encoded,require
from fremont_live import check
from meter_reader import active,client
from score_readback import Scoped,initialise,parse,readback,readonly
from settle_group import transaction
from settle_journal import prepare
from settle_payer import initialise as payer
from settle_store import connect,READ,token,WORD


def setup(source,root,epoch):
    info = check(source,"B")
    pin = info["pins"]["B"]
    root.mkdir(mode=0o700)
    folder = root/"B"
    folder.mkdir()
    for name in ("questions","current"):
        shutil.copyfile(source/"B"/name,folder/name)
    (folder/"physical").touch(exist_ok=False)
    (root/"assignment").write_bytes(encoded(info))
    with closing(connect(folder/"ledger")) as db,transaction(db):
        db.execute("CREATE TABLE identity (pin TEXT NOT NULL)")
        db.execute("INSERT INTO identity VALUES (?)",(pin,))
        db.execute("CREATE TABLE settlement (position INTEGER PRIMARY KEY, action TEXT NOT NULL,"
                   "hit INTEGER,paid INTEGER,loss INTEGER,"
                   "CHECK((hit IS NULL AND paid IS NULL AND loss IS NULL) OR "
                   "(hit IS NOT NULL AND paid IS NOT NULL AND loss IS NOT NULL AND "
                   "hit IN (0,1) AND paid IN (0,1) AND loss>=0)))")
    payer(folder,pin)
    prepare(folder,pin)
    initialise(folder,pin,epoch)
    return folder,pin,info


def worker(op,root,epoch,packet,endpoint,stop):
    info = json.loads((root/"assignment").read_bytes())
    folder,pin = root/"B",info["pins"]["B"]
    mode,ids = info["mode"],info["ids"]
    if op=="read":
        require(not endpoint and not stop,"read only")
        return readback(folder,pin,epoch,mode,ids,packet)
    require(op=="start" and endpoint and stop in ("committed","visible","intent","ready"),"entry")
    reader = client(endpoint,pin,[])
    with closing(Scoped(folder,pin,reader,epoch,mode,ids,packet)) as scorer:
        scorer.settle(scorer.slot,scorer.actions,stop)
    raise ValueError("expected process exit at commit boundary")


def call(op,root,epoch,packet,address="",stop="",code=0):
    data = subprocess.run([sys.executable,"-B","-S",__file__,"worker",op,root,epoch,address,stop],
                          input=encoded(packet),stdout=subprocess.PIPE,timeout=95,check=False)
    require(data.returncode==code,"wrong stop "+str(data.returncode))
    if code:
        require(not data.stdout,"premature reply")
        return None
    return json.loads(data.stdout)


def digest(folder):
    return {k:token((folder/k).read_bytes()) for k in
            ("ledger","debits","debits-wal","physical") if (folder/k).is_file()}


def reject(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return 1
    raise ValueError("readback must not accept")


def negative(folder,pin,epoch,info,packet):
    mode,ids = info["mode"],info["ids"]
    slot,actions,stamp = parse(packet,epoch,mode,ids)
    alternative = token(encoded(stamp))
    distinct = json.loads(encoded(packet))
    distinct[1][4:] = [alternative,token(encoded([mode,slot,actions,alternative]))]
    require(parse(distinct,epoch,mode,ids)==(slot,actions,alternative),"same actions")
    tests = reject(readback,folder,pin,epoch,mode,ids,distinct)
    other = token(encoded(epoch))
    tests += reject(readback,folder,pin,other,mode,ids,[other,packet[1]])
    tests += reject(readback,folder,pin,epoch,mode+"x",ids,packet)
    tests += reject(readback,folder,other,epoch,mode,ids,packet)
    with TemporaryDirectory() as tmp:
        clone = Path(tmp)/"B"
        clone.mkdir()
        for k in ("questions","ledger"):
            shutil.copyfile(folder/k,clone/k)
        with closing(connect(clone/"ledger")) as db,transaction(db):
            require(db.execute("UPDATE settlement SET hit=1-hit WHERE position=?",
                               (slot*10,)).rowcount==1,"change")
        tests += reject(readback,clone,pin,epoch,mode,ids,packet)
    return tests


def debit(folder,pin,year):
    with readonly(folder/"ledger") as db:
        rows = db.execute("SELECT position,action FROM settlement WHERE paid=1 ORDER BY position").fetchall()
        require(db.execute("SELECT COUNT(*),COUNT(hit) FROM settlement").fetchone()==(80,80),"visible")
        require(db.execute("SELECT COUNT(*) FROM binding").fetchone()==(8,),"bindings")
    with readonly(folder/"debits") as db:
        paid = db.execute("SELECT position,action,value,price,replies FROM response ORDER BY position").fetchall()
        require(not db.execute("SELECT * FROM permission").fetchall(),"unresolved")
        require(db.execute("SELECT pin FROM origin").fetchall()==[(pin,)],"origin")
    require([(i,a) for i,a,*_ in paid]==rows and all(p==PRICE and n==1 for _,_,_,p,n in paid),"paid once")
    require((folder/"physical").read_bytes()==b"".join(READ.pack(i,y) for i,a,y,p,n in paid),"physical")
    questions = json.loads((folder/"questions").read_bytes())[2]
    for i,action,y,_,_ in paid:
        label,err,x,h = questions[i]
        require(action==label+"read" and token(WORD.pack(y))==h and abs(x-y)==err,"value")
    require(int((folder/"invocations").read_text())==len(paid),"owner")
    events = json.loads((folder/"payments_ns").read_bytes())
    require(len(events)*5==len(rows),"payments")
    require([e["panel"] for e in events]==[i//10 for i,_ in rows[::5]],"indices")
    return dict(year=year,reads=len(rows),batches=len(events),slots=8,committed=8,
                cold=16,checks=48,ledger=digest(folder))


def trial(archive,dest,epoch,packets):
    require(len(packets)==96,"calendar")
    dest.mkdir(mode=0o700)
    interruptions = []
    for year in range(2013,2025):
        source = archive/("fremont"+str(year))
        for packet in packets[8*(year-2013):8*(year-2012)]:
            slot = packet[1][2]
            paid = "1" in packet[1][3]
            if any(item[1]==paid for item in interruptions):
                continue
            stop,code = ("intent",92) if paid else ("ready",114)
            root = dest/("boundary"+str(year)+"-"+str(slot))
            folder,pin,info = setup(source,root,epoch)
            for earlier in packets[8*(year-2013):8*(year-2013)+slot]:
                require("1" not in earlier[1][3],"prefix must be all abstentions")
                call("start",root,epoch,earlier,"no-socket","visible",115)
            # No owner is listening. No operation can charge at these two boundaries.
            call("start",root,epoch,packet,"no-socket",stop,code)
            with closing(connect(folder/"ledger")) as db:
                counts = db.execute("SELECT COUNT(*),COUNT(hit) FROM settlement").fetchone()
                bound = db.execute("SELECT COUNT(*) FROM binding").fetchone()[0]
            require(counts==(10*(slot+int(paid)),10*slot) and bound==slot+int(paid),"precommit")
            require((folder/"physical").stat().st_size==0,"no prior effect")
            reject(readback,folder,pin,epoch,info["mode"],info["ids"],packet)
            interruptions.append([year,paid,stop,code,bound,slot])
    require(len(interruptions)==2,"both prefix tests")
    replies,years = [],[]
    for year in range(2013,2025):
        name = "fremont"+str(year)
        root = dest/name
        folder,pin,info = setup(archive/name,root,epoch)
        n = 0
        with TemporaryDirectory(dir="/tmp",prefix="score-") as temp:
            with active(folder,pin,str(Path(temp)/"owner")) as address:
                for slot in range(8):
                    packet = packets[len(replies)]
                    require(packet[1][1:3]==[name,slot],"order")
                    n += reject(readback,folder,pin,epoch,name,info["ids"],packet)
                    stop,code = ("committed",96) if "1" in packet[1][3] else ("visible",115)
                    call("start",root,epoch,packet,address,stop,code)
                    before = digest(folder)
                    first = call("read",root,epoch,packet)
                    require(first==call("read",root,epoch,packet),"cold duplicate")
                    n += negative(folder,pin,epoch,info,packet)
                    require(before==digest(folder),"readback changed evidence")
                    replies.append(first)
        require(n==48,"counterexamples")
        years.append(debit(folder,pin,year))
        print(year,len(replies),years[-1]["reads"],file=sys.stderr,flush=True)
    require(sum(x["reads"] for x in years)==195,"paid total")
    return dict(requests=token(encoded(packets)),answers=token(encoded(replies)),
                interruptions=interruptions,years=years,replies=replies)


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="worker":
        _,_,op,root,epoch,address,stop = sys.argv
        value = worker(op,Path(root),epoch,json.load(sys.stdin),address,stop)
    else:
        _,source,dest,epoch,requests = sys.argv
        value = trial(Path(source),Path(dest),epoch,json.loads(Path(requests).read_bytes()))
    sys.stdout.buffer.write(encoded(value))
