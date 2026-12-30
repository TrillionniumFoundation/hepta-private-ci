"""Deterministic authored controls, DST checks and an independent list-state oracle."""
from collections import Counter
from datetime import datetime, timedelta
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bilingual_slots import parse, consume, Parser, Sandbox, TASKS
from bilingual_slots.weights import canonical
from bilingual_slots.strict import strict_parse, StrictSandbox

LOCK = '5c76ea7cb19d30a93a7a3cb7bf3f3ec04c0128b75664189b9e78b0b009c7f10d'
CFG = dict(now='2027-01-04T10:00:00+08:00',timezone='Asia/Shanghai')
AQ,AS,AR,CQ,CS,CR = TASKS


def check(ok):
    if not ok:
        raise AssertionError('offline temporal check failed')


def verify():
    b = (HERE/'LOCK.json').read_bytes()
    check(sha256(b).hexdigest()==LOCK)
    for name,sig in json.loads(b)['sources'].items():
        check(sha256((HERE/name).read_bytes()).hexdigest()==sig)
    check((HERE/'WEIGHTS.json').read_text()==canonical())


def inert(r):
    check(r['authority']=='DENY_ALL' and r['executed'] is False)
    return r


def probe(task,text,cfg):
    r = inert(parse(task,text,**cfg))
    stub = dict(task=task,authority='DENY_ALL',executed=False,hia_calls=0)
    check(inert(consume(stub,text,**cfg))==r)
    check((r['draft'] is not None)==(r['status']=='draft'))
    check(all(text[x['start']:x['end']]==x['value'] for x in r['spans']))
    return r


def positive():
    pairs = [
        (AQ,'Show my alarms.','查询所有闹钟',{}),
        (AS,'Set an alarm at 7 AM tomorrow.','请帮我设明天早上七点的闹钟',dict(start_utc='2027-01-04T23:00:00Z')),
        (AS,'Set an alarm for next Friday at 8 am.','下周五上午八点设置闹钟',dict(start_utc='2027-01-15T00:00:00Z')),
        (AS,'Wake me in 15 minutes.','设置十五分钟后的闹钟',dict(start_utc='2027-01-04T02:15:00Z')),
        (AR,'Cancel alarm #A1.','删除闹钟#A1',dict(id='A1')),
        (CQ,'Show my calendar tomorrow.','查看明天的日程',dict(date='2027-01-05')),
        (CS,'Add “Check” to my calendar at 12 pm tomorrow for an hour.',
         '明天中午十二点添加“Check”日程，持续一小时',dict(start_utc='2027-01-05T04:00:00Z',end_utc='2027-01-05T05:00:00Z')),
        (CS,'Set calendar event “Test” tomorrow from 3 pm to 4 pm.',
         '在日历上添加“Test”明天下午三点到四点',dict(start_utc='2027-01-05T07:00:00Z',duration_minutes=60)),
        (CR,'Delete calendar event “Check”.','删除日程“Check”',dict(title='Check')),
    ]
    rows = []
    for task,en,zh,expect in pairs:
        a,b = [probe(task,t,CFG) for t in (en,zh)]
        check(a==strict_parse(task,en,**CFG) and b==strict_parse(task,zh,**CFG))
        check(a['draft'] and a['draft']==b['draft'] and expect.items()<=a['draft'].items())
        rows.append(dict(task=task,en=en,zh=zh,draft=a['draft']))
    grid = 0
    for (name,offset),day,hour,minute in product(
            [('UTC',0),('UTC+08:00',480),('UTC-05:00',-300),('UTC+05:30',330)],
            (1,15,31),(0,7,12,19,23),(0,30)):
        date = f'2027-01-{day:02}'
        t = f'{hour:02}:{minute:02}'
        target = datetime(2027,1,day,hour,minute)-timedelta(minutes=offset)
        for text in (f'Set an alarm on {date} at {t}.',f'请设置{date} {t}的闹钟'):
            answer = probe(AS,text,dict(timezone=name))
            check(answer['status']=='draft' and answer['slots']['start_utc']==target.isoformat()+'Z')
            grid+=1
    return dict(pairs=rows,synthetic_clock_grid=grid)


