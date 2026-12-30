"""Closed offline iCalendar profile. Only explicit synthetic authorizations can produce VEVENT."""
from datetime import datetime,timezone
from hashlib import sha256
import ctypes as c
import json
import re
import socket
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError

UTC=timezone.utc
PIN_MODEL='2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996'
PIN_TRACE='46365419102bd36ef133bde052fb6070f2033f64e6b11e954800adb909d62119'
HEADER=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Hepta Local Lab//Booking Preview 1//EN','CALSCALE:GREGORIAN']
SLOTS=('intent','name','date','time','people','rooms','nights')


def check(v,reason):
    if not v:
        raise ValueError(reason)


def offline():
    class Test(c.Structure):
        _fields_=[('arg',c.c_uint),('op',c.c_int),('a',c.c_uint64),('b',c.c_uint64)]
    lib=c.CDLL('libseccomp.so.2')
    lib.seccomp_init.restype=c.c_void_p
    ctx=c.c_void_p(lib.seccomp_init(c.c_uint32(0x7fff0000)))
    n=lib.seccomp_syscall_resolve_name(b'socket')
    cmp=Test(0,1,socket.AF_UNIX,0)
    check(ctx and n>=0 and lib.seccomp_rule_add_array(ctx,0x50001,n,1,c.byref(cmp))==0 and
          lib.seccomp_load(ctx)==0,'socket restriction')
    lib.seccomp_release(ctx)


def canonical(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True)


def literal(s):
    check(type(s) is str and '\r' not in s and all(ord(ch)>=32 or ch=='\n' for ch in s),'text')
    return s.replace('\\','\\\\').replace('\n','\\n').replace(';','\\;').replace(',','\\,')


def fold(s):
    check(type(s) is str and s and '\r' not in s and '\n' not in s,'logical line')
    out=[]
    buf=b''
    for ch in s:
        b=ch.encode('utf-8')
        if len(buf)+len(b)>75:
            out.append(buf)
            buf=b' '
        buf+=b
    return b'\r\n'.join(out+[buf])


def wire(sections):
    check(bool(sections),'empty')
    lines=HEADER+[s for part in sections for s in part]+['END:VCALENDAR']
    return b''.join(fold(s)+b'\r\n' for s in lines)


def source(folder):
    m=(folder/'booking_next_memory.jsonl').read_bytes()
    t=(folder/'booking_next_desk.json').read_bytes()
    check(sha256(m).hexdigest()==PIN_MODEL and sha256(t).hexdigest()==PIN_TRACE,'source pins')
    evidence=json.loads(t)
    check(evidence['bindings']['proposal']==PIN_MODEL,'unbound source')
    rows=m.splitlines()
    status=evidence['first']['status']
    check(len(rows)==len(status)==144,'source count')
    use=[(i,v,json.loads(rows[i])) for i,v in enumerate(status) if v in ('save','mismatch')]
    check(len(use)==18 and sum(v=='save' for i,v,r in use)==10,'prior gate denominator')
    return use


def inspect_prior(i,result,model):
    check(result in ('save','mismatch') and model['commit'] is True and model['reply']=='accept'
          and model['correct'] is False and set(model)==set(SLOTS)|{'commit','reply','correct'},'prior proposal')
    missing=[]
    if result!='save':
        missing.append('failed_prior_binding')
    if not re.fullmatch(r'\d{4}-\d\d-\d\d',model['date'] or ''):
        missing.append('full_date')
    if model['time'] is None:
        missing.append('start_clock')
    for key in ('zone','place_id','end_instant','calendar_approval'):
        if model.get(key) is None:
            missing.append(key)
    check(missing,'prior permits cannot authorize a calendar event')
    return dict(row=i,domain=model['intent'],prior=result,event_allowed=False,missing=missing,
                undated_note=result=='save')


