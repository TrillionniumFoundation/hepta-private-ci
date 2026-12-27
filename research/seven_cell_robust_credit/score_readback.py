"""Crash-consistent binding for an observed ten-action B score. No downstream authorization."""
from contextlib import closing
import json
import sqlite3

from atomic_abstain import AtomicAbstain
from cache_tasks import PRICE,encoded,require
from settle_group import transaction
from settle_observed import unpack,valid
from settle_panel import exact,evidence
from settle_store import connect,form,token


def readonly(path):
    return closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,isolation_level=None))


def request(epoch,mode,slot,ids,rows):
    require(valid(epoch) and type(mode)==str and type(slot)==int and slot in range(8),"scope")
    require(type(rows)==list and len(rows)==10,"ten observations")
    receipts = set()
    actions = []
    for j,row in enumerate(rows):
        require(type(row)==str,"observation")
        head,_,receipt = row.rpartition(" ")
        require(valid(receipt) and receipt not in receipts,"repeated observation")
        receipts.add(receipt)
        action = "S"+head[1:]
        require(head.startswith("O") and action in (form(ids,slot,j+6)+"read",
                                                    form(ids,slot,j+6)+"abstain"),"input")
        actions.append(action)
    stamp = token(encoded(rows))
    flags = "".join("1" if x.endswith(" read") else "0" for x in actions)
    query = ["outputs",mode,slot,flags,stamp,token(encoded([mode,slot,actions,stamp]))]
    exact(unpack(query,ids,mode,slot),(actions,stamp),"unpack")
    return [epoch,query]


def parse(packet,epoch,mode,ids):
    require(valid(epoch) and type(packet)==list and len(packet)==2 and packet[0]==epoch,"instance")
    query = packet[1]
    require(type(query)==list and len(query)==6 and type(query[2])==int and query[2] in range(8),"query")
    slot = query[2]
    actions,stamp = unpack(query,ids,mode,slot)
    return slot,actions,stamp


def response(packet,epoch,mode,ids,bits):
    slot,actions,stamp = parse(packet,epoch,mode,ids)
    return [epoch,["scored",*evidence(mode,slot,actions,bits),stamp,bits]]


def reserve(path,epoch,mode,ids,slot,rows):
    # Call before delivering the query to B. Keep raw observations on AC only.
    packet = request(epoch,mode,slot,ids,rows)
    payload = encoded([packet,rows])
    with closing(connect(path)) as db,transaction(db):
        db.execute("CREATE TABLE IF NOT EXISTS sent (mode TEXT,slot INTEGER,body BLOB NOT NULL,"
                   "answer BLOB,PRIMARY KEY(mode,slot))")
        db.execute("INSERT INTO sent(mode,slot,body) VALUES (?,?,?)",(mode,slot,payload))
    return packet


def pending(path,epoch,mode,ids,slot):
    require(type(slot)==int and slot in range(8),"slot")
    with readonly(path) as db:
        rows = db.execute("SELECT body FROM sent WHERE mode=? AND slot=?",(mode,slot)).fetchall()
    require(len(rows)==1,"no reservation")
    blob = rows[0][0]
    packet,inputs = json.loads(blob)
    require(encoded([request(epoch,mode,slot,ids,inputs),inputs])==blob,"durable observations")
    return packet


def accept(path,epoch,mode,ids,slot,answer):
    # The original authenticated or trusted experiment channel remains necessary.
    packet = pending(path,epoch,mode,ids,slot)
    require(type(answer)==list and len(answer)==2 and type(answer[1])==list and
            len(answer[1])==6,"reply")
    exact(response(packet,epoch,mode,ids,answer[1][-1]),answer,"score binding")
    with closing(connect(path)) as db,transaction(db):
        values = db.execute("SELECT body,answer FROM sent WHERE mode=? AND slot=?",(mode,slot)).fetchall()
        require(len(values)==1,"missing")
        raw,prior = values[0]
        require(encoded([packet,json.loads(raw)[1]])==raw,"identity")
        exact(request(epoch,mode,slot,ids,json.loads(raw)[1]),packet,"changed observations")
        if prior is not None:
            require(prior==encoded(answer),"changed answer")
            return "cached"
        count = db.execute("UPDATE sent SET answer=? WHERE mode=? AND slot=? AND answer IS NULL",
                           (encoded(answer),mode,slot)).rowcount
        require(count==1,"confirmation")
        return "recorded"


