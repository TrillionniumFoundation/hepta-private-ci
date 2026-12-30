"""Generate temporary offline ICS, compare three time-zone paths and a separate Java reader."""
import base64
from datetime import datetime,timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

import dateutil
from dateutil.tz import tzical

from calendar_core import (check,canonical,source,event,inspect_prior,journal,wire,offline,PIN_MODEL,PIN_TRACE)
from calendar_cases import samples,bad_proposals,lifecycle

HERE=Path(__file__).resolve().parent


def timezones(folder):
    zone=['BEGIN:VTIMEZONE','TZID:Lab/Seasonal',
        'BEGIN:DAYLIGHT','DTSTART:20260308T020000','TZOFFSETFROM:-0500','TZOFFSETTO:-0400',
        'TZNAME:LabSummer','RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU','END:DAYLIGHT',
        'BEGIN:STANDARD','DTSTART:20261101T020000','TZOFFSETFROM:-0400','TZOFFSETTO:-0500',
        'TZNAME:LabWinter','RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU','END:STANDARD',
        'END:VTIMEZONE']
    location=folder/'zone_only.ics'
    location.write_bytes(wire([zone]))
    with location.open(encoding='utf-8') as f:
        parsed=tzical(f)
    check(parsed.keys()==['Lab/Seasonal'],'VTIMEZONE parse')
    rules=parsed.get('Lab/Seasonal')
    tz=ZoneInfo('America/New_York')
    points={}
    for yr,begin,finish in [(2027,'03-14','11-07'),(2028,'03-12','11-05')]:
        for day,hour in [(begin,'06:59'),(begin,'07:00'),(finish,'05:59'),(finish,'06:00')]:
            iso=f'{yr}-{day}T{hour}:00Z'
            t=datetime.fromisoformat(iso)
            local=t.astimezone(tz)
            other=t.astimezone(rules)
            check(other.replace(tzinfo=None)==local.replace(tzinfo=None) and
                  other.utcoffset()==local.utcoffset(),'zone rule divergence '+iso)
            points[iso]=int(local.utcoffset().total_seconds())
    (folder/'calendar_ticks.tsv').write_text(''.join(t+'\n' for t in points),encoding='ascii')
    return points


def mutations(valid,note):
    remove=lambda k:b'\r\n'.join(x for x in valid.split(b'\r\n') if not x.startswith(k+b':'))
    replace=lambda a,b:valid.replace(a,b,1)
    values={
      'wrong_local_offset':replace(b'X-OFFSET-START:480',b'X-OFFSET-START:420'),
      'wrong_utc':replace(b'DTSTART:20280229T154000Z',b'DTSTART:20280229T154100Z'),
      'yearless':replace(b'DTSTART:20280229T154000Z',b'DTSTART:0229T154000Z'),
      'floating_time':replace(b'DTEND:20280229T162500Z',b'DTEND:20280229T162500'),
      'missing_end':remove(b'DTEND'),
      'missing_identifier':remove(b'X-SITE-ID'),
      'missing_zone':remove(b'X-SOURCE-ZONE'),
      'method':replace(b'BEGIN:VEVENT',b'METHOD:REQUEST\r\nBEGIN:VEVENT'),
      'alarm':replace(b'END:VEVENT',b'BEGIN:VALARM\r\nEND:VALARM\r\nEND:VEVENT'),
      'attendee':replace(b'END:VEVENT',b'ATTENDEE:none\r\nEND:VEVENT'),
      'organizer':replace(b'END:VEVENT',b'ORGANIZER:none\r\nEND:VEVENT'),
      'duplicate':replace(b'END:VEVENT',b'SEQUENCE:0\r\nEND:VEVENT'),
      'lf_only':valid.replace(b'\r\n',b'\n'),
      'overlong':replace(b'SUMMARY:',b'SUMMARY:'+b'a'*77),
      'broken_utf8':replace('雨'.encode(),b'\xff'),
      'dated_note':note.replace(b'END:VJOURNAL',b'DTSTART:20280229T154000Z\r\nEND:VJOURNAL',1)}
    check(all(raw not in (valid,note) for raw in values.values()),'empty mutation')
    return values


def b64(t):
    return base64.b64decode(t,validate=True).decode('utf-8')


