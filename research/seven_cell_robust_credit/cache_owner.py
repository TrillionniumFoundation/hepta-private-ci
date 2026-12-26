"""Out-of-process assignment and scoring for the optional Agentd qualification."""
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
from struct import Struct
import sys
from tempfile import TemporaryFile

from cache_audit import FROZEN,baseline,check,draw,source

HERE = Path(__file__).resolve().parent
WORD = Struct(">I")
ACTIONS = ["abstain","read"]


def serve(server,groups,book,storage):
    tape = sha256()
    reads = [0,0,0]
    hits = [0,0,0]
    cost = [0,0,0]
    slots = []

    def exchange(line,make_answer):
        actual = stream.readline(512)
        check(actual==(line+"\n").encode())
        answer = make_answer()
        response = (json.dumps(answer,separators=(",",":"))+"\n").encode()
        tape.update(actual)
        tape.update(response)
        stream.write(response)
        stream.flush()
        return answer

    def score(row,position,stage,actions):
        ident,x,y = row
        correct = int(abs(y-x)>20)
        tape.update(ident.encode())
        for a in actions:
            if a:
                raw = os.pread(storage.fileno(),4,4*position)
                check(WORD.unpack(raw)[0]==y)
                reads[stage] += 1
                cost[stage] += 20
            else:
                cost[stage] += abs(y-x)
            hits[stage] += int(a==correct)
        return ACTIONS[correct]

    a,b,c = groups
    for slot,cell in enumerate(book["cells"]):
        conn,_ = server.accept()
        with conn,conn.makefile("rwb") as stream:
            conn.settimeout(65)
            train = draw(a[slot],3)
            held = draw(b[slot],5)
            future = c[slot][0]
            fixed,_ = baseline(train,held,cell)
            chosen,proposal = map(int,(fixed[0],fixed[3]))
            start = 9*slot
            exchange(f"A {slot}",lambda: [score(v,start+j,0,[1,0]) for j,v in enumerate(train)]
                     +[ident for ident,_,_ in held])
            for j,row in enumerate(held):
                token = f"B {slot} {j} {ACTIONS[proposal]} abstain"
                exchange(token,lambda: [score(row,start+3+j,1,[proposal,0])])
            word = ACTIONS[chosen]
            [answer] = exchange(f"C {slot} {word}",lambda: [score(future,start+8,2,[chosen])])
            exchange(f"R {slot} {word} {6+chosen} 34",lambda: ["recorded"])
            slots.append(dict(group=slot,candidate=proposal,selected=chosen,
                              use_correct=int(word==answer),cold_action=word,receipts=6+chosen))
            check(stream.read(1)==b"")
    return dict(gate=FROZEN,calls=[48,80,8],slot_count=len(slots),ledger_records=34*len(slots),
                reads=reads,paid_bytes=4*sum(reads),correct=hits,loss=cost,
                restarts=len(slots),transcript=tape.hexdigest(),slots=slots)


def run(archive,address):
    raw = (HERE/"cache_gate.json").read_bytes()
    check(sha256(raw).hexdigest()==FROZEN)
    book = json.loads(raw)
    groups = source(archive)
    a,b,c = groups
    with TemporaryFile() as storage, socket.socket(socket.AF_UNIX) as server:
        for slot in range(8):
            for _,_,y in draw(a[slot],3)+draw(b[slot],5)+c[slot][:1]:
                storage.write(WORD.pack(y))
        storage.flush()
        check(storage.tell()==4*72)
        server.settimeout(450)
        server.bind(address)
        try:
            server.listen(1)
            print("ready",file=sys.stderr,flush=True)
            return serve(server,groups,book,storage)
        finally:
            os.unlink(address)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=2))
