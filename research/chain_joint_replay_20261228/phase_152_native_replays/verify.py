"""Read-only positive receipt validation. All three execution sets remain distinct."""
import argparse
import ast
import base64
import hashlib
import json
import lzma
import re
import runpy
from pathlib import Path

D = Path(__file__).resolve().parent
COMMIT = 'd3f1e0222d6f905722017bc370ab4c701b379b04'
TREE = '27cba21f2ffaff819e9c195f1ddf8b6f4e266fb3'
OLDER = 'db72db8ab44234ff9bcdac933792b8da0bc8fb37fce0fbf7797c80e719bef213'
FIRST = '45813bb7fe7320267686f114122e2c6141b837704f8194a96dbe0504691eefaf'
REBUILD = '499291f3ed2ffcdcaf6f6f5be5a98bd955648bcc18d56cfba3a1020c4189689a'
PACK = {'all.json':'82807d0b3f95735bc44246002b4a3fca90faba8078b5a3ef5cf3c20f7efc789f',
        'repeat160.json':'2e8650f7b4f535939d1da240d0d994d91b7394eed4d5418b644a88e38a7be292'}
BUILT = {'reason':'build-finished','success':True}
LIST = ['--list','--format','terse']


def need(cond, why):
    if not cond:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(h):
    return isinstance(h, str) and re.fullmatch('[0-9a-f]{64}',h)


def oid(kind, buf):
    return hashlib.sha1(kind.encode()+b' '+str(len(buf)).encode()+b'\0'+buf).hexdigest()


def get(f):
    return json.loads((D/f).read_bytes())


def tree(index):
    root = {}
    for path,(mode,h,n) in index.items():
        *prefix, name = path.encode().split(b'/')
        cur = root
        for part in prefix:
            cur = cur.setdefault(part,{})
        need(name and name not in cur and mode in ('100644','100755','120000','40000') and n>=1, 'git path')
        cur[name] = mode,h
    def walk(d):
        rows=[]
        for name,v in d.items():
            mode,obj=('40000',walk(v)) if isinstance(v,dict) else v
            rows.append((name+(b'/' if mode=='40000' else b''),mode.encode()+b' '+name+b'\0'+bytes.fromhex(obj)))
        return oid('tree',b''.join(line for _,line in sorted(rows)))
    return walk(root)


def sources(git, projection):
    need(tree(git['index'])==TREE and sum(v[2] for v in git['index'].values())==41915, 'source proof')
    need(projection['tree']==TREE and projection['sha']==COMMIT and not projection['production_activation'], 'fixed source')
    need(all(git['index'][p][1]==h for p,h in git['source_blobs'].items()), 'source paths')
    targets={}
    for crate,kind,name,path,enabled,_ in projection['all_targets']:
        if kind == 'test' and path in git['source_blobs']:
            need(enabled and name not in targets,'target')
            targets[name]=dict(path=path,crate=crate,blob=git['source_blobs'][path])
    need(len(targets)==7, 'seven initial target entries')
    return targets


def validate_log(case,output):
    need(output.count('running 1 test')==1 and output.count('test '+case+' ... ok')==1, 'exact native output')
    need(output.count('test result: ok. 1 passed; 0 failed; 0 ignored;')==1, 'native result')
    duration = re.findall(r'finished in ([0-9]+\.[0-9]+)s',output)
    need(len(duration)==1,'duration')
    return duration[0]


def labels(output):
    rows=output.splitlines()
    need(all(line.endswith(': test') for line in rows) and len(rows)==len(set(rows)),'test roster')
    return {line[:-6]for line in rows}


