"""Pure reference transitions and read-only SQL checks. No writer or GUI imports."""
from datetime import datetime,time,timezone,timedelta
import sqlite3
from zoneinfo import ZoneInfo
from .contract import require,digest,envelope


def audit(path):
    conn = sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        conn.execute('PRAGMA query_only=ON')
        require(conn.execute('PRAGMA query_only').fetchone()==(1,))
        conn.execute('BEGIN')
        version = conn.execute('SELECT revision,serial FROM metadata').fetchall()
        require(len(version)==1)
        result = [dict(zip(('id','object','title','start_utc','end_utc','timezone'),row))
                  for row in conn.execute('SELECT * FROM records ORDER BY id')]
        return version[0],result
    finally:
        conn.close()


def moment(value):
    return datetime.fromisoformat(value[:-1]+'+00:00')


def eligible(r,s):
    if r['object']!=s['object']:
        return False
    for field in ['id','title','start_utc']:
        if field in s and r.get(field)!=s[field]:
            return False
    if 'time' in s or 'date' in s:
        name = s['timezone']
        if name=='UTC':
            tz = timezone.utc
        elif name.startswith('UTC'):
            hh,mm = map(int,name[4:].split(':'))
            tz = timezone(timedelta(minutes=(hh*60+mm)*(1 if name[3]=='+' else -1)))
        else:
            tz = ZoneInfo(name)
        here = moment(r['start_utc']).astimezone(tz)
        if 'time' in s and here.time()!=time.fromisoformat(s['time']):
            return False
        if 'date' in s and here.date().isoformat()!=s['date']:
            return False
    return True


def expected(rows,serial,request):
    s = request['draft']
    hits = [row for row in rows if eligible(row,s)]
    op = s['action']
    if op=='query':
        return 'listed',serial,rows,hits
    if op=='remove':
        if len(hits)!=1:
            return ('not_found' if not hits else 'ambiguous'),serial,rows,rows
        after = [row for row in rows if row!=hits[0]]
        return 'removed',serial,after,after
    for row in rows:
        if row['object']!=s['object']:
            continue
        if row['object']=='calendar':
            left = max(moment(row['start_utc']),moment(s['start_utc']))
            right = min(moment(row['end_utc']),moment(s['end_utc']))
            conflict = left<right
        else:
            conflict = moment(row['start_utc'])==moment(s['start_utc'])
        if conflict:
            return 'conflict',serial,rows,rows
    serial+=1
    entry = {k:s.get(k) for k in ('object','timezone','title','start_utc','end_utc')}
    entry['id'] = ('C' if s['object']=='calendar' else 'A')+str(serial)
    after = sorted(rows+[entry],key=lambda item:item['id'])
    return 'added',serial,after,after


def exercise(items,io,path):
    seq,rev,serial = 0,0,0
    rows,history,observations = [],[],[]
    checks = 0
    def confirm(expected_rows,expected_rev,expected_serial):
        nonlocal checks
        require(audit(path)==((expected_rev,expected_serial),expected_rows))
        checks+=1
    def views():
        expected_filters = {}
        for key,label in [('F5','all'),('F6','alarm'),('F7','calendar')]:
            wanted = [r for r in rows if label=='all' or r['object']==label]
            require(io.filter(key)==(label,wanted))
            expected_filters[label] = [r['id'] for r in wanted]
        confirm(rows,rev,serial)
        return expected_filters
    def submit(request,**kwargs):
        nonlocal seq
        seq+=1
        return io.submit(seq,rev,request,**kwargs)
    confirm(rows,rev,serial)
    # Actual malformed form input must consume the one-use allowance, without writing.
    require(submit(items[0],truncate=True)==('rejected',[]))
    confirm([],0,0)
    # Drop the first successful acknowledgment. A read-only probe must establish the
    # exact committed effect before undo is allowed. Never retry blindly.
    status,first_serial,first_state,_ = expected(rows,serial,items[0])
    require(status=='added' and submit(items[0],lose_ack=True) is None)
    rev+=1
    confirm(first_state,rev,first_serial)
    require(submit('undo')==('undone',[]))
    rev+=1
    confirm([],rev,0)
    require(io.replay()==('rejected',[]))
    confirm([],rev,0)
    for i,request in enumerate(items,1):
        outcome,newserial,after,visible = expected(rows,serial,request)
        receipt = submit(request)
        if outcome in ('added','removed'):
            history.append((rows,serial))
            rev+=1
        require(receipt==(outcome,visible))
        confirm(after,rev,newserial)
        rows,serial = after,newserial
        filters = views()
        observations.append(dict(index=i,task=request['task'],outcome=outcome,revision=rev,
                                 visible_ids=[r['id'] for r in visible],filters=filters,
                                 request_digest=digest(request),state_digest=digest(rows)))
    final = rows
    restored = []
    while history:
        before,oldserial = history.pop()
        confirm(rows,rev,serial)
        require(submit('undo')==('undone',before))
        rev+=1
        confirm(before,rev,oldserial)
        restored.append(digest(before))
        rows,serial = before,oldserial
    require(rows==[] and serial==0)
    require(submit('undo')==('no_history',[]))
    require(views()==dict(all=[],alarm=[],calendar=[]))
    return envelope(schema='hepta.calendar.form.receipt.v1',sandbox=True,external_actions=0,
                    requests=len(items),observations=observations,pre_undo_rows=final,
                    restored_digests=restored,undo_count=len(restored),revision=rev,sql_read_only_checks=checks,
                    malformed_rejected=1,stale_rejected=1,acknowledgments_withheld=1,
                    verified_compensations=1,retries_after_compensation=1,empty_at_end=True)