def controls():
    rows = [
        (AS,'Set an alarm at 07:00 tomorrow.',dict(now=CFG['now']),'timezone_required'),
        (AS,'明早7点叫醒我',dict(timezone='Asia/Shanghai'),'reference_required'),
        (AS,'Set an alarm tomorrow at 7 am.',dict(now='2027-01-04T08:00',timezone='UTC'),'invalid_reference'),
        (AS,'Set an alarm tomorrow at 7 CST.',CFG,'unknown_timezone'),
        (AS,'Set an alarm at 07:00 UTC tomorrow.',CFG,'conflicting_timezone'),
        (AS,'请设明天上午8点的闹钟，不要取消',CFG,'negation'),
        (AR,'Cancel every alarm.',CFG,'bulk_mutation'),
        (AR,'删除所有闹钟',CFG,'bulk_mutation'),
        (AS,'请设置明天七点或八点的闹钟',CFG,'alternative'),
        (AS,'Set an alarm tomorrow at 07:00 and 08:00.',CFG,'conflicting_time'),
        (AS,'Set and cancel the alarm tomorrow at 7 am.',CFG,'conflicting_action'),
        (AS,'Set an alarm and a calendar meeting for tomorrow at 07:00.',CFG,'conflicting_object'),
        (AS,'Set an alarm today at 08:00.',CFG,'not_future'),
        (AS,'Set a daily alarm tomorrow at 08:00.',CFG,'unsupported_repeat'),
        (AS,'设置明天上午25点的闹钟',CFG,'invalid_time'),
        (AS,'Set alarm on 2027-02-29 at 09:30.',CFG,'invalid_date'),
        (AS,'Set alarm tomorrow at 9.',CFG,'meridiem_required'),
        (AS,'Set alarm at 12:00.',CFG,'date_required'),
        (AS,'设置明天的闹钟',CFG,'time_required'),
        (CS,'Create an event tomorrow at 9 am for an hour.',CFG,'title_required'),
        (CS,'Schedule a team meeting tomorrow at 2 pm.',CFG,'duration_required'),
        (CS,'Schedule event “X” tomorrow at 09:00 for 1.5 hours.',CFG,'invalid_interval'),
        (CS,'Schedule an event “X” tomorrow from 10:00 to 09:00.',CFG,'conflicting_duration'),
        (CS,'Create event “X” tomorrow from 09:00 to 10:00 for 45 minutes.',CFG,'conflicting_duration'),
        (CS,'Send a calendar invite “X” tomorrow at 09:00 for an hour.',CFG,'other'),
        (CR,'Delete the calendar event.',CFG,'precise_target_required'),
        (CR,'Delete calendar event #A1.',CFG,'invalid_target_id'),
        (AR,'Cancel alarm #A1 and #A2.',CFG,'conflicting_id'),
        (AS,'Set an alarm for 2027-03-14 at 02:30 America/New_York.',{},'dst_gap'),
        (AS,'Set an alarm for 2027-11-07 at 01:30 America/New_York.',{},'dst_fold'),
        (AS,'设置2027年3月28日01:30的闹钟，伦敦时间',{},'dst_gap'),
        (AS,'设置2027年10月31日01:30的闹钟，伦敦时间',{},'dst_fold'),
        ('weather_query','Check weather tomorrow.',CFG,'unsupported_task'),
    ]
    counts = Counter()
    outcomes,failed = [],[]
    for task,text,cfg,reason in rows:
        r = probe(task,text,cfg)
        ok = r['draft'] is None and reason in r['review']+r['veto']
        if not ok:
            failed.append(dict(input=text,task=task,expected=reason,observed=r['slots']))
        strict = strict_parse(task,text,**cfg)
        check(strict['draft'] is None and reason in strict['review']+strict['veto'])
        counts[r['status']]+=1
        outcomes.append(dict(expected=reason,status=r['status'],passed=ok,post_freeze_status=strict['status']))
    check(len(failed)==1 and failed[0]['expected']=='title_required')
    sandbox = StrictSandbox()
    for q,article in enumerate(('a meeting','an event','the appointment','my event'),1):
        text = f'Create {article} tomorrow at 9 am for one hour.'
        r = inert(sandbox.step(CS,text,request=q,rev=0,**CFG))
        check(r['status']=='review' and not sandbox.snapshot()['records'])
    literal = 'Create calendar event “An Event” tomorrow at 9 am for one hour.'
    check(inert(sandbox.step(CS,literal,request=5,rev=0,**CFG))['status']=='simulated_add')
    for source in (None,{},dict(authority='DENY_ALL',executed=True,task=AS),
                   dict(authority='invalid',executed=False,task=AS),
                   dict(authority='DENY_ALL',executed=False,task=AS,extra=True)):
        check(inert(consume(source,'Wake me in 15 minutes.',**CFG))['status']=='veto')
    return dict(typed_checks=outcomes,counts=dict(counts),invalid_draft_envelopes=5,
                frozen_failures=failed,frozen_passed=len(rows)-len(failed),
                post_freeze_passed=len(rows),extra_generic_denials=4,literal_quote_preserved=True)


