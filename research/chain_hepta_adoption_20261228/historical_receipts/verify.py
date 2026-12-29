"""Offline provenance projection and checks. Never imports or runs the upstream code."""
from collections import Counter
from hashlib import sha1, sha256
from pathlib import Path
import gzip
import json
import re
import sys


HERE = Path(__file__).resolve().parent
SUB = 'research/cell_system_review_20261229'
HEAD = '3d15d49fd56e5d20957f05c3a8882fa4881605c2'
INDEX = '43803ca8ba56ed710ea536ecc8b59105df5c612708cc14679e26dfe61c14fc4e'
FACTS = '19aba9e96d7f358464452acea8dc0f32c7e15a40e5b0ffff8df2bd2454c05373'
UNIT = 'codex-hepta-neuron'


def require(ok, label):
    if not ok:
        raise ValueError(label)


def h(b):
    return sha256(b).hexdigest()


def git(b):
    return sha1(b'blob %d\0' % len(b)+b).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def fingerprint(files):
    return h(''.join(p+'\0'+files[p]['sha256']+'\n' for p in sorted(files)).encode())


def difference(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def blocked(path):
    lines = path.read_text(encoding='utf8').splitlines()
    rows = [x.strip('|').split('|') for x in lines if re.match(r'^\| [A-Z]+-\d+ \|', x)]
    return {key.strip(): [h(z.strip().encode()) for z in cols] for key, *cols in rows}


def pass_rows(raw, vocabulary):
    text = raw.decode()
    n, executables = re.findall(r'Starting (\d+) tests across (\d+) binaries', text)[0]
    sec, count, passed, skip = re.findall(
        r'Summary \[\s*([.\d]+)s\] (\d+) tests run: (\d+) passed, (\d+) skipped', text)[0]
    rows = re.findall(r'^\s*PASS \[[^\]]+\] \(\s*(\d+)/(\d+)\) (\S+) (\S+)\s*$', text, re.M)
    require(count == n == passed and skip == '0' and len(rows) == int(n), 'summary')
    require([int(x[0]) for x in rows] == list(range(1, int(n)+1)) and
            all(x[1] == n for x in rows), 'ordinal')
    units = sorted(key for _, _, binary, key in rows if binary == UNIT)
    ids = []
    for _, _, binary, key in rows:
        token = h((binary+'\0'+key).encode())
        vocabulary.setdefault(token, (len(vocabulary), binary))
        ids.append(vocabulary[token][0])
    text_keys = ''.join(k+': test\n' for k in units).encode()
    return dict(total=int(n), binaries=int(executables), passed=int(passed), skipped=int(skip),
                run_seconds=sec, ids=ids, sorted_unit_listing_sha256=h(text_keys),
                sorted_unit_listing_bytes=len(text_keys), published_log_sha256=h(raw))


def project(root):
    # Only the caller-supplied read-only projections are used.
    repo = root/'local388'
    before = root/'local359'/SUB
    stage = repo/SUB
    v = stage/'temporal_v2'
    t = stage/'typed_history'
    b = before/'typed_integration'
    require(h((repo/'index.json').read_bytes()) == INDEX, 'input delta')
    index = {k['path']: k for k in load(repo/'index.json')}
    selection = {p: m for p, m in index.items() if p.startswith((SUB+'/', 'codex-rs/hepta-neuron/src/'))}
    for path, item in selection.items():
        raw = (repo/path).read_bytes()
        require(git(raw) == item['sha'] and len(raw) == item['size'], 'reviewed blob')
    current = {p: dict(bytes=entry['size'], sha256=h((repo/p).read_bytes()), blob=entry['sha'])
               for p, entry in selection.items() if p.endswith('.rs')}
    c = load(stage/'validation/GIT_DELIVERY_STAGE_C.json')
    first = load(v/'FIRST_ATTEMPT.json')
    test = load(v/'TEST_RESULT.json')
    ops = load(v/'FIX_FMT_RESULT.json')
    hist = load(t/'VALIDATION_RESULT.json')
    status = load(t/'PROCESS_STATUS.json')
    sets = {}
    for name, source in [('first', v/'SOURCE_BEFORE_FIRST.json'),
                         ('tested', v/'SOURCE_BEFORE_TESTED.json'), ('final', v/'FINAL_SOURCE.json'),
                         ('tested_h', t/'TESTED_SOURCE.json'), ('final_h', t/'FINAL_SOURCE.json')]:
        doc = load(source)
        sets[name] = {'id': doc['source_set_sha256'], 'files': doc['files']}
    a, z = load(v/'SOURCE_BEFORE_FIRST.json'), load(v/'SOURCE_BEFORE_TESTED.json')
    require(a['base_commit'] == z['base_commit'] ==
            load(stage/'validation/GIT_DELIVERY_STAGE_B.json')['published_commit'], 'stage B')
    require(z['baseline'] == {k: v['sha256'] for k, v in a['files'].items()}, 'first to tested')
    require(len(a['baseline']) == first['baseline_verified_files'] == 37, 'preparation')
    require(c['source_identity'] == dict(pre_first=first['source_set_sha256'],
                tested=test['source_set_sha256'], final=ops['final_source_set_sha256']), 'C identities')
    require(c['source_identity'] == {key: sets[j]['id'] for key, j in
            [('pre_first','first'),('tested','tested'),('final','final')]}, 'C source sets')
    require(first['source_set_sha256'] == test['prior_source_set_sha256'] == z['prior_source_set_sha256']
            and ops['tested_source_set_sha256'] == test['source_set_sha256'], 'V2 linkage')
    require(test['sources_unchanged'] and first['sources_unchanged'] and hist['tested_source_unchanged'],
            'test window')
    require(hist['base_commit'] == c['merge_commit'] == c['readback']['main_sha'], 'C to history')
    require(hist['source_before'] == sets['tested_h']['files'] and
            hist['source_after'] == sets['final_h']['files'] and
            [hist[k+'_source_set_sha256'] for k in ('tested','final')] ==
            [sets[k]['id'] for k in ('tested_h','final_h')], 'history linkage')
    require(status['job_id'] == hist['job_id'] and status['exit_code'] == 0 and
            status['state'] == 'succeeded' and status['output_complete'], 'history status')
    require(not any([load(v/'FINAL_SOURCE.json')['tests_rerun_after_fix_fmt'],
                 load(t/'FINAL_SOURCE.json')['tests_after_fix_fmt'], ops['tests_rerun_after_fix_fmt'],
                 hist['tests_after_fix_fmt'], c['validation']['tests_after_fix_fmt']]), 'no rerun')
    require(first['commands'][1]['argv'] == hist['commands'][1]['argv'] and
            first['commands'][0]['argv'] == test['argv'] == hist['commands'][0]['argv'], 'commands')
    # Published streams have redactions. Match published bytes to the correct digest.
    meta = {}
    bodies = {}
    for source in (v, t):
        for name, row in load(source/'LOG_MANIFEST.json').items():
            compressed = (source/(row.get('public_gzip') or row['gzip_path'])).read_bytes()
            if 'gzip_sha256' in row:
                require(h(compressed) == row['gzip_sha256'], 'compressed')
            data = gzip.decompress(compressed)
            require((len(data),h(data)) == (row['public_bytes'],row['public_sha256']), 'published')
            bodies[name] = data
            meta[name] = {k:row[k] for k in ('public_bytes','public_sha256','raw_bytes','raw_sha256')}
    for item in (first,test,ops):
        for name, raw in item['logs'].items():
            require((raw['bytes'],raw['sha256']) == (meta[name]['raw_bytes'],meta[name]['raw_sha256']),
                    'manifest references raw digest')
    initial = bodies['temporal_v2_test_stderr.log']
    require(b'error[E0659]' in initial and b'    PASS [' not in initial and
            b'Starting ' not in initial, 'initial compile')
    old = load(b/'TEST_RESULT.json')['streams']['stderr']
    gz = (b/'typed_test_stderr.log.gz').read_bytes()
    baseline = gzip.decompress(gz)
    require(h(gz) == old['gzip_sha256'] and h(baseline) == old['published_sha256'] and
            len(baseline)==old['published_bytes'], 'prior observation')
    vocabulary = {}
    logs = [pass_rows(buf,vocabulary) for buf in [baseline,
            bodies['temporal_v2_corrected_test_stderr.log'], bodies['typed_history_test_stderr.log']]]
    reports = c['report_blobs']
    changed_reports = sorted(k.rsplit('/',1)[1] for k, pin in reports.items() if index[k]['sha'] != pin)
    # Confirm the producer and recorded outputs only, never execute the producer.
    cloud = load(v/'COLAB_EXECUTION.json')
    reference = load(v/'reference_result.json')
    require(h((v/'qualify_reference.py').read_bytes()) == cloud['source_sha256'], 'reference source')
    require(cloud['state'] == 'COLLECTED' and cloud['outcome']['compute_succeeded'] and
            not cloud['collected_missing_expected_artifacts'], 'reference status')
    require(reference == load(v/'colab_stdout.log'), 'numerical result')
    for f, data in cloud['collection_outputs'].items():
        body=(v/f).read_bytes()
        require((len(body),h(body))==(data['bytes'],data['sha256']), 'collection')
    rawvec = gzip.decompress((v/'reference_vectors.json.gz').read_bytes())
    for f, raw in [('reference_vectors.json',rawvec),('reference_result.json',(v/'reference_result.json').read_bytes())]:
        require(cloud['artifact_manifest'][f] == dict(size=len(raw),sha256=h(raw)), 'cloud manifest')
    require(h(rawvec)==reference['vectors']['sha256'], 'vector id')
    coll={k:reference[k] for k in ('boundary_cases','random_cases','all_integer_cases',
          'exact_rational_sequences','steps_per_sequence','extra_fraction_bits',
          'strict_contraction_claimed','continuous_time_error_included','rust_or_hia_execution_claimed')}
    coll.update(saved_vector_rows=len(json.loads(rawvec)['rows']),
                long_trace_max_steps=max(e['steps'] for e in reference['long_tau_observations']),
                artifact_manifest=cloud['artifact_manifest'],producer_sha256=cloud['source_sha256'])
    return dict(head_label=HEAD,index_sha256=INDEX,delta_paths=len(index),selected_blobs=len(selection),
            selected_bytes=sum(r['size'] for r in selection.values()),sets=sets,current=current,
            stage_B=a['base_commit'],stage_C=hist['base_commit'],stage_C_rust={e['path']:e['sha']for e in c['source_entries']},
            stage_C_report_count=len(reports),changed_reports=changed_reports,
            fmt=[ops['changed_paths'],hist['changed_by_fix_fmt']],post_fix_rerun=[False,False],
            initial_compile_E0659=True, exit_codes=[[i['exit_code']for i in first['commands']],
                    [test['exit_code']]+[i['exit_code']for i in ops['commands']],
                    [i['exit_code']for i in hist['commands']]],
            published=meta,logs=logs,keys=list(vocabulary),binaries=[b for _,b in vocabulary.values()],
            blockers=[blocked(p/'BLOCKERS.md')for p in (before,stage)],cloud=coll)


def audit(x):
    require(x['head_label']==HEAD and x['index_sha256']==INDEX, 'delta reference')
    sets = x['sets']
    for v in sets.values():
        require(fingerprint(v['files']) == v['id'], 'source set')
    files = {key:doc['files'] for key,doc in sets.items()}
    head = {k:{u:v[u] for u in ('sha256','bytes')} for k,v in x['current'].items()}
    combined = files['final'] | files['final_h']
    require(combined == head and len(head)==10, 'overlay')
    changed = difference(files['first'],files['tested'])
    require(len(changed)==3 and all(k.endswith('_tests.rs') for k in changed), 'first correction')
    require(x['exit_codes']==[[101,0],[0,0,0],[0,0,0,0]] and
            x['post_fix_rerun']==[False,False], 'stages')
    require([difference(files[p],files[q])for p,q in [('tested','final'),('tested_h','final_h')]]
            == [sorted(k) for k in x['fmt']], 'post test changes')
    matches = {}
    for phase, subset in files.items():
        matches[phase] = dict(id=sets[phase]['id'], bytes=sum(p['bytes'] for p in subset.values()),
            files=len(subset), matches=sum(head[k]==v for k,v in subset.items()))
    typed_diff=difference(head,files['final']|files['tested_h'])
    mixed = sorted(set(files['final']) & set(files['final_h']))
    require(len(typed_diff)==len(mixed)==1, 'history change')
    require([k for k,p in x['stage_C_rust'].items() if x['current'][k]['blob']!=p] == mixed, 'C drift')
    require(len(x['changed_reports'])==4 and x['stage_C_report_count']==34, 'report count')
    require(len(x['keys'])==len(set(x['keys']))==len(x['binaries'])==363, 'test vocabulary')
    tests=[]
    previous=set()
    for record in x['logs']:
        ids=set(record['ids'])
        require(len(ids)==len(record['ids'])==record['total']==record['passed'] and not record['skipped'],
                'test record')
        bins=Counter(x['binaries'][i]for i in ids)
        require(previous<=ids and all(x['binaries'][i]==UNIT for i in ids-previous if previous), 'set inclusion')
        tests.append(dict(total=len(ids),units=bins[UNIT],integration=len(ids)-bins[UNIT],
            new_keys=len(ids-previous),removed_keys=len(previous-ids),key_groups=len(bins),
            reported_binaries=record['binaries'],runner_seconds=record['run_seconds'],
            sorted_unit_listing_sha256=record['sorted_unit_listing_sha256']))
        previous=ids
    require([v['total'] for v in tests]==[348,361,363] and
            [v['units'] for v in tests]==[329,342,344],'test denominators')
    old,now=x['blockers']
    require(len(old)==len(now)==15 and set(old)==set(now), 'blocker inventory')
    changed_rows = {k:[i+1 for i,(p,q) in enumerate(zip(old[k],now[k])) if p!=q]for k in difference(old,now)}
    require(sorted(changed_rows)==['LEARN-01','NUM-01','SCI-02','SCI-03'],'explicit changes')
    ref=x['cloud']
    require(ref['boundary_cases']+ref['random_cases']==ref['all_integer_cases']==53822 and
            ref['boundary_cases']==ref['saved_vector_rows']==3822, 'sample count')
    streams=list(x['published'].values())
    for rec in x['logs'][1:]:
        require(sum(s['public_sha256']==rec['published_log_sha256']for s in streams)==1,'pass log')
    return dict(head=HEAD,observed_index_paths=x['delta_paths'],verified_blobs=x['selected_blobs'],
        verified_blob_bytes=x['selected_bytes'],stage_B=x['stage_B'],stage_C=x['stage_C'],
        stage_C_report_ids_matching=x['stage_C_report_count']-len(x['changed_reports']),
        first_to_tested_changes=changed, post_test_changes=[sorted(r) for r in x['fmt']],
        post_fix_test_reruns=x['post_fix_rerun'], matches_to_head=matches,
        later_replacement=mixed, composed_history_tested_delta=typed_diff,
        composed_final=dict(files=len(head), bytes=sum(r['bytes']for r in head.values()),
                            source_set_sha256=fingerprint(head)),
        exit_codes=x['exit_codes'], key_sets=tests, historical_key_union=len(previous),
        published_log_count=len(streams), published_bytes=sum(s['public_bytes']for s in streams),
        raw_bytes_recorded=sum(s['raw_bytes']for s in streams),
        streams_changed_by_redaction=sum(s['raw_sha256']!=s['public_sha256']for s in streams),
        retained_blocker_ids=len(now), blocker_changed_columns_after_id=changed_rows,
        reference=dict(cases=ref['all_integer_cases'], exported_rows=ref['saved_vector_rows'],
            exact_sequences=ref['exact_rational_sequences'], exact_steps_per_sequence=ref['steps_per_sequence'],
            longest_reported_steps=ref['long_trace_max_steps'], rust_or_hia=ref['rust_or_hia_execution_claimed']))


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--project':
        data=project(Path(sys.argv[2]))
        audit(data)
        print(json.dumps(data,sort_keys=True,separators=(',',':')))
    else:
        require(len(sys.argv)==1,'usage: verify.py [--project PATH]')
        require(h((HERE/'facts.json').read_bytes())==FACTS, 'projection identity')
        print(json.dumps(audit(load(HERE/'facts.json')),indent=2,sort_keys=True))
