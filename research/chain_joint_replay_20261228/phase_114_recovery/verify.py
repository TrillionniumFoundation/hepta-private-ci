#!/usr/bin/env python3
"""Offline checks for the independent test fixtures. No test runs or DB writes."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT = '27cba21f2ffaff819e9c195f1ddf8b6f4e266fb3'
COMMON = 'trillionnium/crates/trnm-data-availability/src/cell/'
OWNER = 'trillionnium/crates/trnm-pon-node/src/store/storage_service/'
LATE = 'cell::archive::tests::late_catalog_commit_reopens_pending_intent_without_reserving_or_charging_again'
NEAR = 'cell::archive::tests::reservation_reuses_only_the_current_catalog_audit'
FUNDED = 'store::storage_service::tests::release::funded_catalog_late_commit_does_not_open_effects_on_fresh_inspection'
OLD = 'cell::archive::tests::partial_physical_reservation_keeps_complete_pending_root_across_restart'
PINS = {
    'public': ('4bb549babbc13c9cf304a74bd439e519ba20fda3', '40887d99ecf798881c75132acaad496bae0f1b94aa30e10bc01242996fc85241'),
    'initial': ('34a584c8f3787117754ed56d1da15941a5c06a53', '7b42e9bc61e898b56ea1e7db0c51f5742f9a2bc7add466535c7abe90209701ca'),
    'owner': ('86f429db6686090953c6e00f2ef4838f91195fdb', '370dd8ade42d03ff4a6f23dce5f8c2709727fd57b8a6dc86ce10310598b50f9c'),
}
LOCK = '86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'


def need(value, msg):
    if not value:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def obj(kind, data):
    return hashlib.sha1(f'{kind} {len(data)}\0'.encode() + data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def tree(proof, files):
    # Expand only the ancestor paths named in this proof. All siblings are
    # retained verbatim, including the hash of the large evidence subtree.
    used = set()
    seen = set()
    def walk(at):
        seen.add(at)
        chunks = []
        entries = proof[at]
        for name, (mode, old) in sorted(entries.items(), key=lambda x:x[0] + ('/' if x[1][0]=='40000' else '')):
            path = (at + '/' + name).lstrip('/')
            digest = old
            if mode == '40000' and path in proof:
                digest = walk(path)
                if not files:
                    need(old == digest, 'linked directory ' + path)
            if path in files:
                need(mode == '100644', path)
                used.add(path)
                digest = files[path]
            chunks.append((mode + ' ' + name + '\0').encode() + bytes.fromhex(digest))
        return obj('tree', b''.join(chunks))
    result = walk('')
    need(used == set(files) and seen == set(proof), 'tree coverage')
    return result


def project(kind):
    folder = ROOT if kind == 'public' else ROOT / kind
    records = folder / 'records'
    config = read(records / 'setup.json')
    candidate = read(records / 'candidate.json')
    proof = read(records / 'tree-proof.json')
    expected, patch_sha = PINS[kind]
    need(config['stage_zero']==41915 and config['copied']==5693 and config['git_index_independent'], 'source population')
    need(config['preflight']==candidate['fmt']==candidate['staged']=='PASS', 'preflight')
    need(config['parent']==tree(proof,{})==PARENT, 'parent tree')
    need(candidate['clean_target'] and candidate['lock_sha256']==LOCK, 'target/lock')
    patch = folder / ('owner-fixture.patch' if kind=='owner' else 'recovery.patch')
    need(sha(patch.read_bytes())==patch_sha==candidate['patch_sha256']==sha((records/'recovery.patch').read_bytes()), 'patch')
    names = {COMMON+'archive.rs', COMMON+'archive_tests.rs'}
    if kind == 'owner':
        names = {COMMON+'archive.rs', OWNER+'release.rs', OWNER+'release_tests.rs'}
        need(candidate['rustflags']=='--check-cfg=cfg(trnm_archive_commit_fixture) --cfg=trnm_archive_commit_fixture', 'dedicated observer')
    need(set(candidate['source'])==set(candidate['edited'])==names, 'paths')
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            original = ROOT/'parent'/name if name.startswith(COMMON) else records/Path(name).name
            raw = original.read_bytes()
            need(obj('blob',raw)==candidate['source'][name], 'source ' + name)
            need(proof[str(Path(name).parent)][Path(name).name]==['100644',obj('blob',raw)], 'tree input')
            dest = Path(tmp)/name
            dest.parent.mkdir(exist_ok=True,parents=True)
            dest.write_bytes(raw)
        subprocess.run(['git','apply','--whitespace=error',str(patch)],cwd=tmp,check=True)
        for name in names:
            raw = (Path(tmp)/name).read_bytes()
            need(obj('blob',raw)==candidate['edited'][name] and raw==(folder/'source'/name).read_bytes(), 'patched source')
        subprocess.run(['git','apply','--check','--reverse',str(patch)],cwd=tmp,check=True)
    need(tree(proof,candidate['edited'])==candidate['working_tree']==expected, 'candidate tree')
    if kind != 'owner':
        old = (ROOT/'parent'/COMMON/'archive_tests.rs').read_bytes()
        new = (folder/'source'/COMMON/'archive_tests.rs').read_bytes()
        need(new.startswith(old) and new.count(b'#[test]')==old.count(b'#[test]')+1,'preserved old selectors')
        if kind == 'public':
            note = b'#[ignore = "requires reaching the real catalog COMMIT within the original 100 ms budget"]\n'
            need(new.count(note)==1 and new.replace(note,b'')==(ROOT/'initial/source'/COMMON/'archive_tests.rs').read_bytes(),'only opt-in')
        need(proof[COMMON[:-1]]['retention.rs'][1]==obj('blob',(ROOT/'parent'/COMMON/'retention.rs').read_bytes()),'unchanged physical storage')
    else:
        for file in ('trillionnium/crates/trnm-service-settlement/src/native_budget.rs','trillionnium/crates/trnm-pon-node/src/store/storage_service.rs'):
            need(proof[str(Path(file).parent)][Path(file).name][1]==obj('blob',(records/Path(file).name).read_bytes()), 'external owner')
    return records,candidate


def prior(check_logs):
    data=(ROOT/'prior-directories.jsonl').read_bytes()
    need(sha(data)=='84a91d3159a58a0a2f9499355b606d61b52e35307d3bdc77f5a3264a1b982406', 'directory observation')
    observations=[json.loads(row) for row in data.splitlines()]
    need(len(observations)==2, 'prior count')
    for n,k in enumerate('AB'):
        row=observations[n]
        need(row['arm']==k and row['exists'] and row['entries']==0 and row['exit_code']==101 and row['relative_tmpdir']==f'tmp/call-{n}-{k}', 'old temporary directory')
        if check_logs:
            archive=ROOT.parent/'archive-window/diagnostic'
            entry=read(archive/f'read-{n}-{k}.json')
            blob=(archive/entry['name']).read_bytes()
            need(sha(blob)==entry['sha256']==row['native_log_sha256'] and entry['rc']==101 and row['checked_ns']>entry['finished_utc_ns'] and entry['tmpdir']==row['relative_tmpdir'] and entry['argv'][1]==OLD, 'prior diagnostic identity')
            if k=='B':
                events=dict(json.loads(next(line[7:] for line in blob.decode().splitlines() if line.startswith('ARCH96 ')))['events'])
                need(events['catalog_committed']-events['attempt']==119535961 and events['catalog_committed']-events['catalog_commit']==115797317, 'prior B window')
    return dict(directory_observations=observations,prior_files_retained=False,prior_db_reopened=False,prior_runs_repeated=False)


def verify(kind):
    root, candidate = project(kind)
    result = read(root/'complete.json')
    disk = read(root/'filesystem.json')
    need(disk['tmp_fs']==disk['source_fs']=='ext4', 'storage medium')
    need(result['check_after_each'] and result['fresh'] and result['jobs']==1 and result['debug']==0 and result['source_matches'], 'binary setup')
    need(result['tree']==candidate['working_tree'] and disk['binary_check']==result['sha256'], 'executable binding')
    need(min(result['min_free'],result['end_free'])>=42*2**30,'disk reserve')
    crate='trnm-pon-node' if kind=='owner' else 'trnm-data-availability'
    args=['--offline','--locked','-j','1','-p',crate,'--lib']
    unit='$RUN/target/debug/deps/'+result['binary']
    commands={'compile':['cargo','test',*args,'--no-run'],
              'lint':['cargo','clippy',*args,'--tests','--no-deps','--','-D','warnings']}
    exact=['--exact','--nocapture','--test-threads=1']
    if kind=='owner':
        commands['owner']=[unit,FUNDED,*exact]
    elif kind=='initial':
        commands['late']=[unit,LATE,*exact]
        commands['adjacent']=[unit,NEAR,*exact]
    else:
        selector='cell::archive::tests::'
        commands['fmt']=['cargo','fmt','-p',crate,'--','--check']
        commands['list']=[unit,selector,'--list']
        commands['ignored']=[unit,selector,'--list','--ignored']
        commands['module']=[unit,selector,'--test-threads=1']
        commands['late']=[unit,LATE,'--exact','--ignored','--nocapture','--test-threads=1']
    need(set(result['results'])==set(commands)-{'compile','fmt'},'collected steps')
    logs={}
    for key, argv in commands.items():
        receipt=read(root/(key+'.json'))
        raw=(root/(key+'.log')).read_bytes()
        need(receipt['rc']==result['results'].get(key,0)==0 and receipt['min_free']>42*2**30, key+' exit')
        need(receipt['argv']==argv and sha(raw)==receipt['projected'],key+' input/output')
        if key not in ['compile','lint']:
            need(receipt['sha256']==sha(raw),key+' native bytes')
        logs[key]=raw.decode()
        need('ARCH96 'not in logs[key], 'not instrumented with prior trace')
    need('Finished `test` profile' in logs['compile'] and '('+unit+')' in logs['compile'],'no-run binary name')
    need('Finished `dev` profile' in logs['lint'] and 'error:'not in logs['lint'],'lint')
    out=dict(tree=result['tree'],binary=result['binary'],binary_sha256=result['sha256'],filesystem=disk['tmp_fs'],clippy='pass',
             min_free_bytes=result['min_free'],patch_sha256=candidate['patch_sha256'],blobs=candidate['edited'])
    tests={}
    for key in (['owner'] if kind=='owner' else (['late','adjacent'] if kind=='initial' else ['late'])):
        log=logs[key]
        name=commands[key][1]
        need(log.count('running 1 test\n')==1 and log.count(f'test {name} ... ')==1, key+' unique selector')
        summary=re.findall(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out; finished in ([0-9.]+)s',log)
        need(len(summary)==1 and 'FAILED' not in log,key+' pass')
        if kind!='owner':
            need(summary[0][0]=='985' and f'test {name} ... ok\n' in log,key+' exact')
        tests[name]=dict(passed=1,filtered=int(summary[0][0]),test_seconds=summary[0][1])
    out['direct_tests']=tests
    if kind=='public':
        need(logs['fmt']=='' and 'running 30 tests\n' in logs['module'],'fmt/module')
        listed=re.findall(r'^(cell::archive::tests::\w+): test$',logs['list'],re.M)
        ignored=re.findall(r'^(cell::archive::tests::\w+): test$',logs['ignored'],re.M)
        original=(ROOT/'parent'/COMMON/'archive_tests.rs').read_text()
        declared=['cell::archive::tests::'+s for s in re.findall(r'#\[test\]\s+fn\s+(\w+)\(',original)]
        need(len(set(declared))==len(declared)==29 and sorted(declared+[LATE])==sorted(listed) and ignored==[LATE], 'roster')
        completed=re.findall(r'^test (\S+) \.\.\. ok$',logs['module'],re.M)
        omitted=re.findall(r'^test (\S+) \.\.\. ignored, (.+)$',logs['module'],re.M)
        need(sorted(completed)==sorted(declared) and OLD in completed and omitted==[(LATE,'requires reaching the real catalog COMMIT within the original 100 ms budget')],'module execution')
        summary=re.findall(r'test result: ok\. 29 passed; 0 failed; 1 ignored; 0 measured; 956 filtered out; finished in ([0-9.]+)s',logs['module'])
        need(len(summary)==1,'module result')
        out.update(fmt='pass',archive_default=dict(passed=29,failed=0,ignored=1,listed=30,seconds=summary[0],existing_selectors=sorted(completed)),ignored_executed_separately=[LATE])
    if kind=='owner':
        need(logs['owner'].count('OWNER104 commit=ok observed=late')==1 and logs['owner'].count('OWNER104 sources=4 claims=4 sequence=8 reserved=1000 effects=0 paid=0 pending_roots=1 members=1/3 journal_unchanged=true')==1,'owner evidence')
        out.update(intentionally_disposable=True,funded_fixture=dict(sources=4,claims=4,sequence=8,reserved_units=[200,200,200,400],journal_equal=True,paid_units=0,physical_members=[1,3],catalog_pending=1,preflight_replay=['New']*4))
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior',action='store_true',help='also cross-check the earlier diagnostic logs in the adjacent directory')
    parser.add_argument('--check',action='store_true',help='compare with verified.json')
    options=parser.parse_args()
    receipt=read(ROOT/'publication.json')
    public=verify('public')
    need(receipt['dest']==receipt['after']=='b8aacd0cacfcc399b6dbd0131f4754225a3f4f93' and receipt['ancestor']==PARENT and receipt['parent']=='d3f1e0222d6f905722017bc370ab4c701b379b04','published ancestry')
    need(receipt['tree']==public['tree'] and dict(receipt['files'])==public['blobs'],'published blobs')
    summary=dict(parent=receipt['parent'],parent_tree=PARENT,published=receipt['dest'],published_checks=public,
                 prior_diagnostics=prior(options.prior),initial_direct_only=verify('initial'),
                 separate_unpublished_owner_probe=verify('owner'),measured_100ms_issue_closed=False)
    if options.check:
        need(summary==read(ROOT/'verified.json'),'frozen results')
        print('Verified public module, opt-in, initial direct calls and separate owner probe')
    else:
        print(json.dumps(summary,sort_keys=True,indent=2))


if __name__=='__main__':
    main()
