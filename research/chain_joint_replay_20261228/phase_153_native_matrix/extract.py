"""Read-only extraction from the stage96 workspace. Does not execute any recorded jobs or commands."""
import ast
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import sys

H=lambda b:sha256(b).hexdigest()
BLOB=lambda b:sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
HERE=Path(__file__).resolve().parent
PREFIX='trillionnium/crates/trnm-data-availability/src/cell/'
LOCK='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
NAMES=['rog-s148joint','desktop-s139joint','desktop-s139objects','desktop-s149stage',
       'desktop-s149run','desktop-s153rawjoint','desktop-s153rawrestore']


def need(test,label):
    if not test:
        raise ValueError(label)


def assigned(source,key):
    matches=re.findall(r'^'+key+r'=(.+)$',source,re.M)
    need(len(matches)==1,'runner assignment '+key)
    return ast.literal_eval(matches[0])


def selectors(script):
    expr=script.split('\nsuffixes=',1)[1].split('\ncodes=[]',1)[0]
    selector=assigned(script,'sel').split('::')[-1]
    values=ast.literal_eval(expr.replace("sel.split('::')[-1]",repr(selector)))
    need(len(set(values))==len(values) and
         "if case.endswith('consumer_process_restart')else []" in script and
         'rc=max(codes)' in script and 'print(\'terminal\',rc,tree' in script and
         "['--locked','--offline','--manifest-path','trillionnium/Cargo.toml'" in script and
         "['cargo','clippy',*args,'--lib','--tests','--','-D','warnings']" in script,
         'test and terminal procedure')
    return values


def publications(read):
    out={}
    for version,record in [('earlier','clock131'),('A','discovery132'),('B','cold133'),('E','keep144')]:
        src=json.loads(read(record+'-config.json'))
        pub=json.loads(read(record+'-published.json'))
        need(pub['parent']==src['parent'] and pub['ancestor']==src['ancestor'] and src['root']==pub['tree']
             and pub['dest']==pub['after'],'publication')
        blobs={}
        for name,path in src['files']:
            need(path.startswith('stage96/') and '..' not in Path(path).parts,'source projection')
            b=read(path.removeprefix('stage96/'))
            blobs[name]=BLOB(b)
        need(dict(pub['files'])==blobs,'published source identities')
        review=json.loads(read(record+'-review.json'))
        verification=re.findall(r'^verified ([0-9a-f]{40}) ([0-9a-f]{40})$',review['output'],re.M)
        projected=re.findall(r'^(trillionnium/[^ ]+) ([0-9a-f]{40})$',review['output'],re.M)
        need(review['state']=='succeeded' and review['exit']==0 and verification==[(pub['dest'],pub['tree'])]
             and dict(projected)==blobs,'review metadata')
        out[version]=dict(review={'exit':review['exit'],'commit':verification[0][0],'tree':verification[0][1]},
                         parent=pub['parent'],ancestor=pub['ancestor'],commit=pub['dest'],
                          tree=pub['tree'],files=blobs)
    cap='version_retention/tests/shard_plan_capacity.rs'
    older=read('cache130/parent/'+cap)
    kept=read('keep144/correct/'+PREFIX+cap)
    need(kept.startswith(older) and b'fn retained_shard_plan_last_original_window_stays_atomic_after_reopen()' in kept[len(older):]
         and b'max_chunk_rows: 126' in kept[len(older):] and b'if index < 120' in kept[len(older):],'same base fixture')
    need(PREFIX+cap not in out['B']['files'] and BLOB(kept)==out['E']['files'][PREFIX+cap],'appended fixture')
    process=older.split(b'mod process41 {',1)[1].split(b'\n}\n',1)[0]
    need(all(token in process for token in [b'open_from_cached_request(',b'file.read_current(&catalog, 11,',
        b'assert_eq!(file.plan().encode(), wire);',b'assert_eq!(plan.encode(), wire);',
        b'assert_eq!(plan.chunks().len(), N);',b'original.funding_operations[index][slot]',
        b'reader.verify_complete(contract.manifest()).unwrap();',
        b'assert_eq!(reader.cache_usage().unwrap(), usage);']),'native archived assertions')
    # Bind the panic to source generation, before this size's target creation.
    lines=kept.decode().splitlines()
    anchors={
        82:'CapacitySource::RetainedBatches => write_capacity_batches(source, &manifest, &bytes),',
        144:'check_complete_catalogs(CapacitySource::PerChunk);',
        149:'check_complete_catalogs(CapacitySource::RetainedBatches);',
        156:'for complete_chunks in [65_usize, 128] {',
        160:'let contract = complete_contract_with(&source, complete_chunks - 1, mode);',
        186:'let file = CellRetainedShardPlanFileV1::create(',
        355:'fn write_capacity_batches(source: &CellStoreV1, manifest: &CellManifestV1, bytes: &[u8]) {',
        369:'.put_retained_prefix_with_deadline(manifest, batches.next().unwrap(), end)',
        370:'.unwrap();',
        371:'for batch in batches {',
        373:'.put_chunk_batch_with_deadline(batch, Some(end))',
        374:'.unwrap();',
        1828:'Err(CellErrorV1::CacheQuotaExceeded)',
        1834:'let reader = CellStoreV1::open_read_only(&path).unwrap();',
        1839:'(1, 120) | (2, 121)',
        1843:'if index < 120 {',
        1849:'assert!(bytes.is_none());',
        1854:'assert!(!output.exists());'
    }
    need(all(lines[i-1].strip()==token for i,token in anchors.items()),'bound source lines')
    out['E']['capacity_source']={'file':PREFIX+cap,'git_blob':BLOB(kept),
        'lines_sha256':{str(i):H(lines[i-1].encode()) for i in anchors}}
    return out


