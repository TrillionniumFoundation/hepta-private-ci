"""Independent offline replay oracle. Does not import the booking gate or any Office APIs."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from datetime import datetime
import json
from pathlib import Path
import sys


def check(ok,why):
    if not ok:
        raise ValueError(why)


def pack(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)


def sha(b):
    return sha256(b).hexdigest()


def unpack(raw):
    def pairs(xs):
        d=dict(xs)
        check(len(d)==len(xs),'repeated key')
        return d
    def invalid(_):
        raise ValueError('invalid number')
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_float=invalid,parse_constant=invalid)


def qualifies(x):
    if type(x) is not dict or set(x)!={'intent','name','date','time','people','rooms','nights','reply','correct','commit'}:
        return False
    if (x['intent'] not in ('restaurant','hotel') or x['commit'] is not True
            or x['correct'] is not False or x['reply']!='accept'):
        return False
    venue=x['name']
    if not (type(venue) is str and 1<=len(venue)<=128 and venue.strip()==venue and venue.isprintable()
            and venue[0] not in '=@+-' and not set(':/\\').intersection(venue)):
        return False
    try:
        # 2000 is a validation sentinel for MM-DD including February 29. No year is stored.
        if datetime.strptime('2000-'+x['date'],'%Y-%m-%d').strftime('%m-%d')!=x['date']:
            return False
        if x['intent']=='restaurant' and datetime.strptime(x['time'],'%H:%M').strftime('%H:%M')!=x['time']:
            return False
    except (ValueError,TypeError):
        return False
    def numeric(n):
        return type(n) is int and n in range(1,1000)
    if x['intent']=='restaurant':
        return numeric(x['people']) and x['rooms'] is None and x['nights'] is None
    return (x['time'] is None and numeric(x['rooms']) and numeric(x['nights'])
            and (x['people'] is None or numeric(x['people'])))


def readback(ix,rows):
    if not ix:
        return None
    table=[['本地草稿 / Draft','服务 / Service','场地 / Venue','月日 / MM-DD',
            '时间 / Time','人数 / People','房间 / Rooms','晚数 / Nights']]
    for i in ix:
        r=rows[i]
        table.append(['D'+str(i).zfill(3)]+['-' if r[k] is None else str(r[k]) for k in
                       ('intent','name','date','time','people','rooms','nights')])
    return sha(pack(table).encode())


def verify(permit,proposal,t):
    rows=[unpack(x) for x in proposal.splitlines()]
    n=len(rows)
    allowed={}
    for line in permit.splitlines():
        q=unpack(line)
        i=q['row']
        check(type(i) is int and i in range(n) and i not in allowed,'grant number')
        d=q['details']
        check(pack(q)==pack(dict(row=i,start=0,stop=2,epoch=1,scope='draft_only',details=d)),'grant shape')
        x=dict(intent=d['domain'],name=d['venue'],date=d['date'],people=d['people'],time=d['time'],
               rooms=d['rooms'],nights=d['nights'],reply='accept',correct=False,commit=True)
        check(len(d)==7 and qualifies(x),'permit slots')
        allowed[i]=x
    check(1<=n<=256 and t['mode']=='local_draft_only' and t['delivery'] is False
          and t['schema']=='booking.desk.v1' and t['bindings']==dict(proposal=sha(proposal),permit=sha(permit))
          and t['cases']==n and t['permits']==len(allowed),'binding')
    ix=[i for i in range(n) if i in allowed and pack(rows[i])==pack(allowed[i])]
    empty=dict(indices=[],cells=None,workbook=False,receipt=False)
    active=dict(indices=ix,cells=readback(ix,rows),workbook=bool(ix),receipt=bool(ix))
    retired=dict(empty,receipt=bool(ix))
    base=t['first']['status']
    for stage,before,after,created,clock in [
            ('no_ticket',empty,empty,[],0),('expired',empty,empty,[],2),('first',empty,active,ix,0),
            ('repeat',active,active,[],0),('after_restart',active,active,[],1),
            ('after_withdrawal_restart',retired,retired,[],1)]:
        x=t[stage]
        statuses=x['status']
        check(pack(x['new'])==pack(created) and len(statuses)==n and x['clock']==clock and
              pack(x['before'])==pack(before) and pack(x['after'])==pack(after) and
              x['summary']==Counter(statuses) and x['office_calls']==(2 if created else 0),'phase '+stage)
        for i,s in enumerate(statuses):
            if not qualifies(rows[i]):
                check(s==base[i] and s in {'not_requested','not_confirmed','declined_or_changed',
                      'irrelevant_details','bad_fields','bad_types'}|
                      {p+k for p in ('missing_','bad_') for k in
                       ('domain','venue','date','time','people','rooms','nights')},'invalid row admitted')
            else:
                expected=('no_permit' if i not in allowed or stage=='no_ticket' else
                          'outside_window' if stage=='expired' else 'mismatch' if i not in ix else
                          'save' if stage=='first' else 'withdrawn' if stage=='after_withdrawal_restart'
                          else 'duplicate')
                check(s==expected,'gate conclusion')
    check(pack(t['reopen'])==pack(active),'restart read')
    check(pack(t['withdrawal'])==pack(dict(before=active,after=retired,withdrawn=ix)) and
          pack(t['repeat_withdrawal'])==pack(dict(before=retired,after=retired,withdrawn=[])),'withdrawal')
    check(t['calc_launches']==(3 if ix else 0),'unexpected app action')
    return dict(cases=n,permits=len(allowed),initial=Counter(base),saved=ix,withdrawn=ix,
                missing_authorized=[i for i in sorted(allowed) if i not in ix],cold_read=active['cells'],
                duplicates_blocked=len(ix),post_withdrawal_blocked=len(ix),calc_launches=t['calc_launches'])


def main():
    if len(sys.argv)!=4:
        raise SystemExit('booking_desk_verify.py PERMITS PROPOSALS TRACE')
    p,q,raw=[Path(f).read_bytes() for f in sys.argv[1:]]
    t=unpack(raw)
    result=verify(p,q,t)
    failures=[]
    for label in ('permit_digest','model_digest','denominator','expires','no_permit','extra_write','duplicate',
                  'clock','cell_hash','cancelled','revival','calls','false_delivery'):
        x=deepcopy(t)
        if label=='permit_digest':x['bindings']['permit']=''
        if label=='model_digest':x['bindings']['proposal']=''
        if label=='denominator':x['cases']+=1
        if label=='expires':x['expired']['new']=[0]
        if label=='no_permit':x['no_ticket']['after']['workbook']=True
        if label=='extra_write':x['first']['new'].append(256)
        if label=='duplicate':x['repeat']['office_calls']+=1
        if label=='clock':x['after_restart']['clock']=2
        if label=='cell_hash':x['reopen']['cells']='corrupt'
        if label=='cancelled':x['withdrawal']['withdrawn'].append(256)
        if label=='revival':x['after_withdrawal_restart']['new']=[0]
        if label=='calls':x['calc_launches']+=1
        if label=='false_delivery':x['delivery']=True
        try:
            verify(p,q,x)
        except ValueError:
            failures.append(label)
        else:
            raise ValueError('accepted '+label)
    print(pack(dict(result,trace=sha(raw),mutations_rejected=failures)))


if __name__=='__main__':
    main()
