"""Verify and preserve transfer bytes only; never import or execute archived code."""
import base64, hashlib, json, os, stat, zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
INNER = 'Hepta_Fit53_Five_Endpoint_Fresh128_Original_Full_Evidence_20261218.private.zip'
OUTER = 'Hepta_Fit53_Five_Endpoint_Fresh128_Full_Evidence_Verified_Transfer_20261218.private.zip'

def sha(data): return hashlib.sha256(data).hexdigest()
def put(name, data):
    path = ROOT/name
    if path.exists(): assert path.is_file() and not path.is_symlink() and path.read_bytes()==data, name
    else:
        with path.open('xb') as stream: stream.write(data)
    path.chmod(0o600)
    return path
def dump(name, obj): return put(name, (json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
def unpack(response):
    if response.get('structuredContent') is not None: return response['structuredContent']
    for item in response.get('content',[]):
        if item.get('type')=='text':
            try: return json.loads(item['text'])
            except (ValueError,TypeError): pass
    return None

def main():
    p=json.loads((ROOT/'TRANSFER_PROTOCOL.json').read_bytes())
    assert p['size']==18125986 and p['sha256']=='1c8a0394d047e56c602a5e319ecb9f1b8af12ca399821c39ea4bffc26a9511ee'
    assert p['chunk_size']==65536 and p['expected_archive_files']==354 and p['max_concurrency']<=2
    chunks={}; attempts=[]; failures=[]; identities=set(); batches=[]
    for path in sorted(ROOT.glob('read_batch_*.private.json')):
        raw=path.read_bytes();batches.append(dict(path=path.name,bytes=len(raw),sha256=sha(raw)))
        for item in json.loads(raw):
            i=item['chunk_index']; a=item.get('attempt',1); req=item['request']; response=item['response']
            assert (i,a) not in identities, 'DUPLICATE_ATTEMPT_ID';identities.add((i,a))
            assert req['host']==p['host'] and req['path']==p['path'] and req['expected_version']==p['expected_version']
            assert type(i) is int and 0<=i<277 and req['offset']==i*p['chunk_size'] and req['limit']==p['chunk_size']
            q=unpack(response); failed=bool(response.get('isError'))
            if failed: failures.append(dict(batch=path.name,chunk_index=i,attempt=a,request=req,response=response))
            else:
                assert isinstance(q,dict) and isinstance(q.get('data_base64'),str)
                data=base64.b64decode(q['data_base64'],validate=True);off=req['offset']
                assert q['path']==p['path'] and q['size']==p['size'] and q['version']==p['expected_version'] and q['offset']==off
                assert len(data)==min(p['chunk_size'],p['size']-off) and q['next_offset']==off+len(data)
                assert q['eof']==(off+len(data)==p['size']) and sha(data)==q['chunk_sha256']
                if i in chunks: assert chunks[i]==data, 'CONFLICTING_FIXED_VERSION_BYTES'
                chunks[i]=data
            metadata=dict(q) if isinstance(q,dict) else None
            if metadata is not None: metadata.pop('data_base64',None)
            attempts.append(dict(batch=path.name,chunk_index=i,attempt=a,request=req,is_error=failed,response_metadata=metadata,
                raw_response_canonical_sha256=sha(json.dumps(response,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),
                raw_failure_response=response if failed else None,success_payload_reconstructible_from_verified_archive=not failed))
    assert set(chunks)==set(range(277)), 'MISSING_CHUNKS:'+str(sorted(set(range(277))-set(chunks)))
    raw=b''.join(chunks[i] for i in range(277));assert len(raw)==p['size'] and sha(raw)==p['sha256']
    inner=put(INNER,raw); checked=[]
    with zipfile.ZipFile(inner) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        assert len(infos)==len(set(names))==354
        assert sum(i.file_size for i in infos)<=512*1024*1024
        for i in infos:
            rel=PurePosixPath(i.filename)
            assert not rel.is_absolute() and '..' not in rel.parts and str(rel)==i.filename
            assert '\\' not in i.filename and '\0' not in i.filename and not i.is_dir()
            assert not stat.S_ISLNK(i.external_attr>>16) and 0<=i.file_size<=64*1024*1024
        mraw=z.read('ALL_EVIDENCE_MANIFEST.json');manifest=json.loads(mraw);rows=manifest['files']
        assert len(rows)==len({r['path'] for r in rows})==353
        assert {r['path'] for r in rows}|{'ALL_EVIDENCE_MANIFEST.json'}==set(names)
        for row in rows:
            data=z.read(row['path']);assert len(data)==row['bytes'] and sha(data)==row['sha256'],row['path']
            checked.append(dict(path=row['path'],bytes=len(data),sha256=row['sha256']))
        expanded=sum(i.file_size for i in infos)
    dump('READ_ATTEMPTS.private.json',dict(schema='hepta.archive-transfer-attempts.v1',attempts=attempts,raw_batch_bindings=batches))
    dump('READ_FAILURES.private.json',failures)
    result=dict(schema='hepta.five-endpoint-fresh128-archive-verification.v1',archive_name=INNER,archive_bytes=len(raw),archive_sha256=sha(raw),
        manifest_bytes=len(mraw),manifest_sha256=sha(mraw),manifest_rows=len(rows),manifest_files_passed=len(checked),zip_file_count=len(infos),
        total_uncompressed_bytes=expanded,only_unlisted_member='ALL_EVIDENCE_MANIFEST.json',all_paths_safe=True,all_member_sizes_and_sha256_match=True,
        unique_chunks=len(chunks),read_attempts=len(attempts),failed_reads=len(failures),model_forwards=0,dynamic_programming_evaluations=0,
        optimizer_calls=0,archived_source_executed=False,scientific_results_recomputed=False,quality_results_read_for_selection=False,verified_files=checked)
    dump('MANIFEST_VERIFICATION.json',result)
    readme=f'''# Five-endpoint fresh128 complete evidence: verified transfer

The exact {len(raw):,}-byte desktop ZIP, SHA256 {sha(raw)}, is preserved.
All 353 original manifest-listed files and the manifest itself were verified.
The fixed-version transfer used {len(attempts)} bounded read attempts, with
{len(failures)} failures and {len(chunks)} complete verified chunks.
All requests, response metadata, raw-response canonical hashes and complete
failure responses are retained. The verified original ZIP reconstructs every
successful base64 payload; raw tool responses remain in the working directory.

This operation only transferred and hashed files. It did not import or execute
archived source, run a model, optimize, perform dynamic programming or recompute
scientific results. It creates no new quality result or model selection.
The earlier critical-subset package is separate; this is the complete archive.
'''
    put('README_TRANSFER.md',readme.encode())
    members=[INNER,'README_TRANSFER.md','TRANSFER_PROTOCOL.json','INFO_ATTEMPTS.private.json',
        'READ_ATTEMPTS.private.json','READ_FAILURES.private.json','MANIFEST_VERIFICATION.json',Path(__file__).name]
    outer=ROOT/OUTER;assert not outer.exists(),'Do not overwrite a completed Library payload'
    with zipfile.ZipFile(outer,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in members:
            info=zipfile.ZipInfo(name,(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16
            z.writestr(info,(ROOT/name).read_bytes())
    outer.chmod(0o600)
    packaged=outer.read_bytes();summary={k:v for k,v in result.items() if k!='verified_files'}
    summary.update(library_payload_path=str(outer),library_payload_bytes=len(packaged),library_payload_sha256=sha(packaged),library_payload_members=len(members),library_save_started=False)
    dump('DELIVERY_MANIFEST.json',summary);print(json.dumps(summary,sort_keys=True))

if __name__=='__main__': main()