def get(stage96):
    pins={}
    def read(rel):
        data=(stage96/rel).read_bytes()
        pins[rel]=H(data)
        return data
    releases=publications(read)
    events={}
    schedules={}
    inputs={}
    for key in NAMES:
        host,tag=key.split('-')
        matches=list((stage96/'logs').glob(key+'-*.json'))
        need(len(matches)==1,'one final receipt '+key)
        job=json.loads(read('logs/'+matches[0].name))
        ident=read('runs/'+key+'.job').decode().strip()
        need((job['host'],job['tag'],job['job_id'])==(host,tag,ident) and
             matches[0].name==key+'-'+job['state']+'.json','job identity')
        script=read('runs/'+key+'.py').decode()
        if tag in ('s148joint','s149stage','s149run'):
            body=read('redo148/'+{'s148joint':'matrix.py','s149stage':'desktopPrep.py','s149run':'desktopRun.py'}[tag])
            need(script.endswith(body.decode()),'dispatched source')
        if not tag.startswith('s153raw'):
            need(LOCK in script,'frozen lock')
        if tag=='s148joint':
            schedules['layouts']=assigned(script,'layouts')
            for check in ['assert identity()==tree','assert pin(path.read_bytes())==sha',
                          'assert pin(ls.encode())==roster','assert obj==snapshot(root)',
                          "for arm in 'EAB':","{'E':'EAB','A':'AEB','B':'BEA'}",
                          "if tag=='payload':assert all(hashlib.sha256(b).digest()==k for k,b in rows)",
                          'assert len(rows)==count','connection.execute(\'PRAGMA query_only=ON\')']:
                need(check in script,'matrix control')
        if tag in ('s139objects','s149run'):
            schedules['B' if tag=='s139objects' else 'E']=selectors(script)
        if tag in ('s139joint','s139objects','s149stage'):
            inputs[tag]=assigned(script,'files')
        if tag=='s139joint':
            need('assert a.is_file() and not a.is_symlink()' in script.splitlines()[100],
                 'initial stop point')
        if tag in ('s139objects','s149stage'):
            need("['git','cat-file','blob',h]" in script and "assert git('hash-object',name)==h" in script,
                 'object procedure')
        if tag.startswith('s153raw'):
            need("assert len(b)==row['bytes']and pin(b)==row['output_sha256']" in script,
                 'raw capture')
        # Remove workspace references only. Public unit-test output suffixes remain directly comparable.
        output=re.sub(r'<HOME>/[^\s)]+','<RUN>',job['output'])
        need(not re.search(r'/(?:home|Users|workspace|mnt|tmp|var)/',output),'unexpected location')
        events[tag]=dict(host=host,state=job['state'],exit=job['exit'],output=output,
                        job_sha256=H(ident.encode()),output_sha256=H(job['output'].encode()),
                        locations_normalized=output!=job['output'])
    for name in ('matrix.json','joint153.zb64','restore153.zb64'):
        need(read('redo148/'+name)==(HERE/name).read_bytes(),'archival source '+name)
    return dict(pins=pins,releases=releases,inputs=inputs,events=events,schedules=schedules,lock=LOCK)


if __name__=='__main__':
    root=Path(sys.argv[1]) if len(sys.argv)==2 else HERE.parent
    print(json.dumps(get(root),indent=2,sort_keys=True))
