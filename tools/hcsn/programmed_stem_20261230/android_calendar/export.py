"""Export one fixed lab batch; separately calculate every expected file and visible row."""
from datetime import date,datetime,timezone,timedelta
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

INPUT_SHA = 'eebdff55fb8fb7638abbb384ffc3c694805f2aef7b2ae17c4fde8908e2be3ea3'
OFFSET = 480
ZONE = timezone(timedelta(minutes=OFFSET))
EPOCH = datetime(1970,1,1,tzinfo=timezone.utc)
ACTIONS = ('set','query','remove')
KINDS = ('alarm','calendar')
SCHEMA = 'hepta.calendar.hca1.receipt.v1'


def check(ok):
    if not ok:
        raise ValueError('calendar lab protocol mismatch')


def unique(pairs):
    result = dict(pairs)
    check(len(result)==len(pairs))
    return result


def minute(s):
    if s is None:
        return -1
    check(type(s) is str and s.endswith(':00Z'))
    dt = datetime.strptime(s,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    return int((dt-EPOCH).total_seconds())//60


def requests(path):
    raw = Path(path).read_bytes()
    check(sha256(raw).hexdigest()==INPUT_SHA)
    doc = json.loads(raw.decode('utf8'),object_pairs_hook=unique)
    check(set(doc)=={'authority','executed','requests','schema'} and doc['authority']=='DENY_ALL'
          and doc['executed'] is False and doc['schema']=='hepta.calendar.form.v1')
    check(type(doc['requests']) is list and len(doc['requests'])==11)
    rows = []
    for item in doc['requests']:
        check(set(item)=={'task','draft','authority','executed','status'} and item['status']=='draft'
              and item['authority']=='DENY_ALL' and item['executed'] is False)
        s = item['draft']
        check({'object','action','timezone'}<=set(s)<={'object','action','timezone','title','date',
              'time','start_utc','end_utc','duration_minutes','end_time'})
        check(item['task']==s['object']+'_'+s['action'] and s['timezone']=='Asia/Shanghai')
        check(s['object'] in KINDS and s['action'] in ACTIONS)
        if 'title' in s:
            check(0<len(s['title'].encode())<=96 and s['title'].isprintable())
        if 'date' in s:
            date.fromisoformat(s['date'])
        if 'start_utc' in s:
            local = (EPOCH+timedelta(minutes=minute(s['start_utc']))).astimezone(ZONE)
            check(s['date']==local.date().isoformat() and s['time']==local.strftime('%H:%M'))
        if s['action']=='set':
            check('start_utc' in s)
            if s['object']=='calendar':
                check('title' in s and minute(s['end_utc'])-minute(s['start_utc'])==s['duration_minutes'])
                local_end = (EPOCH+timedelta(minutes=minute(s['end_utc']))).astimezone(ZONE)
                check('end_time' not in s or s['end_time']==local_end.strftime('%H:%M'))
        elif s['action']=='remove':
            check('title' in s or 'start_utc' in s)
        rows.append(s)
    return rows


def row_bytes(index,s):
    title = s.get('title','').encode('utf8')
    day = (date.fromisoformat(s['date'])-EPOCH.date()).days if 'date' in s else -1
    clock = 60*int(s['time'][:2])+int(s['time'][3:]) if 'time' in s else -1
    return pack('>BBBihiihB',index,ACTIONS.index(s['action'])+1,KINDS.index(s['object'])+1,
                day,clock,minute(s.get('start_utc')),minute(s.get('end_utc')),
                s.get('duration_minutes',0),len(title))+title


def wire(rows):
    payload = pack('>BH',len(rows),OFFSET)+bytes.fromhex(INPUT_SHA)
    payload+=b''.join(row_bytes(i,s) for i,s in enumerate(rows,1))
    return b'HCA1'+pack('>I',len(payload))+payload+sha256(payload).digest()


def snapshot(serial,rows):
    data = b'HCS1'+bytes((serial,len(rows)))
    for i,s in sorted(rows.items()):
        title = s.get('title','').encode('utf8')
        data+=pack('>BBiiB',i,KINDS.index(s['object'])+1,minute(s['start_utc']),minute(s.get('end_utc')),
                   len(title))+title
    return sha256(data).hexdigest()


def expected(rows):
    # The reference model compares the original ISO strings and local dates,
    # independently of the Java minute arithmetic and binary input reader.
    active,history = {},[]
    serial = 0
    events = []
    def matches(record,criteria):
        return all(record.get(k)==v for k,v in criteria.items() if k not in ('action','timezone'))
    def collides(a,b):
        if a['object']!=b['object']:
            return False
        if a['object']=='alarm':
            return a['start_utc']==b['start_utc']
        return max(a['start_utc'],b['start_utc'])<min(a['end_utc'],b['end_utc'])
    for i,s in enumerate(rows,1):
        hits = [k for k,r in active.items() if matches(r,s)]
        if s['action']=='set':
            if any(collides(s,r) for r in active.values()):
                outcome = 'conflict'
            else:
                outcome = 'added'
                history.append((serial,active.copy()))
                serial+=1
                active[serial] = s
        elif s['action']=='query':
            outcome = 'listed'
        elif len(hits)==1:
            outcome = 'removed'
            history.append((serial,active.copy()))
            del active[hits[0]]
        else:
            outcome = 'not_found' if not hits else 'ambiguous'
        visible = [active[k]['object'][0].upper()+str(k) for k in (hits if outcome=='listed' else sorted(active))]
        events.append(dict(index=i,outcome=outcome,visible_ids=visible,state_sha256=snapshot(serial,active)))
    inverses = [snapshot(*pair) for pair in reversed(history)]
    packet = wire(rows)
    return dict(schema=SCHEMA,status='ok',authority='DENY_ALL',executed=False,external_actions=0,
                requests=len(rows),source_sha256=INPUT_SHA,wire_sha256=sha256(packet).hexdigest(),
                payload_sha256=packet[-32:].hex(),observations=events,undo_count=len(inverses),
                restored_sha256=inverses,verified_file_reads=2+2*len(rows)+3*len(inverses),
                state_files=1+2*len(inverses),tamper_probes=2,tamper_rejected=2,
                stale_snapshot_rejected=1,final_records=0,owned_files_remaining=0,
                owned_directory_removed=True)


def verify(rows,raw):
    actual = json.loads(raw.decode('utf8'),object_pairs_hook=unique)
    want = expected(rows)
    # Distinguish false from 0, even in an externally supplied receipt.
    key = lambda doc:json.dumps(doc,sort_keys=True,allow_nan=False,separators=(',',':'))
    check(key(actual)==key(want))
    return dict(status='matched',authority='DENY_ALL',executed=False,checks=len(rows),
                wire_sha256=want['wire_sha256'],undo_count=want['undo_count'],external_actions=0)


if __name__=='__main__':
    args = sys.argv[1:]
    if len(args)==1:
        sys.stdout.buffer.write(wire(requests(args[0])))
    elif len(args)==2 and args[0]=='--expect':
        print(json.dumps(expected(requests(args[1])),sort_keys=True,indent=2))
    elif len(args)==3 and args[0]=='--verify':
        print(json.dumps(verify(requests(args[1]),Path(args[2]).read_bytes()),sort_keys=True))
    else:
        raise SystemExit('usage: export.py [--expect|--verify] LAB_INPUT.json [receipt.json]')
