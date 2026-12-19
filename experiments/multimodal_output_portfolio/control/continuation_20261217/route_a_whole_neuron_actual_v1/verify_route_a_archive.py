#!/usr/bin/env python3
"""Independent data-only ZIP/JSON/XML/hash audit; never loads archived code."""
import collections
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile
import zlib
from xml.etree import ElementTree as ET

ZIP = Path('/workspace/scratch/722d298732ac/ndu_data_checks/ndu_route_a_neuron_50461949445.zip')
OUT = Path(__file__).parent
SOURCE = 'fb486b6ae05b0fca18f63914ab0960d9a5977bbf'
TREE = '38f952f06ba1013f982650f7ca23da8ef94f9914'
EVENT = '9da74f18f48a94dda269aa84523d6ff32e26a1fe'
BASE = 'd583413ebc4cbffbf8154f9388ebc2dd7ac7eb0a'
STAGES = ['before_test', 'after_test', 'after_fix', 'after_fmt', 'final']
CHECKS = []


def check(group, name, ok, detail=None):
    row = {'group': group, 'name': name, 'passed': bool(ok)}
    if detail is not None:
        row['detail'] = detail
    CHECKS.append(row)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def strict_json(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError('duplicate JSON key: ' + k)
            d[k] = v
        return d
    def constant(s):
        raise ValueError('nonfinite JSON: ' + s)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def save_json(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     indent=2, allow_nan=False) + '\n', encoding='utf-8')


def safe_name(s):
    p = PurePosixPath(s)
    return bool(s) and not p.is_absolute() and '..' not in p.parts and str(p) == s and '\\' not in s


def tree_rows(raw, sized):
    if raw and not raw.endswith(b'\0'):
        raise ValueError('incomplete tree NUL record')
    rows = {}
    for item in raw.split(b'\0'):
        if not item:
            continue
        header, name = item.split(b'\t', 1)
        a = header.decode().split()
        if len(a) != (4 if sized else 3) or name.decode() in rows:
            raise ValueError('tree record shape/duplicate')
        row = {'mode': a[0], 'kind': a[1], 'git_blob': a[2]}
        if sized:
            row['bytes'] = int(a[3]) if a[3] != '-' else None
        rows[name.decode()] = row
    return rows


def nul_names(raw):
    if raw and not raw.endswith(b'\0'):
        raise ValueError('incomplete path NUL list')
    return [s.decode() for s in raw.split(b'\0') if s]


