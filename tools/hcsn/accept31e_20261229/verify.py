"""Check role lineage, owner race outcomes, receipts and generation-specific continuation."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

PARENT = 'journal::tests::process_exit_without_destructors_releases_lock_and_keeps_committed_frame'
CHILD = 'journal::tests::child_process_commit_and_exit'
BASELINE = 'dd858ae6bfced2197fb2bccc119d8b4e1bb590b52982539615443231eb354cca'
def need(ok, what):
    if not ok:
        raise ValueError(what)


def parse(output, added):
    lines = [s for s in output.decode().splitlines() if s]
    cursor = 0
    nested = None
    groups = []

    def read():
        nonlocal cursor
        need(cursor < len(lines), 'incomplete report')
        cursor += 1
        return lines[cursor - 1]

    for section, count in enumerate([354 + added, 0, 4, 4, 1, 7, 3]):
        need(read() == 'running ' + str(count) + (' test' if count == 1 else ' tests'), 'group header')
        cases = []
        for _ in range(count):
            s = read()
            if s == 'test ' + PARENT + ' ... ':
                need(section == 0 and nested is None and read() == 'running 1 test', 'nested header')
                end = read()
                need(end in ('ok', 'test ' + CHILD + ' ... ok'), 'nested completion')
                nested = 'parent_ok' if end == 'ok' else 'child_name_and_ok'
                cases.append(PARENT)
            else:
                m = re.fullmatch(r'test (\S+) \.\.\. ok', s)
                need(m, 'case disposition')
                cases.append(m[1])
        m = re.fullmatch(r'test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in (?:0|[1-9]\d*)\.\d+s', read())
        need(m and int(m[1]) == len(set(cases)) == count, 'group disposition')
        groups.append(set(cases))
    need(nested and CHILD in groups[0] and cursor == len(lines), 'outer child or trailing content')
    return groups, nested




import copy

EXPECTED = {
    "0.1B": {
        "parent": "0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635",
        "child": "4ecff14c8b540a615221569536657846fcef5508fc23c139e4f77ca83c861e8f",
        "model": "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
        "inputs": "1c22b68fafb54c73b3cc0fdf601a87c3edacaab01f77558695f1429880d0827a"
    },
    "0.5B": {
        "parent": "85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612",
        "child": "029a821e9e9ecdd12e7d6db49921ebd7bb4aa2fc73d38487ba48857199d47484",
        "model": "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
        "inputs": "85ecd856381a4bb399895ecc098e7938f070325c49a1616c04ad0708535923c8"
    },
    "1B": {
        "parent": "d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23",
        "child": "3707a380a3740bebed9c36c8143c360d20e69769eec386f9b52cb3d262305d0d",
        "model": "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
        "inputs": "0d3cad835fac4f2bc777fd1c4e71fa9f03dadb36fdb1d14e65f0cf95de244bd2"
    }
}
PATTERN = [
    ('commit','ok'), ('trial','denied'), ('trial','denied'), ('promote','denied'),
    ('trial','crash-75'), ('race','one-winner'), ('commit','stale'), ('promote','denied'),
    ('commit','artifact_rejected'), ('damaged_log','journal_rejected'),
    ('commit_lost','lost'), ('replay','ok'), ('commit','ok'), ('revoke','crash-76'),
    ('commit','stale'), ('trial','stale'), ('trial','denied'), ('commit','ok'), ('replay','ok')]
CONFIRMED = [(1,1,0,1,1),(2,2,1,1,0),(2,2,1,2,1),(3,1,1,2,1),(3,1,2,2,0)]
ADDED = 'cell_journal::tests::temporal::event::spoken::restart::recoverable_generation_trial'


def digest(b):
    return sha256(b).hexdigest()


def verify_trial(obj):
    need(set(obj['models'])==set(EXPECTED) and obj['production_changed'] is False and
         obj['quality_scored'] is False and obj['migration']=='same-role-explicit-reset','scope')
    seen=set()
    for tag,locked in EXPECTED.items():
        row=obj['models'][tag]
        a,b=row['versions']['1'],row['versions']['2']
        need(a['transition']==b['transition'] and a['definition']!=b['definition'],'same-role identity')
        for g,v in [(1,a),(2,b)]:
            head=locked['parent' if g==1 else 'child']
            need(v['head']==head and v['physical']==locked['model'] and v['generation']==g,'bank pin')
            expected=digest(b'spoken.v1.projection.q20.centroids6.margin8.dt91.dt135'+bytes.fromhex(v['physical']+head))
            need(expected==v['bundle'] and expected not in seen,'generation binding')
            seen.add(expected)
            need(v['owner']=='observer' and v['authority']=='DENY_ALL','role')
            need(all(re.fullmatch('[0-9a-f]{64}',v[k]) and v[k]!='0'*64 for k in ['transition','definition']),'semantic digest')
        need(row['active_epoch']==3 and row['active_generation']==1 and row['corrupt_pointer_refused'] is True
             and row['owner_processes']==20 and row['rust_processes']==8 and row['adopted'] is False
             and row['public_authority'] is False and row['selector_mode']=='trial-only/representation/v1','trial')
        prior='0'*64
        need(len(row['decisions'])==3,'history')
        for step,(number,g,name) in zip(row['decisions'],[(1,1,'baseline'),(2,2,'trial'),(3,1,'revoke')],strict=True):
            entry={'scheme':'trial-only/representation/v1','evidence_owner':'observer',
                   'generation':g,'epoch':number,'decision':name,'previous':prior,
                   'authority':'DENY_ALL','physical_binding':row['versions'][str(g)]}
            prior=digest((json.dumps(entry,indent=2,sort_keys=True)+'\n').encode())
            need(step==[number,g,prior],'transition digest')
        events=row['events']
        need([(e['operation'],e['status']) for e in events]==PATTERN,'complete recorded history')
        need(events[5]['outcomes']==['selected','stale'],'single winner')
        ok=[e for e in events if e['status']=='ok']
        for item,(ep,g,start,end,calls) in zip(ok,CONFIRMED,strict=True):
            version=row['versions'][str(g)]
            need((item['epoch'],item['generation'],item['before'],item['after'],item['dispatches'])==
                 (ep,g,start,end,calls),'journal continuation')
            need(item['head']==version['head'] and item['bundle']==version['bundle'],'readback bound to selected version')
    return len(seen)


def verify(old,new,trace,previous_controls):
    need(digest(old)==BASELINE,'baseline log')
    a,_=parse(old,77)
    b,_=parse(new,78)
    need(ADDED not in a[0] and a[0]|{ADDED}==b[0] and a[1:]==b[1:],'test set')
    need(digest(previous_controls)=='10d466987de1ee508db9d696549264ceca86fe9c9733c83c1f4ebbffc4b10da2','old traces')
    trial=json.loads(trace)
    bundles=verify_trial(trial)
    bad=[('versions','1','head','0'*64),('versions','2','generation',1),
         ('versions','2','owner','proposal'),('events',5,'outcomes',['selected','selected']),
         ('events',11,'dispatches',1),('events',17,'generation',2),('events',17,'before',0),
         ('events',9,'status','ok'),('events',13,'status','ok'),('events',14,'status','ok'),
         ('events',12,'head','0'*64),('events',18,'after',3)]
    for i,(key,item,field,value) in enumerate(bad):
        payload=copy.deepcopy(trial)
        payload['models'][list(EXPECTED)[i%3]][key][item][field]=value
        try:
            verify_trial(payload)
        except ValueError:
            continue
        raise ValueError('accepted mutation')
    return dict(base_sha256=BASELINE,full_log_sha256=digest(new),trial_sha256=digest(trace),
                retained_control_sha256=digest(previous_controls),original_passes=sum(map(len,a)),
                current_passes=sum(map(len,b)),models=3,distinct_bundles=bundles,
                all_restored_to_generation_one=True,child_reset=True,cross_generation_history_copied=False,
                owner_processes=60,rust_guest_processes=24,commits=12,replayed_receipts=6,
                old_trace_preserved=True,denied_effect_authority=True,proposals_adopted=0,
                quality_measured=False,negative_receipt_mutations=len(bad))


if __name__=='__main__':
    print(json.dumps(verify(*[Path(p).read_bytes() for p in sys.argv[1:]]),indent=2,sort_keys=True))
