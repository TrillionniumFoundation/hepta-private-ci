"""Compare the three physical readout proposals, reversals and strict Rust test set."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

PARENT = 'journal::tests::process_exit_without_destructors_releases_lock_and_keeps_committed_frame'
CHILD = 'journal::tests::child_process_commit_and_exit'
PREFIX = 'cell_journal::tests::temporal::event::matrix::'
NO_SEAL = PREFIX + 'unsealed_external_edits_refused_before_and_after_reopen'
NAMES = ["perception_representation","memory_memory_read","prediction_predictor","control_value","control_decision","control_planner","control_router","action_action_proposal","verification_evaluator","learning_plasticity","perception_communication","memory_communication","prediction_communication","control_communication","action_communication","verification_communication","learning_communication"]
MODES = ['inference_only', 'outcome_proposal', 'online_constrained', 'batch_candidate']
BASELINE = '87835d8dfabda5dea86a8bf7f1930265b949c747825a3ebcb13a3480fc81a54d'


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



def expectations():
    cases = {f'binding-{i}-{j}': ('deny' if not j else 'candidate') for i in range(17) for j in range(4)}
    for key, n in [('claim',6), ('request',17), ('old-seal',3), ('owner',3)]:
        cases.update({f'{key}-{i}':'deny' for i in range(n)})
    cases.update({'corrupt-data':'deny', 'divergent-predecessor':'deny', 'advanced-owner':'deny',
                  'invalid-parent':'bad_parent', 'over-budget':'cost', 'unchanged':'no_update'})
    return cases


def count_calls(raw):
    counters = {
        'deny':[0,0,0,0,0,0],
        'no_update':[1,0,0,0,0,0],
        'bad_parent':[1,1,1,0,0,0],
        'cost':[1,1,1,1,0,0],
        'candidate':[1,1,1,1,1,1],
    }
    schema = ['learner','file_reads','parent_load','child_starts','detached','fixture_writes']
    wanted = expectations()
    got = {}
    for line in raw.decode().splitlines():
        fields = line.split(',')
        need(len(fields) == 9 and fields[0] == 'HCSN31C', 'call shape')
        key, kind = fields[1:3]
        need(key not in got and wanted.get(key) == kind and kind in counters, 'call identity')
        need(fields[3:] == [str(n) for n in counters[kind]], 'call mismatch')
        got[key] = list(map(int, fields[3:]))
    need(set(wanted) == set(got) and len(got) == 103, 'call completeness')
    sums = dict(zip(schema, map(sum, zip(*got.values()))))
    need(list(sums.values()) == [54,53,53,52,51,51], 'counter totals')
    modes = {mode:dict(zip(schema, map(sum, zip(*(got[f'binding-{i}-{j}'] for i in range(17))))))
             for j, mode in enumerate(MODES)}
    return {'schema':schema, 'raw_sha256':sha256(raw).hexdigest(), 'calls':len(got), 'totals':sums,
            'binding_only':modes,'denial_count':sum(k=='deny' for k in wanted.values())}



TAGS = ['0.1B','0.5B','1B']
COLUMNS = ['parent','child','restored','parent_distances','child_distances','restored_distances',
           'modified_words','modified_distances','protected_distances','changed_nearest','changed_class',
           'terminal_class_changes','cell_changes','terminal_cell_changes','drive_changes','state_changes']
EXPECTED = {k:[0,0,0,0,0] for k in ['forbidden','other-mode','wrong-owner','off-mask','wrong-job','stale']}
EXPECTED.update({'bad-support':[1,1,1,0,0], 'bad-bank':[1,1,1,0,0],
                 'cost':[1,1,1,1,0], 'candidate':[1,1,1,1,1]})


def speech(rows, oracle):
    need(oracle['supports']==240 and oracle['test_labels_read'] is False and
         oracle['edited_row']==oracle['omitted_slot']==0 and oracle['hia_calls']==518400,'oracle protocol')
    need(oracle['hia']['artifact_sha256']=='8b193eb71ddf16b1abacc210e54a1dd88ed590c17a0c7f527ba1e4f36d1de148','native image')
    calls = {}
    models = {}
    legacy = []
    for line in rows.decode().splitlines():
        fields = line.split(',')
        if fields[0]=='HCSN31C':
            legacy.append(line)
            continue
        need(len(fields)>=2 and fields[1] in TAGS,'unexpected tag')
        tag=fields[1]
        if fields[0]=='SPKCALL':
            need(len(fields)==8 and fields[2] in EXPECTED,'probe')
            case=fields[2]
            need((tag,case) not in calls and list(map(str,EXPECTED[case]))==fields[3:],'dispatch')
            calls[(tag,case)] = EXPECTED[case]
        else:
            need(fields[0]=='SPKROW' and tag not in models and len(fields)==len(COLUMNS)+2,'model row')
            need(all(re.fullmatch(r'[0-9a-f]{64}',h) for h in fields[2:8]),'digest')
            values=fields[2:8]+[int(n) for n in fields[8:]]
            row=dict(zip(COLUMNS,values,strict=True))
            expected=oracle['tables'][tag]
            need(set(expected)==set(COLUMNS[:12]) and all(row[k]==v for k,v in expected.items()),'HIA/Rust cross-check')
            need(row['parent']==row['restored']!=row['child'] and row['parent_distances']==row['restored_distances']!=row['child_distances'],'rollback')
            need(0<row['modified_words']<=256 and 0<row['modified_distances']<=1440 and row['protected_distances']==39*1440,'locality')
            need(0<=row['terminal_cell_changes']<=min(360,row['cell_changes']) and row['cell_changes']<=1440,'decision range')
            need(0<=row['drive_changes']<=1440*11 and 0<=row['state_changes']<=1440*11*8,'state range')
            models[tag]=row
    need(len(calls)==30 and set(models)==set(TAGS),'missing tests')
    older=count_calls(('\n'.join(legacy)+'\n').encode())
    need(older['raw_sha256']=='e62a28f8fb728e0ab8a278808fd59fc3c96f3772dc731a5e8851e225407f38e6','legacy trace')
    return models, list(map(sum,zip(*calls.values())))


def audit(base,new,rows,oracle):
    need(sha256(base).hexdigest()==BASELINE,'old log')
    a,_=parse(base,74)
    b,_=parse(new,77)
    new_names={'cell_journal::tests::temporal::event::spoken::spoken_case_'+str(i) for i in range(3)}
    need(a[0].isdisjoint(new_names) and a[0]|new_names==b[0] and a[1:]==b[1:],'original tests')
    models, counts = speech(rows,json.loads(oracle))
    need(counts==[12,12,12,6,3],'readout calls')
    return dict(models=models,reference=BASELINE,
                test_sha256=sha256(new).hexdigest(),calls_sha256=sha256(rows).hexdigest(),
                controls_sha256=sha256(oracle).hexdigest(),
                previous_tests=sum(map(len,a)),current_tests=sum(map(len,b)),
                legacy_trace_preserved=True,role_denials_before_load=18,
                editing_calls=dict(zip(['learners','file_pair_loads','parent_loads','processes','detached'],counts)),
                committed_events=3*3*1440,control_reopens=3*3*720,
                all_restored=True,authority_granted=False,test_labels_used=False,quality_claim=False)


def score(base,new,rows,oracle):
    result=audit(base,new,rows,oracle)
    trials=[(new.replace(k,v,1),rows) for k,v in [(b'431 passed',b'430 passed'),
            (b'spoken_case_0',b'spoken_case_1'), (b'0 ignored',b'1 ignored')]]
    trials += [(new,rows.replace(k,v,1)) for k,v in [
        (b'forbidden,0,0,0,0,0',b'forbidden,0,1,1,0,0'),
        (b'bad-bank,1,1,1,0,0',b'bad-bank,1,1,1,1,0'),
        (b'cost,1,1,1,1,0',b'cost,1,1,1,1,1'),
        (b'SPKCALL,0.1B,candidate',b'SPKCALL,0.5B,candidate'),
        (b',56160,',b',56159,'),
        (result['models']['1B']['child'].encode(), b'0'*64),
        (result['models']['1B']['child_distances'].encode(),b'0'*64),
        (b'advanced-owner',b'lost')]]
    trials+=[(new,rows+rows)]
    for x,y in trials:
        try:
            audit(base,x,y,oracle)
        except ValueError:
            continue
        raise ValueError('accepted mutation')
    result['malformed_refusals']=len(trials)
    return result


if __name__=='__main__':
    print(json.dumps(score(*[Path(p).read_bytes() for p in sys.argv[1:]]),sort_keys=True,indent=2))
