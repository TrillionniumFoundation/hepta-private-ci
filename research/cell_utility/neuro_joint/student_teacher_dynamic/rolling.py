"""Maintain authorized calibration histories over strictly increasing local revisions."""
from collections import Counter
from hashlib import sha256

from prefix import encoded
from stream_owner import require
from ..student_teacher_suffix import delta as d


class Rolling(d.Cache):
    def __init__(self,device,ticket,request,epoch,common,*,approved=False):
        require(approved is True and type(epoch) is int and 0<epoch<=65535,"initial permission")
        answer = device.answer(ticket,request)
        super().__init__(device,ticket,(request,answer,ticket),common,"sync",approved=True)
        self.epoch = epoch

    def header(self,epoch):
        self.device.valid(self.ticket,"sealed")
        require(type(epoch) is int and self.epoch<epoch<=65535,"next device update")
        return self.ticket.slot,self.version,self.epoch,epoch

    def run(self,raw,epoch):
        header = self.header(epoch)
        patch = d.parse(raw,header,self.baseline,self.common)
        counts = Counter(changed_states=len(patch))
        affected = self.locations(patch,counts)
        old = dict(self.baseline)
        new = dict(old,**patch)
        answer = dict(self.reply)
        checkpoints = self.checkpoints.copy()
        for e,(trial,denom) in enumerate(d.trials(self.device)):
            if e not in affected:
                continue
            touched = affected[e]
            start,stop = min(touched),max(touched)
            counts["trials"] += 1
            counts["affected"] += len(touched)
            actual = self.checkpoints[e,start] if start else d.c.History()
            for j in range(start,len(trial)):
                prior = self.checkpoints[e,j] if j else d.c.History()
                if prior==actual and j not in touched:
                    if j>stop:
                        break
                    actual = self.checkpoints[e,j+1]
                    continue
                if prior!=actual:
                    checkpoints[e,j] = actual
                    counts["written"] += 1
                _,before = d.evaluate(prior,trial[j],old)
                actual,after = d.evaluate(actual,trial[j],new)
                counts["replayed"] += 1
                counts["indirect"] += int(before!=after and j not in touched)
                d.update(answer,before,after,denom)
        entries = d.correction(self.reply,answer)
        reply = encoded([header,entries])
        require(d.apply(self.reply,reply,header)==answer,"reply reconstruction")
        self.device.valid(self.ticket,"sealed")
        self.baseline = tuple(new.items())
        self.reply,self.checkpoints,self.epoch = answer,checkpoints,epoch
        return reply,counts

    def audit(self):
        """Test-only cold checkpoint reconstruction, excluded from operation traffic."""
        self.device.valid(self.ticket,"sealed")
        require(self.device.answer(self.ticket,self.baseline)==self.reply,"calibration audit")
        wanted = {}
        programs = dict(self.baseline)
        for e,(trial,_) in enumerate(d.trials(self.device)):
            history = d.c.History()
            for j,row in enumerate(trial):
                if j:
                    wanted[e,j] = history
                history,_ = d.evaluate(history,row,programs)
        require(wanted==self.checkpoints,"history audit")
        return dict(checkpoints=len(wanted),bytes=self.size(),
                    digest=sha256(encoded(d.pack(self.reply))).hexdigest())