def first_round(old, origin, targets):
    physical=json.loads(old['physical.json'])
    projection=json.loads(old['projection.json'])
    origin_files=origin['earlier']['nativefull130']['files']
    need(origin['earlier']['nativefull130']['commit']=='2309a0fd315aa64274db66e0af3e4ecd4f6a734a', 'archive origin')
    need(origin['earlier']['retention138']['commit']=='20729daf6450b61e9bf6dcc44e49bce98ba9ca18', 'inspection origin')
    for f,buf in old.items():
        need(oid('blob',buf.encode())==origin_files[f], 'archived '+f)
    need(sha(old['physical.json'].encode())==OLDER, 'old inventory')
    need(physical['tree']==TREE and physical['commit']==COMMIT and physical['production_activation'] is False, 'initial tree')
    need(physical['inputs']['projection.json']==sha(old['projection.json'].encode()),'old projection')
    need(sha(old['sources.json'].encode())==projection['sources_sha256']==physical['inputs']['sources.json'],'old source inputs')
    hs=physical['harness']
    need(len(hs)==physical['elf_count']==389 and sum(v['bytes']for v in hs.values())==physical['harness_bytes']==2781881432,'old executable count')
    for f in ['outputs.log','again.log']:
        need(old[f].strip()==f'PASS {OLDER} 389 2781881432','original disk readbacks')
    rows=[json.loads(l)for l in old['ledger.jsonl'].splitlines()]
    need([r['phase']for r in rows]==['check','build','tests'],'full workspace ledger')
    for r in rows:
        ref=physical['phases'][r['phase']]
        need(r['rc']==0 and r['last']==BUILT and r['records']==ref['log_sha256'] and r['count']==ref['messages'],'full workspace result')
        need({'--offline','--locked','--workspace','--all-features'}<=set(r['command']), 'full scope')
    need('--no-run' in rows[-1]['command'] and '--all-targets' in rows[0]['command'],'compiled scope')
    calls=json.loads(old['calls.json'])
    selected, table=[],{}
    for group, total in [('core',13),('more',17)]:
        base='native-'+group+'/'
        end=json.loads(calls[base+'end.json'])
        raw=calls[base+'records.jsonl']
        need(sha(raw.encode())==end['table_sha256'] and end['cli']==physical['cli_at_readback']['sha256'],'call table')
        need(end['elf_digest']==physical['elf_digest'] and end['tests_jsonl']==rows[-1]['records'],'full artifacts')
        need(len(raw.splitlines())==end['invocations']==total,'initial calls')
        for line in raw.splitlines():
            label,r=json.loads(line)
            name=r['name']
            item=hs[name]
            crate,kind,target=item['target']
            need(r['before']==r['after']==item['sha256'] and r['rc']==0,'initial object')
            need(r['cwd']=='trillionnium/crates/'+crate and kind=='test' and targets[target]['crate']==crate,'initial cwd')
            out=calls[base+label+'.log']
            need(sha(out.encode())==r['sha256'],'initial log')
            args=r['arguments']
            if args[0]=='--list':
                need(args in (LIST,LIST+['--ignored']),'old list arguments')
                k=group,target,'--ignored' in args
                need(k not in table,'duplicate roster')
                table[k]=labels(out)
                continue
            case=args[1]
            need(args==['--exact',case,'--test-threads=1']+(['--ignored'] if label=='history' else []),'old selection flags')
            need(case in table[group,target,False] and (case in table[group,target,True])==('--ignored' in args),'old membership')
            selected.append(dict(crate=crate,target=target,case=case,executable_sha256=item['sha256'],output_sha256=r['sha256'],
                                 seconds=validate_log(case,out)))
    need(len(table)==16 and len(selected)==14 and {r['target']for r in selected}==set(targets),'14 distinct old selectors')
    return selected,physical