def java(folder):
    args=['/usr/bin/java','-Xmx192m','-XX:ActiveProcessorCount=2','-XX:+UseSerialGC',
          '-XX:-UsePerfData','-Duser.home='+str(folder),'-Djava.io.tmpdir='+str(folder),
          '-Duser.timezone=UTC','-Dfile.encoding=UTF-8',str(HERE/'calendar_reader.java')]
    p=subprocess.run(args,env=dict(HOME=str(folder),TMPDIR=str(folder),LANG='C.UTF-8',PATH='/usr/bin:/bin'),
                     cwd=folder,capture_output=True,timeout=90)
    check(p.returncode==0,'Java exit '+repr(p.stderr[-1000:]))
    got={}
    ticks={}
    for line in p.stdout.decode('utf8').splitlines():
        name,*fields=line.split('\t')
        if name=='clock':
            ticks[fields[0]]=int(fields[1])
        else:
            got.setdefault(name,[]).append(fields)
    return got,ticks


def test(folder,check_dir):
    metadata=[]
    sources={}
    journals=[]
    for i,status,x in source(check_dir):
        info=inspect_prior(i,status,x)
        metadata.append(info)
        try:
            event(x,None)
        except ValueError:
            pass
        else:
            raise ValueError('prior source was scheduled')
        if info['undated_note']:
            journals.append(journal(i,x,info))
            sources[f'local-journal-{i:03d}-offline']={k:v for k,v in x.items() if k not in ('correct','reply','commit')}
        else:
            try:
                journal(i,x,info)
            except ValueError:
                pass
            else:
                raise ValueError('mismatch leaked to note')
    notes=wire(journals)
    name='calendar_notes.ics'
    (folder/name).write_bytes(notes)
    positive={}
    for label,(row,approval,minutes) in samples().items():
        section,observed=event(row,approval)
        check(observed['minutes']==minutes,'elapsed '+label)
        raw=wire([section])
        key='calendar_good_'+label+'.ics'
        (folder/key).write_bytes(raw)
        positive[key]=(label,observed,row)
    bad=mutations((folder/'calendar_good_leap.ics').read_bytes(),notes)
    for key,blob in bad.items():
        (folder/('calendar_bad_'+key+'.ics')).write_bytes(blob)
    expected_ticks=timezones(folder)
    parsed,ticks=java(folder)
    check(expected_ticks==ticks,'Java zone observations')
    check(set(parsed)==set(positive)|{name}|{'calendar_bad_'+k+'.ics' for k in bad},'reader file coverage')
    restored={}
    for kind,uid,summary,description in parsed[name]:
        check(kind=='J' and uid not in restored,'journal kind')
        raw=b64(description).split('\n',1)
        check(len(raw)==2 and 'no calendar event' in raw[0],'unscheduled')
        restored[uid]=json.loads(raw[1])
        check(b64(summary)=='未排程草稿 / Unscheduled: '+restored[uid]['name'],'summary')
    check(restored==sources,'typed draft slots')
    events={}
    for key,(label,expected,original) in positive.items():
        check(len(parsed[key])==1,'component count')
        kind,uid,seq,status,start,end,minutes,zone,a,b,location,site,summary=parsed[key][0]
        actual=dict(uid=uid,sequence=int(seq),status=status,start=start,end=end,minutes=int(minutes),
                    zone=zone,offsets=[int(a),int(b)])
        check(kind=='E' and actual==expected and b64(location)==original['venue'] and
              site==original['place_id'] and b64(summary)=='本地模拟草稿 / Local preview only','event contents')
        events[label]=dict(actual,venue=b64(location),place_id=site)
    for k in bad:
        check(parsed['calendar_bad_'+k+'.ics']==[['REJECT']],'accepted invalid ICS '+k)
    actions=lifecycle(events)
    rejected=bad_proposals()
    return dict(schema='calendar.private.fixture.v1',model=PIN_MODEL,trace=PIN_TRACE,
                controlled_only=True,delivery=False,network=False,application_sync=False,
                evaluated=metadata,prior_events=0,undated_journals=len(journals),journal_slot_count=7*len(journals),
                malformed_requests=rejected,reader_rejections=sorted(bad),lifecycle=actions,local_final_active=0,
                folds=notes.count(b'\r\n '),journal_bytes=sha256(notes).hexdigest(),
                zone_parser='dateutil.tz.tzical '+dateutil.__version__,zone_crosscheck=ticks,
                synthetic_events={k:{f:v for f,v in item.items() if f!='venue'} for k,item in events.items()})


def main():
    check(len(sys.argv)==2,'calendar_trial.py check')
    os.umask(0o077)
    offline()
    with tempfile.TemporaryDirectory(prefix='calendar_private_',dir=HERE) as d:
        result=test(Path(d),Path(sys.argv[1]))
    check(not Path(d).exists(),'private cleanup')
    print(canonical(dict(result,temporary_ics_removed=True)))


if __name__=='__main__':
    main()