def reconstruct_patch(raw, originals, group):
    """Apply ordinary unified hunks to bytes in memory, never invokes git/apply."""
    reconstructed, changes = dict(originals), []
    lines = raw.splitlines(keepends=True)
    starts = [i for i, s in enumerate(lines) if s.startswith(b'diff --git ')] + [len(lines)]
    check(group, 'patch has only complete file sections', not raw or starts[0] == 0)
    for start, end in zip(starts, starts[1:]):
        block = lines[start:end]
        m = re.fullmatch(rb'diff --git a/(.+) b/(.+)\n', block[0])
        if not m or m[1] != m[2]:
            raise ValueError('unexpected patch rename/path')
        name = m[1].decode()
        check(group, 'patch path ' + name, safe_name(name) and name in originals)
        index = re.fullmatch(rb'index ([0-9a-f]{40})\.\.([0-9a-f]{40}) 100644\n', block[1])
        if not index or block[2] != b'--- a/' + m[1] + b'\n' or block[3] != b'+++ b/' + m[1] + b'\n':
            raise ValueError('unexpected patch metadata')
        before = originals[name].splitlines(keepends=True)
        output, old_cursor, i, hunks, additions, deletions = [], 0, 4, 0, 0, 0
        while i < len(block):
            hunk = re.match(rb'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', block[i])
            if not hunk:
                raise ValueError('unexpected hunk header')
            os, oc, ns, nc = [int(v) for v in (hunk[1], hunk[2] or b'1', hunk[3], hunk[4] or b'1')]
            old_start = os - 1 if oc else os
            if old_start < old_cursor:
                raise ValueError('overlapping old hunks')
            output.extend(before[old_cursor:old_start])
            if len(output) != (ns - 1 if nc else ns):
                raise ValueError('new hunk offset')
            old_cursor, seen_old, seen_new, i = old_start, 0, 0, i + 1
            while i < len(block) and not block[i].startswith(b'@@ '):
                line = block[i]
                if line[:1] not in (b' ', b'+', b'-'):
                    raise ValueError('unsupported hunk line')
                payload = line[1:]
                if i + 1 < len(block) and block[i + 1].startswith(b'\\ No newline at end of file'):
                    payload = payload[:-1] if payload.endswith(b'\n') else payload
                    i += 1
                if line[:1] in (b' ', b'-'):
                    if old_cursor >= len(before) or before[old_cursor] != payload:
                        raise ValueError('hunk context/deletion mismatch: ' + name)
                    old_cursor += 1
                    seen_old += 1
                if line[:1] in (b' ', b'+'):
                    output.append(payload)
                    seen_new += 1
                additions += line[:1] == b'+'
                deletions += line[:1] == b'-'
                i += 1
            if (seen_old, seen_new) != (oc, nc):
                raise ValueError('hunk count mismatch')
            hunks += 1
        output.extend(before[old_cursor:])
        rebuilt = b''.join(output)
        check(group, 'old index ' + name, identity(originals[name])['git_blob'] == index[1].decode())
        check(group, 'new index ' + name, identity(rebuilt)['git_blob'] == index[2].decode())
        reconstructed[name] = rebuilt
        changes.append({'path': name, 'before': identity(originals[name]), 'after': identity(rebuilt),
                        'hunks': hunks, 'added_lines': additions, 'deleted_lines': deletions})
    return reconstructed, changes


