"""Serialize one already authorized B panel. Close read j and authorize j+1 together."""
from contextlib import closing
import os
from pathlib import Path
import sys

from cache_tasks import PRICE,encoded,require
from settle_group import transaction
from settle_journal import Owner,POINT,Unresolved,boundary,own
from settle_store import WORD,READ,token


class Chain(Owner):
    def validate(self,base,first):
        require(self.folder.name=="B" and type(base)==int and base%10==0 and 0<=base<80,"B panel")
        require(len(self.questions)==80 and first==self.questions[base][0]+"read","first candidate")
        require(self.intents.execute("SELECT pin FROM identity").fetchall()==[(self.pin,)],"assignment")
        query = ("SELECT position,action,paid FROM settlement WHERE position>=? AND position<? "
                 "ORDER BY position")
        rows = self.intents.execute(query,(base,base+10)).fetchall()
        expected = [(i,self.questions[i][0]+("abstain" if i%2 else "read")) for i in range(base,base+10)]
        require([r[:2] for r in rows]==expected,"all ten matching intents required")
        flags = [r[2] for r in rows]
        require(flags in ([None]*10,[1,0]*5),"partial settlement")
        return expected[::2],flags[0] is not None

    def check(self,i,y):
        _,err,x,stamp = self.questions[i]
        require(token(WORD.pack(y))==stamp and abs(x-y)==err,"source")

    def grant(self,pair,count):
        self.db.execute("INSERT INTO permission VALUES (1,?,?,?)",(*pair,count*READ.size))

    def panel(self,base,first,stop="",which=0):
        require(stop in ("",*POINT) and type(which)==int and which in range(5),"interruption")
        db = self.db
        with own(self.log):
            batch,settled = self.validate(base,first)
            with transaction(db):
                require(db.execute("SELECT pin FROM origin").fetchall()==[(self.pin,)],"origin")
                seq,obs = self.evidence()
                items = db.execute("SELECT position,action,value,price FROM response ORDER BY position").fetchall()
                pending = db.execute("SELECT position,action,offset FROM permission").fetchall()
                n = len(items)
                require(n<=len(seq)<=n+len(pending)<=n+1,"length")
                require([(i,y) for i,a,y,f in items]==seq[:n],"receipt order")
                for i,a,y,f in items:
                    require(0<=i<len(self.questions) and a==self.questions[i][0]+"read" and f==PRICE,"receipt")
                    self.check(i,y)
                seen = [i for i,a,y,f in items if base<=i<base+10]
                start = len(seen)
                require(seen==[i for i,a in batch[:start]],"non-prefix")
                require(start==5 or (not settled and all(i<base+10 for i,a,y,f in items)),"late insertion")
                if pending:
                    if start==5 or pending[0][:2]!=batch[start]:
                        raise Unresolved("another panel in flight")
                    require(pending[0][2]==n*READ.size,"offset")
                    if len(seq)==n:
                        raise Unresolved("read may have happened")
                    require(seq[-1][0]==batch[start][0],"wrong orphan")
                    self.check(*seq[-1])
                    os.fsync(self.log)
                elif start<5:
                    require(start==0,"missing next grant")
                    self.grant(batch[0],n)
                db.executemany("UPDATE response SET replies=replies+1 WHERE position=?",[(i,) for i in seen])
            result = [[self.pin,i,a,obs[i],True] for i,a in batch[:start]]
            if start==5:
                return result
            for j in range(start,5):
                current = stop if j==which else ""
                i,action = batch[j]
                repaired = j==start and bool(pending)
                if repaired:
                    y = obs[i]
                    self.repairs += 1
                else:
                    boundary("armed",current)
                    with (self.folder/"current").open("rb") as src:
                        y = WORD.unpack(os.pread(src.fileno(),WORD.size,i*WORD.size))[0]
                    self.reads += 1
                    boundary("read",current)
                    self.check(i,y)
                    require(os.write(self.log,READ.pack(i,y))==READ.size,"partial observation")
                    boundary("appended",current)
                    os.fsync(self.log)
                    boundary("synced",current)
                with transaction(db):
                    changed = db.execute("DELETE FROM permission WHERE id=1 AND position=? AND action=? AND offset=?",
                                         (i,action,n*READ.size))
                    require(changed.rowcount==1,"stale grant")
                    db.execute("INSERT INTO response VALUES (?,?,?,?,1)",(i,action,y,PRICE))
                    n += 1
                    if j<4:
                        self.grant(batch[j+1],n)
                    boundary("inserted",current)
                # An interruption here before the final item leaves the next grant open.
                boundary("reply",current)
                result.append([self.pin,i,action,y,repaired])
            return result


class First:
    """One payment request on the first call, then check each local consumption in order."""
    def __init__(self,pin,pay):
        self.pin,self.pay,self.queue = pin,pay,[]

    def __call__(self,i,action):
        if i%10==0:
            require(not self.queue,"previous batch")
            rows = self.pay(i,action)
            require(type(rows)==list and len(rows)==5,"complete receipt")
            self.queue = rows[:]
        require(self.queue,"first missing")
        pin,j,a,y,cached = self.queue.pop(0)
        require((pin,j,a)==(self.pin,i,action) and type(y)==int and type(cached)==bool,"receipt binding")
        return y


if __name__=="__main__":
    os.umask(0o077)
    folder,pin,first,point,j = sys.argv[1:]
    with closing(Chain(Path(folder),pin)) as owner:
        sys.stdout.buffer.write(encoded(owner.panel(0,first,point,int(j))))
