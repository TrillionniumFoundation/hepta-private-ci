"""Single atomic scoring transition only when no input read is requested."""
import os

from cache_tasks import PRICE,require
from settle_group import Group,transaction,SIZE


CRASH = {"empty":111,"inserted":112,"half":113,"ready":114,"visible":115}


class AtomicAbstain(Group):
    def settle(self,slot,actions,stop=""):
        require(type(slot)==int and slot in range(8),"slot")
        require(type(actions)==list and len(actions)==SIZE,"panel")
        base = slot*SIZE
        steps = []
        for i,word in enumerate(actions,base):
            tag,err,_,_ = self.questions[i]
            require(type(word)==str and word in (tag+"read",tag+"abstain"),"panel binding")
            if word==tag+"read":
                # Any read must use the full original reservation, owner and
                # reconciliation protocol. It checks all remaining commands.
                return super().settle(slot,actions,stop)
            steps.append((i,word,0,int(err<=PRICE),err))
        require(type(stop)==str and stop in ("",*CRASH),"boundary")
        def point(name):
            if stop==name:
                os._exit(CRASH[name])
        bits = [step[3] for step in steps]
        with transaction(self.db):
            state = self._status(base,steps)
            if state=="cached":
                return bits,state
            require(state in ("pending","absent"),"prior panel")
            point("empty")
            for i,action,_,hit,loss in steps:
                if state=="absent":
                    changed = self.db.execute(
                        "INSERT INTO settlement(position,action,hit,paid,loss) VALUES (?,?,?,0,?)",
                        (i,action,hit,loss))
                else:
                    # A prior version may already have persisted all ten matching intents.
                    changed = self.db.execute(
                        "UPDATE settlement SET hit=?,paid=0,loss=? WHERE position=? AND action=? AND hit IS NULL",
                        (hit,loss,i,action))
                require(changed.rowcount==1,"one transition")
                if i==base:
                    point("inserted")
                if i==base+4:
                    point("half")
            require(self._status(base,steps)=="cached","panel confirmation")
            point("ready")
        point("visible")
        return bits,"new"
