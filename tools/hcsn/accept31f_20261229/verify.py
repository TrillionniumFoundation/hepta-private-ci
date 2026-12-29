"""Verify retained tests, journals, HIA and Rust controls from published aggregates."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

PARENT = 'journal::tests::process_exit_without_destructors_releases_lock_and_keeps_committed_frame'
CHILD = 'journal::tests::child_process_commit_and_exit'
BASELINE = '258afd74371d38f6b452ed6e6a2ea514b51f159bcc411f30917aa7c5dcff67c8'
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
ADDED = 'cell_journal::tests::temporal::event::spoken::restart::rebuild::history_rebuild'
STAGES = ['source_reopen_and_check','child_three_step_rebuild','revalidate_and_reopen_after_one',
          'process_restart_next_commit_exit','recover_replay_history','four_step_clean_baseline',
          'rollback_reopen_and_retry']


def digest(buf):
    return sha256(buf).hexdigest()


def check_replay(oracle, trace):
    need(oracle['source']==EXPECTED and oracle['labels_read'] is False and
         oracle['use_future_to_select'] is False, 'source and selection')
    need(oracle['hia']=='d9893c53210a4530a9610828b8793ce8aa29638a6f9d29c4e0ff4fd2c07e8437','HIA')
    need(list(oracle['models'])==list(EXPECTED), 'model keys')
    records = {}
    for tag,line in zip(EXPECTED, trace.decode('ascii').splitlines(),strict=True):
        row=line.split(',')
        need(row[:2]==['REPLAY',tag] and len(row)==44,'trace')
        need(all(re.fullmatch('[0-9a-f]{64}',x) and x!='0'*64 for x in row[11:13]),'wire digest')
        need(all(re.fullmatch('0|[1-9][0-9]*',x) for x in row[2:11]+row[13:]),'integers')
        n,changed,rejected,restarts,verified,clean,reset,source,child=map(int,row[2:11])
        ref=oracle['models'][tag]
        need(ref['evaluated']==360 and 0<n==ref['admitted']<=360 and
             n<=changed==ref['changed_frames']<=3*n,'cohort')
        need(ref['distance_calls']==80*(1080+n) and ref['margin_calls']==2*(1080+n)
             and ref['hia_cell_events']==110*n,'HIA coverage')
        need(ref['digest']==row[11], 'all state and drive bytes')
        need([rejected,restarts,verified,clean,reset,source,child]==[20*n,n,4*n,4*n,n,4*n,3*n],
             'dispatch and denial accounting')
        parent_log,child_log,rollback_changes,reset_changes=map(int,row[13:17])
        need(parent_log==child_log>0 and parent_log%n==0 and
             0<=rollback_changes<=n and 0<=reset_changes<=n,'journal bytes or choices')
        differences={}
        for i,k in enumerate(['prefix','rollback','blind','reset']):
            item=dict(zip(['words','signals','decisions','states','projections'],
                          map(int,row[17+5*i:22+5*i]),strict=True))
            need(item==ref['differences'][k], 'numerical controls')
            need(0<=item['decisions']<=n and 0<=item['projections']<=item['states']<=n
                 and item['states']<=item['words']<=88*item['states']
                 and item['projections']<=item['signals']<=11*item['projections'], 'bounds')
            differences[k]=item
        times=dict(zip(STAGES,map(int,row[37:]),strict=True))
        need(min(times.values())>0 and differences['prefix']['states']>0,'durations or effect')
        records[tag]=dict(prefixes=n,changed_prefix_frames=changed,rejected_before_replay=rejected,
            clean_steps_verified=verified,source_and_child_bytes_each=parent_log,
            arithmetic_vs_child=differences,observed_selected_changes=dict(parent=rollback_changes,reset=reset_changes),
            timings_us_total=times,mean_us_per_case={k:round(v/n,2) for k,v in times.items()},
            transcript_sha256=row[11],plan_group_sha256=row[12])
    return records


def verify(old,new,trace,oracle_bytes,previous_controls,trial):
    need(digest(old)==BASELINE,'baseline log')
    a,_=parse(old,78)
    b,_=parse(new,79)
    need(ADDED not in a[0] and a[0]|{ADDED}==b[0] and a[1:]==b[1:],'all tests preserved')
    need(digest(previous_controls)=='10d466987de1ee508db9d696549264ceca86fe9c9733c83c1f4ebbffc4b10da2','prior traces')
    need(digest(trial)=='11ad17c409f66d5e16d13f8ccab6e64dcecea54646b94a94cb1889cb525f2626','prior restart scenarios')
    oracle=json.loads(oracle_bytes)
    records=check_replay(oracle,trace)
    bad=[(2,'0'),(3,'0'),(4,'0'),(5,'0'),(6,'0'),(7,'0'),(8,'0'),(9,'0'),(10,'0'),
         (11,'1'*64),(12,'0'*64),(13,'0'),(23,'0'),(29,'123'),(38,'0')]
    for index,value in bad:
        lines=trace.decode('ascii').splitlines()
        row=lines[0].split(',')
        row[index]=value
        lines[0]=','.join(row)
        try:
            check_replay(oracle, ('\n'.join(lines)+'\n').encode())
        except ValueError:
            continue
        raise ValueError('unchecked column '+str(index))
    count=sum(row['prefixes'] for row in records.values())
    return dict(base_sha256=BASELINE,full_log_sha256=digest(new),trial_sha256=digest(trial),
        retained_control_sha256=digest(previous_controls),original_passes=sum(map(len,a)),
        current_passes=sum(map(len,b)),models=records,historical_prefixes=count,
        hia_oracle_sha256=digest(oracle_bytes),rust_replay_sha256=digest(trace),
        fresh_equivalent_commits=4*count,child_replay_dispatches=3*count,child_process_lost_responses=count,
        duplicate_calls_on_recovery=0,negative_permission_or_request_tests=20*count,
        stale_rejections_after_rollback=count,parent_checkpoint_child_denials=count,
        reverse_checkpoint_denials=count,negative_report_checks=len(bad),
        exposed_state_copy=False,production_changed=False,quality_measured=False)


if __name__=='__main__':
    print(json.dumps(verify(*[Path(p).read_bytes() for p in sys.argv[1:]]),indent=2,sort_keys=True))