def initialise(folder,pin,epoch):
    require(valid(epoch) and folder.name=="B" and (folder/"ledger").is_file(),"B ledger")
    with closing(connect(folder/"ledger")) as db,transaction(db):
        require(db.execute("SELECT pin FROM identity").fetchall()==[(pin,)],"identity")
        require(not db.execute("SELECT * FROM settlement").fetchall(),"used ledger")
        db.execute("CREATE TABLE instance (epoch TEXT NOT NULL)")
        db.execute("INSERT INTO instance VALUES (?)",(epoch,))
        db.execute("CREATE TABLE binding (slot INTEGER PRIMARY KEY, stamp TEXT UNIQUE NOT NULL,"
                   "body BLOB NOT NULL)")


class Scoped(AtomicAbstain):
    """One request per instance. Inherited settlement calls _status inside each transaction."""
    def __init__(self,folder,pin,reader,epoch,mode,ids,packet):
        self.slot,self.actions,self.stamp = parse(packet,epoch,mode,ids)
        self.payload = encoded(packet)
        self.epoch = epoch
        self.started = False
        require(json.loads((folder/"questions").read_bytes())[:2]==[mode,"B"],"mode")
        super().__init__(folder,pin,reader)

    def _status(self,base,steps):
        require(self.db.in_transaction and base==10*self.slot and
                [s[1] for s in steps]==self.actions,"action scope")
        require(self.db.execute("SELECT epoch FROM instance").fetchall()==[(self.epoch,)],"instance")
        state = super()._status(base,steps)
        rows = self.db.execute("SELECT stamp,body FROM binding WHERE slot=?",(self.slot,)).fetchall()
        if not self.started:
            require(state=="absent","existing reservation requires readback")
            self.started = True
        if state=="absent":
            require(not rows,"orphan query")
            self.db.execute("INSERT INTO binding VALUES (?,?,?)",(self.slot,self.stamp,self.payload))
        else:
            require(rows==[(self.stamp,self.payload)],"different observation")
        return state


def readback(folder,pin,epoch,mode,ids,packet):
    # No scoring entry point, current input file, payment socket or writable DB.
    slot,actions,stamp = parse(packet,epoch,mode,ids)
    data = (folder/"questions").read_bytes()
    require(token(data)==pin and folder.name=="B","questions")
    prefix,phase,questions = json.loads(data)
    require((prefix,phase,len(questions))==(mode,"B",80),"question scope")
    with readonly(folder/"ledger") as db:
        db.execute("BEGIN")
        require(db.execute("SELECT pin FROM identity").fetchall()==[(pin,)],"assignment")
        require(db.execute("SELECT epoch FROM instance").fetchall()==[(epoch,)],"instance")
        binding = db.execute("SELECT stamp,body FROM binding WHERE slot=?",(slot,)).fetchall()
        require(binding==[(stamp,encoded(packet))],"unrecorded request")
        rows = db.execute("SELECT position,action,hit,paid,loss FROM settlement "
                          "WHERE position>=? AND position<? ORDER BY position",(10*slot,10*slot+10)).fetchall()
        require(len(rows)==10,"width")
        bits = []
        for row,action in zip(rows,actions,strict=True):
            i = 10*slot+len(bits)
            label,err,_,_ = questions[i]
            paid = int(action.endswith(" read"))
            hit = int(paid==(err>PRICE))
            require(action==label+("read" if paid else "abstain"),"identity")
            require(row==(i,action,hit,paid,PRICE if paid else err),"pending or inconsistent")
            bits.append(row[2])
    return response(packet,epoch,mode,ids,bits)