def inspect_runs(runs,record,physical):
    for tag,r in runs.items():
        fail=tag in ('136native','142native')
        need(r['exit']==int(fail) and r['state']==('failed' if fail else 'succeeded'),'preserve failure')
        need(digest(r['launcher_sha256']) and digest(r['stdout_sha256']), 'source record')
        if tag not in ('136inspect','152scope'):
            need('tree '+TREE+' 5693 36222' in r['stdout'],'observed tree')
    missing=runs['136inspect']['stdout']
    need('catalog Counter({(False, False): 389})' in missing and 'input []' in missing and 'folder True True' in missing,'initial disappearance')
    for name,e in physical['harness'].items():
        if e['target'][2] in record['tests']:
            need(f'selected {name} False False False - -' in missing,'three prior paths')
    need('ValueError: executable pq_application_local_cli-' in runs['136native']['stdout'], 'first failed precheck')
    for tag,seal in [('138build',FIRST),('152direct',REBUILD)]:
        text=runs[tag]['stdout']
        need('sealed 2328 '+seal+' 3 ' in text and '"mode": "--staged"' in text and '"result": "PASS"' in text, 'separate build identities')
        argv=ast.literal_eval(re.findall(r'^start \S+ (\[.*?\])$',text,re.M)[0])
        need(argv==record['command'],'identical build argv')
        data=re.findall(r'^status \S+ 0 (\w+) ',text,re.M)
        need(len(data)==1 and (data[0]==record['records_sha256'])==(tag=='152direct'),'separate event logs')
    fail=runs['142native']
    need('line 74, in pre' in fail['stdout'] and 'line 66, in executable' in fail['stdout'] and
         'AssertionError' in fail['stdout'] and 'exit ' not in fail['stdout'],'second failed precheck')
    need('executable(art/' in fail['preflight_source']['74'] and 'p.is_file()' in fail['preflight_source']['66'],'precheck stage')
    scope=runs['152scope']['stdout']
    need('deps True 0' in scope and '.fingerprint False None' in scope,'empty dependencies')
    for item in record['tests'].values():
        need(item['name']+' False False False False' in scope, 'later scope path')
    need('retained 3 ' in runs['152direct']['stdout'], 'three retained copies')


def check_build(record,projection,targets):
    need(record['commit']==COMMIT and record['tree']==TREE and record['all_workspace'] is False,'targeted build')
    need(record['last']==BUILT and record['rc']==0 and record['messages']==156,'targeted result')
    need(record['command']==['cargo','test','--locked','--offline','--all-features','--manifest-path',
        'trillionnium/Cargo.toml','-p','trnm-pon-node','-p','trnm-crypto-primitives','--test','pq_application_local_cli',
        '--test','pq_root_v3_native','--test','pq_account_native','--no-run','--message-format=json-render-diagnostics'],'build scope')
    tests=record['tests']
    need(set(tests)=={'pq_application_local_cli','pq_root_v3_native','pq_account_native'},'three harnesses')
    for crate, kind, name, selected, features in record['artifacts']:
        need(sorted(features)==sorted(projection['members'][crate]['features']), 'enabled features')
        if selected and kind==['test']:
            need(tests[name]['crate']==crate==targets[name]['crate'] and tests[name]['features']==features,'test artifacts')
    need(len(record['artifacts'])==6 and sum(row[3] for row in record['artifacts'])==3,'artifact count')
    need(all(digest(t['sha256']) and t['bytes']>0 for t in [*tests.values(),record['cli']]), 'observed objects')


