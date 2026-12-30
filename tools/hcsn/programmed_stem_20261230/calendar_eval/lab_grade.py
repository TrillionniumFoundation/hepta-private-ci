"""Check the same public test workload at the two isolated display boundaries."""
from lab import *

def review(record,doc):
    require(record['ui']=='private Xvfb / Tk / xdotool' and record['sandbox'] is True)
    require(record['authority']=='DENY_ALL' and not record['executed'] and not record['external_actions'])
    require(record['empty_at_end'] is True and record['requests']==len(ACTIONS))
    require(record['verified_compensations']==record['acknowledgments_withheld']==1)
    require(record['stale_rejected']==record['malformed_rejected']==1)
    require(record['undo_count']==6 and record['sql_read_only_checks']==40)
    for item,result,expected,n in zip(doc['requests'],record['observations'],ACTIONS,VISIBLE,strict=True):
        require(result['request_digest']==sha256(canonical(item)).hexdigest())
        require(result['task']==item['task'] and result['outcome']==expected and len(result['visible_ids'])==n)
    return dict(actions=len(ACTIONS),restores=record['undo_count'],typed=record['typed_hex_characters'],
        checks=record['sql_read_only_checks'],expected=list(ACTIONS),
        digest=sha256(canonical(record)).hexdigest())

def run():
    for k,v in json.loads((HERE/'LAB_PINS.json').read_bytes()).items():
        require(sha256((HERE.parent/k).read_bytes()).hexdigest()==v)
    doc,trace=build()
    require(canonical(doc)+b'\n'==(HERE/'LAB_INPUT.json').read_bytes())
    require(trace==json.loads((HERE/'LAB_TRACE.json').read_bytes()))
    a=json.loads((HERE/'LAB_RECEIPTS.json').read_bytes())
    require(a['desktop']==a['pocket4'])
    return envelope(check={k:review(v,doc) for k,v in a.items()},authored=True,android_app=False,
            commands=len(CASES),distinct_texts=len(set(CASES)),hia_calls=trace['calls'],database='temporary SQLite')

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
