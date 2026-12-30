"""One private offline Calc simulation. Each run starts a fresh, isolated ticket namespace."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from booking_desk_gate import canonical,digest,grants,lines,require,decide,decode
from booking_desk_office import Calc,matrix,offline,read_ods


def stamp(obj):
    return digest(canonical(obj).encode('utf-8'))


def put(path,raw):
    tmp=path.with_suffix('.tmp')
    with tmp.open('xb') as dest:
        dest.write(raw)
        dest.flush()
        os.fsync(dest.fileno())
    os.replace(tmp,path)


class Session:
    """A single serial batch. Only the trusted caller can advance, reopen or withdraw the batch."""
    def __init__(self,root,plan,model,inputs):
        self.app=Calc(root)
        self.path=root/'receipt.json'
        self.tickets=plan
        self.model=model
        self.binding=inputs
        self.spent={}
        self.live={}
        self.recovered=False
        self.readback=None
        require(not self.path.is_symlink() and not self.app.path.is_symlink(),'foreign file')
        if self.path.exists():
            raw=decode(self.path.read_bytes())
            require(raw.get('binding')==inputs and raw.get('stage') in ('active','withdrawn'),'batch binding')
            need=[i for i,x in enumerate(model) if decide(i,x,plan,{},0)[0]=='save']
            require(need and canonical(raw.get('indices'))==canonical(need),'receipt membership')
            self.spent={i:raw['stage'] for i in need}
            if raw['stage']=='active':
                self.live={i:decide(i,model[i],plan,{},0)[1] for i in need}
                require(self.app.path.is_file(),'missing active workbook')
            require(raw==self.receipt(),'receipt or workbook mismatch')
            if self.live:
                self.readback=self.app.reopen(self.live)
                self.recovered=True
        require(bool(self.live)==self.app.path.exists(),'orphan workbook')

    def receipt(self):
        return dict(binding=self.binding,stage='active' if self.live else 'withdrawn',
                    indices=sorted(self.spent),file=digest(self.app.path.read_bytes()) if self.live else None)

    def observe(self):
        files={}
        for site in (self.path,self.app.path):
            if site.exists():
                require(site.is_file() and not site.is_symlink(),'foreign state')
                files[site.name]=digest(site.read_bytes())
        if self.live:
            require(self.readback==matrix(self.live)==read_ods(self.app.path),'changed sheet')
        require(bool(self.live)==self.app.path.exists() and bool(self.spent)==self.path.exists(),'state presence')
        if self.spent:
            require(decode(self.path.read_bytes())==self.receipt(),'receipt consistency')
        return dict(indices=sorted(self.live),cells=stamp(self.readback) if self.live else None,
                    workbook='drafts.ods' in files,receipt='receipt.json' in files)

    def submit(self,tick):
        before=self.observe()
        original=self.receipt()
        calls=self.app.calls
        statuses=[]
        ready={}
        for i,x in enumerate(self.model):
            status,d=decide(i,x,self.tickets,self.spent,tick)
            statuses.append(status)
            if d is not None:
                require(status=='save' and i not in self.spent,'ticket reuse')
                ready[i]=d
        require(before==self.observe() and original==self.receipt() and calls==self.app.calls,'planning wrote')
        if ready:
            require(not self.spent and not self.live,'batch already delivered')
            self.readback=self.app.save(ready)
            self.live=ready
            self.spent={i:'active' for i in ready}
            put(self.path,canonical(self.receipt()).encode('utf-8'))
        else:
            require(original==self.receipt() and calls==self.app.calls,'rejected batch changed')
        return dict(status=statuses,summary=dict(Counter(statuses)),new=sorted(ready),clock=tick,
                    before=before,after=self.observe(),office_calls=self.app.calls-calls)

    def withdraw(self):
        before=self.observe()
        ids=sorted(self.live)
        if ids:
            self.app.path.unlink()
            self.live={}
            self.readback=None
            self.spent={i:'withdrawn' for i in ids}
            put(self.path,canonical(self.receipt()).encode('utf-8'))
        return dict(before=before,after=self.observe(),withdrawn=ids)


def run(permit_file,permit_pin,proposal_file,proposal_pin):
    os.umask(0o077)
    offline()
    tickets=grants(lines(permit_file,permit_pin))
    rows=lines(proposal_file,proposal_pin)
    require(1<=len(rows)<=256 and all(i<len(rows) for i in tickets),'batch denominator')
    binding=dict(permit=permit_pin,proposal=proposal_pin)
    with TemporaryDirectory(prefix='booking-desk-') as d:
        base=Path(d)
        require(base.stat().st_mode&0o777==0o700,'private directory')
        isolated=base/'controls'
        isolated.mkdir(mode=0o700)
        none=Session(isolated,{},rows,binding).submit(0)
        expired=Session(isolated,tickets,rows,binding).submit(2)
        require(not list(isolated.iterdir()) and none['office_calls']==expired['office_calls']==0,
                'control side effects')
        def fresh():
            return Session(base,tickets,rows,binding)
        session=fresh()
        first=session.submit(0)
        repeated=session.submit(0)
        calls=session.app.calls
        del session
        restored=fresh()
        recovery=restored.observe()
        postboot=restored.submit(1)
        require(recovery==first['after']==repeated['after']==postboot['after'],'restart or duplicate')
        revoked=restored.withdraw()
        twice=restored.withdraw()
        require(not twice['withdrawn'],'second withdrawal')
        calls+=restored.app.calls
        del restored
        closed=fresh()
        replay=closed.submit(1)
        require(not replay['after']['workbook'] and not replay['new'] and
                replay['after']==revoked['after']==twice['after'],'revived')
        calls+=closed.app.calls
        require(calls==(3 if first['new'] else 0),'unexpected app operation')
        require(all(not x['new'] for x in (none,expired,repeated,postboot,replay)),'unintended effect')
        require({p.name for p in base.iterdir()}==({'controls','receipt.json'} if first['new']
                                                  else {'controls'}),'temporary residue')
    return dict(schema='booking.desk.v1',mode='local_draft_only',delivery=False,bindings=binding,
                cases=len(rows),permits=len(tickets),no_ticket=none,expired=expired,
                first=first,repeat=repeated,reopen=recovery,after_restart=postboot,
                withdrawal=revoked,repeat_withdrawal=twice,after_withdrawal_restart=replay,
                calc_launches=calls)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('permit','proposal'):
        p.add_argument(name+'_file',type=Path)
        p.add_argument(name+'_pin')
    print(canonical(run(**vars(p.parse_args()))))