def collect_selected(section,record,launcher,stdout):
    need(section['rebuild']==record and section['selections']==launcher['selections'],'same retained build')
    need(launcher['tree']==TREE and launcher['provider']==record['provider'] and launcher['vault_checks'] is True, 'launcher checks')
    rows=section['records']
    table={}
    selected=[]
    for i,r in enumerate(rows):
        name=r['target']
        exe=record['tests'][name]
        need(r['object_sha256']==exe['sha256'] and r['code']==0,'physical binding')
        out=r['output']
        need(sha(out.encode())==r['log_sha256'] and f"exit {r['label']} 0 {r['log_sha256']} " in stdout, 'native log')
        args=r['args']
        if i<6:
            flag=bool(i%2)
            need(args==LIST+(['--ignored'] if flag else []) and name==sorted(record['tests'])[i//2],'targeted roster order')
            table[name,flag]=labels(out)
            continue
        label,crate,target,case=section['selections'][i-6]
        need((r['label'],name,exe['crate'])==(label,target,crate) and args==['--exact',case,'--test-threads=1'],'selector')
        need(case in table[name,False] and case not in table[name,True],'present and not ignored')
        selected.append(dict(crate=crate,target=name,case=case,executable_sha256=exe['sha256'],output_sha256=r['log_sha256'],
                             seconds=validate_log(case,out)))
    need(len(table)==6 and len(selected)==len(section['selections']),'roster count')
    return selected,table


def keys(rows):
    result={(x['crate'],x['target'],x['case'])for x in rows}
    need(len(rows)==len(result),'duplicate selected test')
    return result


def assess(a,files):
    old,origin,runs=a['old'],a['sources'],a['runs']
    projection=json.loads(old['projection.json'])
    targets=sources(a['git'],projection)
    need(origin['production_activation'] is False and origin['locked_build_sha256']==projection['lock'],'scope')
    original,physical=first_round(old,origin,targets)
    record=json.loads(files['rebuild.json'])
    need(sha(files['rebuild.json'])==REBUILD and len(files['rebuild.json'])==2328, 'retained build file')
    check_build(record,projection,targets)
    inspect_runs(runs,record,physical)
    groups=[]
    rosters=[]
    for filename,launcher,tag,count in [('all.json','combined152.py','152direct',7), ('repeat160.json','repeat160.py','160repeat',4)]:
        raw=files[filename]
        need(sha(raw)==PACK[filename],'sealed execution')
        stdout=runs[tag]['stdout']
        need(f'sealed {len(raw)} {sha(raw)} {[0]*(count+6)}' in stdout,'sealed receipt')
        selected,roster=collect_selected(json.loads(raw),record,origin['launchers'][launcher],stdout)
        need(len(selected)==count,'execution count')
        groups.append(selected)
        rosters.append(roster)
    need(rosters[0]==rosters[1],'same retained rosters')
    initial,add,repeat=map(keys,[original,*groups])
    need(len(initial)==14 and not initial&add and not add&repeat and len(initial&repeat)==3,'overlap')
    need(len(initial|add|repeat)==22,'logical distinct count')
    compare={}
    for target,current in record['tests'].items():
        old_name, = [name for name,item in physical['harness'].items() if item['target']==[current['crate'],'test',target]]
        first=physical['harness'][old_name]
        compare[target]=dict(old=dict(name=old_name,bytes=first['bytes'],sha256=first['sha256']), retained=current)
    compare['cli']=dict(old=physical['cli_at_readback'],retained=record['cli'])
    need(all(row['old']['sha256']!=row['retained']['sha256']for row in compare.values()), 'physical separation')
    return dict(summary=dict(tree=TREE, source=COMMIT, original=14, selected152=7, selected160=4,
        native_invocations=25, distinct_selectors=22, distinct_retained_selectors=11, listing_invocations=28,
        original_overlap_152=0, original_overlap_160=3, overlap_152_160=0, production_activation=False),
        initial=original, selected152=groups[0], selected160=groups[1], source_targets=targets,
        repeated_across_builds=sorted(x[2]for x in initial&repeat),
        new_in_160=sorted(x[2]for x in repeat-initial-add), programs=compare,
        unavailable=dict(first_workspace_harness_paths_missing=389, specific_rebuild_harness_paths_missing=3,
                         original_extension_calls=0, attempted142_calls=0, deletion_cause=None,
                         first_rebuild_metadata_sha256=FIRST, first_rebuild_individual_hashes_available_here=False))


def envelope():
    entries={}
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h,f=line.split('  ')
        need(digest(h) and f not in entries and re.fullmatch('[A-Za-z0-9_.-]+',f),'manifest row')
        entries[f]=h
    need(set(entries)=={'all.json','rebuild.json','repeat160.json','old.xz64','git.xz64','runs.json','sources.json',
                        'result.json','capture.py','verify.py','tests.py','README.md'},'manifest scope')
    for f,h in entries.items():
        need(not (D/f).is_symlink() and sha((D/f).read_bytes())==h, f)
    a={k:json.loads(lzma.decompress(base64.b64decode((D/(k+'.xz64')).read_bytes().strip(),validate=True))) for k in ['old','git']}
    a.update({k:get(k+'.json')for k in ['sources','runs']})
    return a,{k:(D/k).read_bytes()for k in ['all.json','rebuild.json','repeat160.json']}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage',type=Path,help='optional original stage directory for read-only re-capture')
    opt=ap.parse_args()
    a,files=envelope()
    result=assess(a,files)
    need(result==get('result.json'),'output')
    if opt.stage:
        fresh=runpy.run_path(str(D/'capture.py'))['capture'](opt.stage.resolve())
        need(fresh==(a,files),'local receipts')
    print('PASS',COMMIT,'native=14+7+4 logical=22 listings=28 production=false')


if __name__=='__main__':
    main()