def main():
    raw_zip = ZIP.read_bytes()
    check('archive', 'fixed ZIP bytes', len(raw_zip) == 17797414)
    check('archive', 'fixed ZIP SHA256', hashlib.sha256(raw_zip).hexdigest() == '64864f042bab06a2af9321aa799b2e572fbc2cb625cdf08d5cf46db726fd295a')
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as z:
        info = z.infolist()
        names = [v.filename for v in info]
        check('archive', '1856 unique regular members', len(names) == len(set(names)) == 1856)
        check('archive', 'expanded bytes', sum(v.file_size for v in info) == 41098841)
        content, identities = {}, {}
        for entry in info:
            name = entry.filename
            check('archive_member', name + ': path/mode', safe_name(name) and not entry.is_dir() and
                  not stat.S_ISLNK(entry.external_attr >> 16) and not entry.flag_bits & 1)
            raw = z.read(entry)
            check('archive_member', name + ': full CRC/length', len(raw) == entry.file_size and zlib.crc32(raw) & 0xffffffff == entry.CRC)
            content[name] = raw
            identities[name] = identity(raw)
        check('archive', 'full member read completed', len(content) == 1856)
    manifest = strict_json(content['gate/artifact_manifest.json'])
    indexed = {'gate/' + p for p in manifest['files']}
    expected_outer = {'setup/rustup.stderr', 'setup/rustup.stdout', 'workflow_context.json', 'workflow_metadata.sha256', 'workflow_steps.json'}
    check('manifest', 'exact 1850 indexed + manifest + five outer files', len(indexed) == 1850 and
          set(content) == indexed | expected_outer | {'gate/artifact_manifest.json'})
    for name, pin in manifest['files'].items():
        check('manifest', name, pin == identities['gate/' + name])
    receipt = strict_json(content['gate/execution_receipt.json'])
    run_name = next(n for n in content if n.startswith('gate/engineering/') and n.endswith('/RUN_ACTIONS.json'))
    cfg = strict_json(content[run_name])
    check('binding', 'source/tree/base', (cfg['source_commit'], cfg['source_tree'], cfg['base_commit']) == (SOURCE, TREE, BASE))
    check('binding', 'receipt source/tree/base/event', tuple(receipt[k] for k in ('source_commit', 'source_tree', 'format_base', 'engineering_event_sha')) == (SOURCE, TREE, BASE, EVENT))
    pins = {p['path']: {k:v for k,v in p.items() if k != 'path'} for p in cfg['pins']}
    check('pins', '282 unique source pins/6187333 bytes', len(pins) == len(cfg['pins']) == cfg['selected_source_pin_count'] == 282 and sum(p['bytes'] for p in pins.values()) == cfg['selected_source_pin_bytes'] == 6187333)
    originals = {p:content['gate/source/' + p] for p in pins}
    check('pins', 'exact archived original source set', {'gate/source/' + p for p in pins} == {p for p in content if p.startswith('gate/source/')})
    for p, pin in pins.items():
        check('pins', p, pin == identities['gate/source/' + p])
    eng = {p['path']:{k:v for k,v in p.items() if k != 'path'} for p in cfg['engineering_sources']}
    for p, pin in eng.items():
        check('engineering', p, pin == identities['gate/engineering/' + p])
    expected_verified = [{'scope':s, 'path':p, **v} for s,d in [('source',pins),('engineering',eng)] for p,v in d.items()]
    check('pins', 'all 284 verified pins equal actual identities', receipt['verified_pins'] == expected_verified)
    alltree = tree_rows(content['gate/logs/14_complete_source_tree.stdout'], True)
    pt = tree_rows(content['gate/logs/15_source_pinned_tree.stdout'], False)
    et = tree_rows(content['gate/logs/16_engineering_pinned_tree.stdout'], False)
    check('trees', 'source pinned tree exact set/hash', set(pt) == set(pins) and all(pt[p]['kind']=='blob' and pt[p]['git_blob']==pins[p]['git_blob'] for p in pins))
    expected_eng_tree = dict(eng)
    expected_eng_tree[run_name[len('gate/engineering/'):]] = identities[run_name]
    check('trees', 'engineering pinned tree exact set/hash', set(et) == set(expected_eng_tree) and all(et[p]['kind']=='blob' and et[p]['git_blob']==v['git_blob'] for p,v in expected_eng_tree.items()))
    for p,pin in pins.items():
        check('trees', p, p in alltree and alltree[p]['kind']=='blob' and alltree[p]['git_blob']==pin['git_blob'] and alltree[p]['bytes']==pin['bytes'])
    neuron = {p:v for p,v in alltree.items() if p.startswith('codex-rs/hepta-neuron/')}
    unpinned_neuron = sorted(p[len('codex-rs/hepta-neuron/'):] for p in neuron if p not in pins)
    check('trees', 'complete Neuron 134/105 Rust/131 selected + three named Markdown', len(neuron)==134 and sum(p.endswith('.rs') for p in neuron)==105 and len(set(neuron)&set(pins))==131 and unpinned_neuron==sorted(cfg['full_neuron_subtree']['tree_identified_unpinned_markdown']))
    diff_names = nul_names(content['gate/logs/17_full_tree_diff.stdout'])
    check('trees', 'complete base diff ten paths/five Rust', len(diff_names)==len(set(diff_names))==10 and set(diff_names)==set(cfg['all_changed_paths']) and {p for p in diff_names if p.endswith('.rs')}==set(cfg['changed_rust']) and len(cfg['changed_rust'])==5)
    check('trees', 'compile include inputs present', all(p in pins for p in cfg['required_compile_input_paths']))
    commands = []
    expected_labels = ['python','just','rustc','cargo','nextest','clippy','rustfmt','git','event_head','source_head','source_tree','base_ancestor','base_distance','sparse_scope','complete_source_tree','source_pinned_tree','engineering_pinned_tree','full_tree_diff']
    for stage in STAGES:
        if stage == 'after_test': expected_labels.append('just_test')
        if stage == 'after_fix': expected_labels.append('just_fix')
        if stage == 'after_fmt': expected_labels.append('just_fmt')
        expected_labels += [stage+'_'+s for s in ['head','patch','status','names','untracked']]
    check('commands', 'exact 46 recorded commands', len(receipt['commands'])==len(expected_labels)==46 and [r['label'] for r in receipt['commands']]==expected_labels)
    for i,label in enumerate(expected_labels):
        p='gate/logs/%02d_%s' % (i,label)
        row=strict_json(content[p+'.json'])
        check('command', label+': original JSON equals receipt row', row==receipt['commands'][i])
        check('command', label+': completed0 absent group no timeout', row['state']=='completed' and row['exit_code']==0 and row['group_absent'] is True and not row.get('timed_out') and 'error' not in row)
        check('command', label+': finite time and bounded deadline', all(math.isfinite(row[k]) for k in ['start_unix','elapsed_seconds','timeout_seconds']) and 0<=row['elapsed_seconds']<=row['timeout_seconds']+2 and 0<row['timeout_seconds']<= {'just_test':1800,'just_fix':600,'just_fmt':120}.get(label,30))
        for s in ['stdout','stderr']:
            check('command', label+': '+s+' exact raw identity', row[s]==dict(identities[p+'.'+s],path=p[len('gate/'):]+'.'+s))
        if i: check('command', label+': starts after preceding command', row['start_unix']>=commands[-1]['start_unix']+commands[-1]['elapsed_seconds']-0.002)
        commands.append(row)
    bylabel={r['label']:r for r in commands}
    for phase in ['just_test','just_fix','just_fmt']:
        check('command', phase+': receipt phase exactly original', receipt['phases'][phase]==bylabel[phase])
    check('commands', 'exact whole crate test argv', bylabel['just_test']['argv'][1:]==['test','--locked','-p','codex-hepta-neuron','--success-output','immediate'])
    check('commands', 'exact scoped fix and base fmt argv', bylabel['just_fix']['argv'][1:]==['fix','-p','codex-hepta-neuron'] and bylabel['just_fmt']['argv'][1:]==['fmt','--base',BASE])
    check('commands', 'one test then fix then fmt, no later test', [r['label'] for r in commands if r['label'] in ('just_test','just_fix','just_fmt')]==['just_test','just_fix','just_fmt'] and receipt['gate_command_replays']==0)
    scalar_outputs={'event_head':EVENT,'source_head':SOURCE,'source_tree':TREE,'base_distance':'1'}
    for label,value in scalar_outputs.items():
        check('commands', label+': actual stdout binding', content['gate/'+bylabel[label]['stdout']['path']].decode().strip()==value)
    check('commands','sparse full workspace scopes',set(content['gate/'+bylabel['sparse_scope']['stdout']['path']].decode().splitlines())=={'.cargo','codex-rs','docs','scripts'})
    snapshots, stage_changes = {}, {}
    for stage in STAGES:
        prefix='gate/stages/'+stage+'/'
        snap=strict_json(content[prefix+'snapshot.json'])
        check('snapshot',stage+': JSON exactly receipt',snap==receipt['snapshots'][stage])
        check('snapshot',stage+': exact 282 paths',set(snap['files'])==set(pins) and {p[len(prefix+'files/'):] for p in content if p.startswith(prefix+'files/')}==set(pins))
        changed=[]
        for p in pins:
            after=identities[prefix+'files/'+p]
            check('snapshot_file',stage+': '+p,snap['files'][p]=={'before':pins[p],'after':after})
            if after!=pins[p]:changed.append(p)
        patch=content[prefix+'source.patch'];status=content[prefix+'status.nul']
        check('snapshot',stage+': patch original identity',snap['patch']==identity(patch))
        for suffix,raw in [('patch',patch),('status',status)]:
            check('snapshot',stage+': '+suffix+' equals command stdout',raw==content['gate/'+bylabel[stage+'_'+suffix]['stdout']['path']])
        tracked=nul_names(content['gate/'+bylabel[stage+'_names']['stdout']['path']]);untracked=nul_names(content['gate/'+bylabel[stage+'_untracked']['stdout']['path']])
        check('snapshot',stage+': actual changed/untracked names',sorted(changed)==sorted(tracked)==sorted(snap['tracked_changed']) and untracked==snap['untracked']==[])
        status_rows=[v.decode() for v in status.split(b'\0') if v]
        check('snapshot',stage+': status exact modifications',sorted(status_rows)==sorted(' M '+p for p in changed))
        check('snapshot',stage+': flags follow bytes',snap['pinned_bytes_unchanged']==(not changed) and snap['worktree_clean']==(not status) and snap['allowed_fix_scope']==all(p.startswith('codex-rs/hepta-neuron/src/') and p.endswith('.rs') for p in changed))
        check('snapshot',stage+': head preserved',content['gate/'+bylabel[stage+'_head']['stdout']['path']].decode().strip()==SOURCE)
        rebuilt, changes=reconstruct_patch(patch,originals,'patch_'+stage)
        check('snapshot',stage+': every unified hunk reconstructs every file',all(rebuilt[p]==content[prefix+'files/'+p] for p in pins))
        check('snapshot',stage+': file and aggregate size limits',max(snap['files'][p]['after']['bytes'] for p in pins)<=8*1024**2 and sum(snap['files'][p]['after']['bytes'] for p in pins)<=64*1024**2)
        snapshots[stage]={'changed':sorted(changed),'patch':identity(patch),'file_bytes':sum(snap['files'][p]['after']['bytes'] for p in pins),'worktree_clean':snap['worktree_clean']}
        stage_changes[stage]=changes
    check('snapshot','before and after test exact original',not snapshots['before_test']['changed'] and not snapshots['after_test']['changed'])
    check('snapshot','after fmt and final exact every byte',all(content['gate/stages/after_fmt/files/'+p]==content['gate/stages/final/files/'+p] for p in pins) and content['gate/stages/after_fmt/source.patch']==content['gate/stages/final/source.patch'])
    check('snapshot','postprocessed remains explicitly untested',receipt['postprocessed_content_tested'] is False and receipt['patch_requires_review'] is True and receipt['final_worktree_clean'] is False)
    xml=ET.fromstring(content['gate/junit.xml']);cases=list(xml.iter('testcase'));suites=list(xml.iter('testsuite'))
    counts=collections.Counter(c.get('classname') for c in cases)
    casekeys=[(c.get('classname'),c.get('name')) for c in cases]
    check('junit','320 unique cases and six suites',len(cases)==len(set(casekeys))==320 and len(suites)==6)
    check('junit','no failure error skip or rerun nodes',set(n.tag for n in xml.iter())=={'testsuites','testsuite','testcase'})
    check('junit','root count matches raw cases',int(xml.get('tests'))==len(cases) and all(int(xml.get(k))==0 for k in ['skipped','failures','errors']))
    for suite in suites:
        children=list(suite.iter('testcase'))
        check('junit',suite.get('name')+': suite exact counts',int(suite.get('tests'))==len(children)==counts[suite.get('name')] and all(c.get('classname')==suite.get('name') for c in children) and all(int(suite.get(k))==0 for k in ['skipped','failures','errors']))
    for c in cases:
        check('junit_case',c.get('classname')+'::'+c.get('name'),not list(c) and math.isfinite(float(c.get('time'))) and float(c.get('time'))>=0)
    jr=receipt['junit']
    check('junit','receipt XML identity and all binary counts',all(jr[k]==identities['gate/junit.xml'][k] for k in ['bytes','sha256','git_blob']) and jr['observed_testcases']==320 and jr['observed_by_binary']==dict(counts))
    required=[]
    bindings={(v['binary'],v['name']):v['matches'] for v in cfg['required_test_source_bindings']}
    for binary, names in cfg['required_tests'].items():
        for name in names:
            match=[c for c in cases if c.get('classname')==binary and (c.get('name')==name or c.get('name','').endswith('::'+name))]
            leaf=[c for c in cases if c.get('classname')==binary and c.get('name','').split('::')[-1]==name.split('::')[-1]]
            check('required',binary+'::'+name+': unique exact/suffix and producer leaf',len(match)==len(leaf)==1 and match[0] is leaf[0])
            check('required',binary+'::'+name+': receipt exact attributes',len(match)==1 and jr['required_tests'][binary+'::'+name]==match[0].attrib)
            source_rows=bindings[(binary,name)]
            for row in source_rows:
                p=row['path'];pattern=rb'\bfn\s+'+re.escape(name.split('::')[-1].encode())+rb'\s*\('
                check('required_source',p+': '+name,p in pins and row['git_blob']==pins[p]['git_blob'] and len(re.findall(pattern,originals[p]))==1)
            required.append({'binary':binary,'required':name,'actual':match[0].attrib if len(match)==1 else None,'source_bindings':source_rows})
    check('required','all 26 fixed requirements with 26 source bindings',len(required)==len(bindings)==cfg['required_test_count']==26)
    testlog=content['gate/logs/23_just_test.stderr'].decode()
    passes=re.findall(r'^\s*PASS\s+\[\s*([0-9.]+)s\]\s+\(\s*(\d+)/(\d+)\)\s+(\S+)\s+(.+)$',testlog,re.M)
    check('test_log','320 PASS lines exactly XML identities/order sequence',len(passes)==320 and [(int(p[1]),int(p[2])) for p in passes]==[(i,320) for i in range(1,321)] and {(p[3],p[4]) for p in passes}==set(casekeys))
    check('test_log','whole-run zero-skip summary and six binaries',bool(re.search(r'^\s*Starting 320 tests across 6 binaries\s*$',testlog,re.M)) and bool(re.search(r'^\s*Summary\s+\[\s*15\.269s\] 320 tests run: 320 passed, 0 skipped\s*$',testlog,re.M)))
    fail_lines=re.findall(r'^\s*(?:FAIL|RETRY|SKIP|TIMEOUT|ABORT|FLAKY|CANCELLED)\b.*$',testlog,re.M)
    check('test_log','no observed failure/retry/skip status lines',not fail_lines)
    check('test_log','repository retry policy not overridden by assertion',b'retries = 1' in originals['codex-rs/.config/nextest.toml'] and jr['repository_retry_policy_unchanged'] is True and jr['all_attempts_success_claimed'] is False)
    warnings=[line for line in testlog.splitlines() if line.startswith(('warning:','error:'))]
    context=strict_json(content['workflow_context.json']);steps=strict_json(content['workflow_steps.json'])
    check('outer','exact workflow context',context=={'sha':EVENT,'run_id':'50461949445','run_attempt':'1','source_commit':SOURCE,'format_base':BASE})
    check('outer','six setup/gate outcomes success',set(steps)=={'engineering','source','python','tools','rust','gate'} and all(v['outcome']==v['conclusion']=='success' for v in steps.values()))
    for line in content['workflow_metadata.sha256'].decode().splitlines():
        sha,path=line.split(None,1);name=PurePosixPath(path.strip()).name
        check('outer','metadata hash '+name,identities[name]['sha256']==sha)
    check('receipt','all success flags but no scientific/production assertion',all(receipt[k] is True for k in ['gate_passed','tests_passed','test_source_unchanged','fix_exit_zero','fmt_exit_zero','final_capture_complete','allowed_fix_scope']) and all(receipt[k] is False for k in ['scientific_trial','production_authority','physical_memory_or_aggregate_cpu_limit_claimed','postprocessed_content_tested']))
    check('receipt','aggregate CPU exactly reported self plus reaped children',receipt['aggregate_reaped_cpu_seconds']==sum(v['user_cpu_seconds']+v['system_cpu_seconds'] for v in receipt['usage_before_publication'].values()))
    check('receipt','one CPU build/test configuration and private short temp',all(receipt['environment'][k]=='1' for k in ['CARGO_BUILD_JOBS','NEXTEST_TEST_THREADS','RUST_TEST_THREADS']) and receipt['temporary_directory']['mode']=='0o700' and receipt['temporary_directory']['path'].startswith('/tmp/ht-') and len(receipt['temporary_directory']['path'].encode())<=24)
    results={'schema':'hepta.route_a.ci.independent_archive_reception.v1','archive':identity(raw_zip),
             'run_id':50461949445,'job_id':155703320437,'artifact_id':17299893785,'source_commit':SOURCE,'source_tree':TREE,'event':EVENT,'base':BASE,
             'archive_members':len(content),'expanded_bytes':sum(len(b) for b in content.values()),'indexed_members':len(indexed),
             'junit':{'identity':identities['gate/junit.xml'],'cases':len(cases),'by_binary':dict(counts),'required':required,'failed_or_retried_status_lines':fail_lines,'warning_lines':warnings},
             'source_pins':len(pins),'source_bytes':sum(v['bytes'] for v in pins.values()),'full_neuron_subtree':cfg['full_neuron_subtree'],
             'snapshots':snapshots,'patch_reconstruction':stage_changes,'commands':commands,'usage':receipt['usage_before_publication'],
             'aggregate_reaped_cpu_seconds':receipt['aggregate_reaped_cpu_seconds'],'pre_publication_elapsed_seconds':receipt['pre_publication_elapsed_seconds'],
             'tests_apply_to_original_source_only':True,'postprocessed_content_tested':False,'final_patch_requires_review':True,
             'candidate_or_science_executed_by_receiver':False,'H_called_by_receiver':False,'refs_mutated':False,
             'check_count':len(CHECKS),'passed_checks':sum(r['passed'] for r in CHECKS),'failed_checks':[r for r in CHECKS if not r['passed']],
             'check_counts_by_group':dict(collections.Counter(r['group'] for r in CHECKS))}
    save_json('CHECKS.json',CHECKS)
    save_json('RESULT.json',results)
    save_json('MEMBER_IDENTITIES.json',identities)
    save_json('JUNIT_CASES.json',[dict(c.attrib) for c in cases])
    save_json('SOURCE_PINS.json',cfg['pins'])
    selected=['gate/execution_receipt.json','gate/junit.xml','gate/artifact_manifest.json',run_name,
              'gate/logs/23_just_test.json','gate/logs/23_just_test.stderr','gate/logs/29_just_fix.json','gate/logs/29_just_fix.stderr',
              'gate/logs/35_just_fmt.json','gate/stages/after_fix/source.patch','gate/stages/final/source.patch',
              'workflow_context.json','workflow_steps.json','workflow_metadata.sha256']
    selected += ['gate/stages/'+s+'/snapshot.json' for s in STAGES]
    selection={}
    for i,name in enumerate(selected):
        leaf='%02d_'%i+name.rsplit('/',1)[-1]
        (OUT/'originals').mkdir(exist_ok=True)
        (OUT/'originals'/leaf).write_bytes(content[name])
        selection[leaf]={'archive_path':name,**identities[name]}
    save_json('SELECTED_ORIGINALS.json',selection)
    print(json.dumps({'checks':len(CHECKS),'passed':results['passed_checks'],'failures':results['failed_checks'],
                      'junit_cases':len(cases),'required':len(required),'snapshot_changes':{s:v['changed'] for s,v in snapshots.items()},
                      'audit_directory':str(OUT)},ensure_ascii=False))
    return 1 if results['failed_checks'] else 0


if __name__=='__main__':
    raise SystemExit(main())