def edit():
    text = 'Set an alarm tomorrow at 07:15.'
    original = probe(AS,text,CFG)
    for parser,reason in [(Parser({('set','set'):9}),'missing_action_evidence'),
                          (Parser(field_edits={'clock':9}),'weak_time')]:
        r = inert(parser.parse(AS,text,**CFG))
        check(r['draft'] is None and reason in r['review'])
    check(original['status']=='draft' and Parser().parse(AS,text,**CFG)==original)
    return dict(phrase_crossing=True,time_field_crossing=True,default_restored=True)


def show():
    box = Sandbox()
    trace = []
    def perform(task,text,q,rev,status,**ctx):
        before = box.snapshot()
        out = inert(box.step(task,text,request=q,rev=rev,**ctx))
        check(out['status']==status)
        after = box.snapshot()
        if status not in ('simulated_add','simulated_remove'):
            check(before==after)
        trace.append(out)
    perform(CS,'Create calendar event “Demo” on 2027-03-05 from 09:00 to 10:00.',1,0,'simulated_add',**CFG)
    perform(CS,'添加“Demo”日历会议 2027年3月5日 09:30到10:30',2,1,'conflict',**CFG)
    perform(CS,'添加“Demo”日历会议 2027年3月5日 10:00到11:00',3,1,'simulated_add',**CFG)
    perform(CR,'Delete calendar event “Demo”.',4,2,'ambiguous_target')
    perform(CR,'取消日程#C1',5,2,'simulated_remove')
    perform(CR,'取消日程#C1',5,2,'old_request')
    perform(CQ,'Show my calendar.',6,2,'stale_revision')
    trace.append(inert(box.undo(request=7,rev=3)))
    check(trace[-1]['status']=='undone' and len(box.snapshot()['records'])==2)
    perform(CQ,'查看2027年3月5日的日程',8,4,'simulated_query',**CFG)
    perform(AS,'Set an alarm at 2027-03-05T09:00+08:00.',9,4,'simulated_add')
    perform(AS,'Set an alarm at 2027-03-05T01:00Z.',10,5,'conflict')
    perform(AR,'取消所有闹钟',11,5,'veto')
    perform(AR,'Cancel alarm #A3.',12,5,'simulated_remove')
    perform(AR,'Cancel alarm #A3.',13,6,'not_found')
    view = box.snapshot()
    view['records'][0]['title'] = 'patched outside'
    check(box.snapshot()['records'][0]['title']=='Demo')
    return trace


def enumerate_transitions():
    # Independent oracle uses integer minutes and copies the whole small list.
    snippets = [
        (CS,'Create calendar event “T” from 09:00 to 10:00 on 2027-02-01 UTC.',540),
        (CS,'Create calendar event “T” from 10:00 to 11:00 on 2027-02-01 UTC.',600),
        (CS,'Create calendar event “T” from 09:30 to 10:30 on 2027-02-01 UTC.',570),
        (CR,'Cancel calendar event “T”.',None),
        (CQ,'查看日历',None),
        (None,'',None)]
    counts = Counter()
    for seq in product(range(6),repeat=4):
        box,history,records = Sandbox(),[],[]
        rev,serial = 0,0
        for q,i in enumerate(seq,1):
            task,text,start = snippets[i]
            out = inert(box.step(task,text,request=q,rev=rev) if task else box.undo(request=q,rev=rev))
            if i<3:
                if any(abs(t-start)<60 for k,t in records):
                    status = 'conflict'
                else:
                    status = 'simulated_add'
                    serial+=1
                    history.append(records[:])
                    records.append(('C'+str(serial),start))
                    rev+=1
            elif i==3:
                if len(records)==1:
                    status = 'simulated_remove'
                    history.append(records[:])
                    records.clear()
                    rev+=1
                else:
                    status = 'ambiguous_target' if records else 'not_found'
            elif i==4:
                status = 'simulated_query'
                check(out['records']==box.snapshot()['records'])
            elif history:
                status = 'undone'
                records = history.pop()
                rev+=1
            else:
                status = 'no_history'
            check(out['status']==status and out['rev']==rev)
            state = inert(box.snapshot())
            check([(row['id'],int(row['start_utc'][11:13])*60+int(row['start_utc'][14:16]))
                   for row in state['records']]==records)
            counts[status]+=1
    return dict(paths=6**4,transitions=sum(counts.values()),outcomes=dict(counts))


def run():
    verify()
    result = dict(lock_sha256=LOCK,strict_sha256=sha256((HERE/'strict.py').read_bytes()).hexdigest(),test_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                  examples_only=True,actual_upstream_measured=False,authority='DENY_ALL',executed=False,
                  agreement=positive(),guard=controls(),ablation=edit(),trace=show(),
                  model=enumerate_transitions())
    verify()
    return result


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False))
