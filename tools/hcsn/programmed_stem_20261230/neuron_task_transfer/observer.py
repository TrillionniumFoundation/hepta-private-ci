"""Read-only subprocess. No imports from either GUI application, their stores or the harness."""
import hashlib
import json
import os
import stat
import sys


def ensure(ok):
    if not ok:
        raise ValueError('bad ledger')


def parse(text):
    rows=[]
    for item in text.split(',') if text else ():
        identifier,pos,start,end=item.split('@')
        slot=int(pos)
        ensure(len(identifier)==2 and identifier[0] in 'AC' and identifier[1] in '123456789')
        ensure(pos in ('0','1','2','3') and len(pos)==1)
        def stamp(value,minute):
            ensure(value=='20350211T%02d%02d00Z'%(9+slot,minute))
            return '2035-02-11T%02d:%02d:00Z'%(9+slot,minute)
        alarm=identifier.startswith('A')
        if alarm:
            ensure(end=='-')
        rows.append(dict(id=identifier,object='alarm' if alarm else 'calendar',
                         title=f'Sandbox {slot}',timezone='UTC',start_utc=stamp(start,0),
                         end_utc=None if alarm else stamp(end,15)))
    ensure([r['id'] for r in rows]==sorted({r['id'] for r in rows}))
    return rows


def inspect(raw,s):
    ensure(len(raw)<=4096 and (not raw or raw.endswith(b'\n')))
    data=raw.decode('ascii').splitlines()
    ensure(len(data)<=12)
    active=[]
    history=[]
    rev=serial=0
    for seq,line in enumerate(data,1):
        ticket,result,r,n,h,seen,live=line.split('|')
        ensure(ticket.isdecimal() and len(ticket)==9 and ticket[:5]==f'{s}{seq:02}{rev:02}')
        op=int(ticket[5])
        pos=int(ticket[6])
        guard=int(ticket[7:])
        ensure(pos//2+1==s and op in range(7))
        after=parse(live)
        view=after
        if op==6:
            active,serial,last,g=history.pop()
            ensure((last,g)==(pos,guard))
            rev+=1
            expected='undone'
        else:
            alarm=op<3
            hits=[a for a in active if a['title']==f'Sandbox {pos}' and (a['object']=='alarm')==alarm]
            if op in (1,4):
                ensure(guard==0)
                expected='listed'
                view=hits
            elif op in (0,3) and hits:
                ensure(guard==0)
                expected='conflict'
            else:
                history.append((active,serial,pos,seq))
                rev+=1
                if op in (2,5):
                    ensure(len(hits)==1 and int(hits[0]['id'][1:])==guard)
                    active=[a for a in active if a not in hits]
                    expected='removed'
                else:
                    ensure(guard==0)
                    serial+=1
                    identifier=('A' if alarm else 'C')+str(serial)
                    entry,=[a for a in after if a['id']==identifier]
                    ensure(entry['title']==f'Sandbox {pos}')
                    active=sorted(active+[entry],key=lambda a:a['id'])
                    expected='added'
        ensure(after==active and view==parse(seen) and expected==result)
        ensure((r,n,h)==tuple(map(str,(rev,serial,len(history)))))
    return dict(sha256=hashlib.sha256(raw).hexdigest(),seq=len(data),revision=rev,
                serial=serial,depth=len(history),rows=active)


if __name__=='__main__':
    ensure(len(sys.argv)==2 and sys.argv[1] in ('1','2'))
    with os.fdopen(os.open('book.log',os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
        ensure(stat.S_ISREG(os.fstat(f.fileno()).st_mode))
        raw=f.read(4097)
    try:
        view=inspect(raw,int(sys.argv[1]))
    except (ValueError,IndexError):
        view={'invalid':True}
    print(json.dumps(view,separators=(',',':'),sort_keys=True))