def journal(row,model,decision):
    check(decision['row']==row and decision['prior']=='save' and decision['undated_note'],'no journal permission')
    payload={k:model[k] for k in SLOTS}
    title='未排程草稿 / Unscheduled: '+payload['name']
    message='仅供核对，不是预约；no calendar event, no reservation.\n'+canonical(payload)
    return ['BEGIN:VJOURNAL',f'UID:local-journal-{row:03d}-offline','DTSTAMP:20260101T000000Z',
            'SEQUENCE:0','STATUS:DRAFT','SUMMARY:'+literal(title),'DESCRIPTION:'+literal(message),
            'END:VJOURNAL']


def endpoint(local,zone,given):
    check(type(local) is str and re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}',local),
          'full local datetime')
    t=datetime.strptime(local,'%Y-%m-%d %H:%M')
    candidates={}
    for fold_value in (0,1):
        chosen=t.replace(tzinfo=zone,fold=fold_value)
        u=chosen.astimezone(UTC)
        if u.astimezone(zone).replace(tzinfo=None)==t:
            candidates[int(chosen.utcoffset().total_seconds()//60)]=u
    check(candidates,'nonexistent local time')
    if given is None:
        check(len(candidates)==1,'ambiguous local time')
        given=next(iter(candidates))
    check(type(given) is int and given in candidates,'invalid UTC offset')
    return candidates[given],given


def event(x,approval):
    check(set(x)=={'uid','sequence','op','place_id','venue','zone','local_start','local_end',
                   'start_offset','end_offset'},'proposal fields')
    check(type(x['uid']) is str and re.fullmatch('preview-[0-9]{2}',x['uid']),'uid')
    check(type(x['sequence']) is int and 0<=x['sequence']<=59,'sequence')
    check(x['op'] in ('preview','withdraw'),'operation')
    check(type(x['place_id']) is str and re.fullmatch('LAB-[0-9]{3}',x['place_id']),'place identity')
    check(type(x['venue']) is str and 0<len(x['venue'])<=128 and x['venue'].isprintable(),'venue')
    check(type(x['zone']) is str and re.fullmatch('[A-Za-z_]+/[A-Za-z_]+',x['zone']),'zone identifier')
    try:
        z=ZoneInfo(x['zone'])
    except ZoneInfoNotFoundError:
        raise ValueError('unknown zone') from None
    a,offa=endpoint(x['local_start'],z,x['start_offset'])
    b,offb=endpoint(x['local_end'],z,x['end_offset'])
    check(a<b,'nonpositive interval')
    ua,ub=[v.strftime('%Y%m%dT%H%M%SZ') for v in (a,b)]
    expected=dict(uid=x['uid'],sequence=x['sequence'],op=x['op'],place_id=x['place_id'],venue=x['venue'],
                  zone=x['zone'],utc_start=ua,utc_end=ub,scope='private_calendar_preview')
    check(canonical(approval)==canonical(expected),'missing or mismatched approval')
    status='CANCELLED' if x['op']=='withdraw' else 'TENTATIVE'
    text='本地模拟草稿 / Local preview only'
    section=['BEGIN:VEVENT','UID:'+x['uid'],f"DTSTAMP:20260101T0000{x['sequence']:02d}Z",
             'SEQUENCE:'+str(x['sequence']),'STATUS:'+status,'TRANSP:TRANSPARENT',
             'SUMMARY:'+literal(text),'LOCATION:'+literal(x['venue']),'DTSTART:'+ua,'DTEND:'+ub,
             'X-SITE-ID:'+x['place_id'],'X-SOURCE-ZONE:'+x['zone'],
             'X-LOCAL-START:'+x['local_start'],'X-LOCAL-END:'+x['local_end'],
             'X-OFFSET-START:'+str(offa),'X-OFFSET-END:'+str(offb),'END:VEVENT']
    return section,dict(uid=x['uid'],sequence=x['sequence'],status=status,zone=x['zone'],
                         start=ua,end=ub,minutes=int((b-a).total_seconds()/60),offsets=[offa,offb])
