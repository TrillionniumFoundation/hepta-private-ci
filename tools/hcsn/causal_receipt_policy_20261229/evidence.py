"""Verify the saved data, not the outcome of a job rerun."""
import ast
from collections import defaultdict
import hashlib,json
from pathlib import PurePosixPath
from source import HERE,OLD,NEW,sha,require

BASE='research/hcsn_continuation_20261228/editing/'
STAGE=BASE+'results/pocket4_v1/'
STATUS=STAGE+'QUALIFICATION_STATUS.json'
SIBLING=STAGE+'PACKAGING_STATUS.json'
PUBLICATION=BASE+'PUBLICATION_MANIFEST.json'
PIN='08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db'
CONSUMER='tools/hcsn/editing_continuation_20261228/verify_collection.py'
BRIDGE=BASE+'native_bridge/verify_native_collection.py'
FAILURE='tools/hcsn/fixed_upper_moving_feature_probe_20261222/SYNTHETIC_IMPORT_FAILURE_V1.json'


def history(archive,registry):
    deletion=registry['knownLegacyDeletion']
    tree=deletion['copiedSnapshotPath']
    entries=json.loads((HERE/'RETIRED.json').read_bytes())
    groups=defaultdict(list)
    leaves=set()
    ids={'':deletion['exactGitObjects'][tree]}
    seen=set()
    for name,oid,mode,kind in entries:
        path=PurePosixPath(name)
        require(not path.is_absolute() and '..' not in path.parts and str(path)==name
                and name not in seen,'old directory record')
        seen.add(name)
        parent='' if str(path.parent)=='.' else str(path.parent)
        if kind=='tree':
            require(mode=='040000','directory mode')
            ids[name]=oid
        else:
            require(kind=='blob' and mode in ('100644','100755'),'historical mode')
            leaves.add(tree+'/'+name)
        encoded=mode.lstrip('0').encode()+b' '+path.name.encode()+b'\0'+bytes.fromhex(oid)
        groups[parent].append(((path.name+('/' if kind=='tree' else '')).encode(),encoded))
    require(set(groups)==set(ids),'directory coverage')
    for prefix,rows in groups.items():
        data=b''.join(p for key,p in sorted(rows))
        require(hashlib.sha1(b'tree %d\0'%len(data)+data).hexdigest()==ids[prefix],'historical tree')
    paths=leaves|set(deletion['directPaths'])
    require(len(leaves)==deletion['copiedSnapshotDescendantCount']==138
            and len(paths)==deletion['exactPathCount']==143,'deletion count')
    for commit in (OLD,NEW):
        names=set(archive.index[commit])
        require(paths.isdisjoint(names) and not any(n.startswith(tree+'/') for n in names),
                'retired objects restored')
    return dict(tree=ids[''],directory_objects_verified=len(ids),descendants=len(leaves),
                retired_paths_absent_both=len(paths))


def original(blob,index):
    require(sha(blob)==PIN,'manifest identity')
    m=json.loads(blob)
    rows=m['files']
    names={x['path'] for x in rows}
    require(len(rows)==len(names)==m['file_count']==290 and
            sum(x['bytes'] for x in rows)==m['total_bytes'],'manifest count')
    require({CONSUMER,STATUS,SIBLING,STAGE+'QUALIFICATION_JOB.json',
             STAGE+'QUALIFICATION_LOGS.json',BASE+'results/COLLECTION_VERIFICATION.json'}<=names,
             'required evidence')
    for row in rows:
        b=index(row['path'])
        require(row['bytes']==len(b) and row['sha256']==sha(b),'manifest file')
    return m


def pair(status,job,logs,result,consumer,read):
    require(status['job_id']==job['job']['id']==logs['job_id']==result['native_job_id'],
            'execution identity')
    require(job['launch']['ok'] is True and job['job']['created_unix_ms']<=status['at_unix_ms'],
            'launch timing')
    require(result['verifier_sha256']==sha(consumer),'saved consumer digest')
    counts={}
    for stream in ('stdout','stderr'):
        chunk=logs[stream]
        raw=bytes.fromhex(chunk['bytes_hex'])
        stats=status['log_bytes'][stream]
        require(chunk['eof'] is True and chunk['offset']==0 and
                len(raw)==chunk['size']==chunk['next_offset']==stats['seen']==stats['stored']
                and raw==chunk['text'].encode()==read(STAGE+'qualification.'+stream),'log coverage')
        counts[stream]=len(raw)
    return counts


def evidence(archive):
    def read(path):
        require(archive.index[OLD][path]==archive.index[NEW][path],'unchanged evidence')
        return archive.read(OLD,path)
    publication=read(PUBLICATION)
    manifest=original(publication,read)
    bridge=read(BRIDGE)
    require(sha(bridge)=='5ada816628c25115fa228ca8f46c38a448b3bdb5239210c387bad04da07f5801'
            and PIN.encode() in bridge and b'prior_published_files_unchanged' in bridge,'bridge')
    consumer=read(CONSUMER)
    require(sha(consumer)=='07200282ce358235f79161d78caf7ae22fc73d2f23031545543407c18e2e18f2',
            'consumer identity')
    body=ast.parse(consumer)
    fields={n.slice.value for n in ast.walk(body) if isinstance(n,ast.Subscript) and
            isinstance(n.value,ast.Name) and n.value.id=='status' and isinstance(n.slice,ast.Constant)}
    require({'state','exit_code','output_complete','output_durable','job_id'}<=fields,
            'consumer fields')
    job=json.loads(read(STAGE+'QUALIFICATION_JOB.json'))
    status=json.loads(read(STATUS))
    logs=json.loads(read(STAGE+'QUALIFICATION_LOGS.json'))
    saved=json.loads(read(BASE+'results/COLLECTION_VERIFICATION.json'))
    counts=pair(status,job,logs,saved,consumer,read)
    failure=json.loads(read(FAILURE))
    require(failure['status']['state']=='failed' and
            failure['job_id']==failure['status']['job_id'],'failure identity')
    return dict(publication_sha256=PIN,unchanged_verified_files=manifest['file_count'],
                total_bytes=manifest['total_bytes'],same_job_and_log_bytes=counts,
                consumer_status_fields=sorted(fields),status_blob=archive.index[OLD][STATUS],
                status_sha256=sha(read(STATUS)),failure_blob=archive.index[OLD][FAILURE])
