"""Independent denominator, zone, duration, version and negative-control transcript checks."""
from collections import Counter
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import sys

GOOD={15,42,59,70,72,98,99,119,134,136}
BLOCKED={0,4,7,35,69,87,129,140}
DINING={7,35,42,69,87,134,140}
ENDPOINTS={'leap':(45,[480,480]),'revision':(40,[480,480]),'withdraw':(40,[480,480]),
           'collision':(55,[480,480]),'spring_stay':(2580,[-300,-240]),'fall_stay':(1260,[-240,-300]),
           'fall_early':(120,[-240,-300]),'fall_late':(60,[-300,-300]),'half_hour':(60,[660,630]),
           'half_late':(30,[630,630]),'new_year':(60,[345,345])}


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def validate(r):
    need(r['model']=='2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996'
         and r['trace']=='46365419102bd36ef133bde052fb6070f2033f64e6b11e954800adb909d62119'
         and r['controlled_only'] is True and r['temporary_ics_removed'] is True
         and all(r[k] is False for k in ('delivery','network','application_sync')),'scope')
    need(len(r['evaluated'])==18 and {x['row'] for x in r['evaluated']}==GOOD|BLOCKED,'coverage')
    for x in r['evaluated']:
        i=x['row']
        wanted={'full_date','zone','place_id','end_instant','calendar_approval'}
        if i not in DINING:
            wanted.add('start_clock')
        if i in BLOCKED:
            wanted.add('failed_prior_binding')
        need(set(x['missing'])==wanted and x['domain']==('restaurant' if i in DINING else 'hotel')
             and x['event_allowed'] is False and x['prior']==('save' if i in GOOD else 'mismatch')
             and x['undated_note'] is (i in GOOD),'row outcome')
    need((r['undated_journals'],r['prior_events'],r['journal_slot_count'],r['folds'])==(10,0,70,20)
         and r['journal_bytes']=='ae6e05822924a3f98becab5dce5058848f8e71601f348280e21304220055d798','notes')
    cases=r['synthetic_events']
    need(set(cases)==set(ENDPOINTS),'complete fixtures')
    for name,(duration,offsets) in ENDPOINTS.items():
        x=cases[name]
        a,b=(datetime.strptime(x[k],'%Y%m%dT%H%M%SZ') for k in ('start','end'))
        need((b-a).total_seconds()==duration*60 and x['minutes']==duration and x['offsets']==offsets,'interval')
        need(x['status']==('CANCELLED' if name=='withdraw' else 'TENTATIVE'),'status')
    need([cases[n]['sequence'] for n in ('leap','revision','collision','withdraw')]==[0,1,1,2]
         and len({cases[n]['uid'] for n in ('leap','revision','collision','withdraw')})==1,'version chain')
    need(r['lifecycle']==['missing_original','new','duplicate','sequence_gap','revised','conflict',
           'stale','duplicate','withdrawn','duplicate','stale','tombstone'] and r['local_final_active']==0,
         'tombstone')
    need(list(v for _,v in sorted(r['zone_crosscheck'].items()))==[-18000,-14400,-14400,-18000]*2
         and r['zone_parser'].startswith('dateutil.tz.tzical '),'three zone readers')
    bad=r['malformed_requests']
    need(len(bad)==26 and Counter(bad.values())['ambiguous local time']==3 and
         Counter(bad.values())['nonexistent local time']==3,'local-time validation')
    need(set(r['reader_rejections'])=={'wrong_local_offset','wrong_utc','yearless','floating_time',
          'missing_end','missing_identifier','missing_zone','method','alarm','attendee','organizer',
          'duplicate','lf_only','overlong','broken_utf8','dated_note'},'wire faults')
    return dict(prior=18,unscheduled=10,no_file=8,events_from_prior=0,synthetic_event_versions=11,
                validation_rejections=26,invalid_wire_rejections=16,zone_boundaries=8,
                lifecycle_steps=12,remaining_after_withdrawal=0)


def main():
    state=json.loads(Path(sys.argv[1]).read_bytes())
    totals=validate(state)
    detected=0
    for i in range(13):
        y=deepcopy(state)
        if i==0:y['evaluated'].pop()
        if i==1:y['prior_events']=1
        if i==2:y['delivery']=True
        if i==3:y['evaluated'][0]['undated_note']=True
        if i==4:y['evaluated'][1]['event_allowed']=True
        if i==5:y['evaluated'][2]['missing'].pop()
        if i==6:y['synthetic_events']['revision']['sequence']=0
        if i==7:y['synthetic_events']['fall_early']['minutes']=60
        if i==8:y['synthetic_events']['half_late']['offsets'][0]=660
        if i==9:y['reader_rejections'].pop()
        if i==10:y['zone_crosscheck'].popitem()
        if i==11:y['lifecycle'].pop()
        if i==12:y['journal_bytes']=''
        try:
            validate(y)
        except ValueError:
            detected+=1
    need(detected==13,'mutation')
    print(json.dumps(dict(totals,trace_mutations_rejected=detected),sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main()
