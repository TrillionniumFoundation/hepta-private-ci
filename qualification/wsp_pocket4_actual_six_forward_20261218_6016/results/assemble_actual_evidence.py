"""Verify transferred original bytes and archive manifest; no model import or replay."""
import base64,hashlib,json,stat,zipfile
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parent
SHA='e15fd3e9cb40f69720f57388db6604057b5e7ef447cec1c79e1941c9c1897773'
SIZE=593340
VERSION='50:4513060:593340:1797593375599579728:1797593375599579728'
def sha(b):return hashlib.sha256(b).hexdigest()
def unpack(r):
    if r.get('structuredContent'):return r['structuredContent']
    return json.loads(next(x['text'] for x in r['content'] if x['type']=='text'))
def main():
    chunks={};attempts=[]
    for name in ['ARCHIVE_READ_BATCH1.private.json','ARCHIVE_READ_RETRY_1.private.json']:
        for row in json.loads((ROOT/name).read_bytes()):
            req=row['request'];res=row['response'];index=row['index']
            assert req['host']=='pocket4' and req['path']=='/tmp/wsp601614-pocket4-real-forward-20261218-v1.private.zip'
            assert req['expected_version']==VERSION and req['offset']==index*65536 and req['limit']==65536
            rec={'index':index,'attempt':row['attempt'],'request':req,'response_is_error':res.get('isError',False)}
            if res.get('isError'):rec['full_error_response']=res;attempts.append(rec);continue
            d=unpack(res);raw=base64.b64decode(d['data_base64'],validate=True)
            assert d['version']==VERSION and d['size']==SIZE and d['offset']==req['offset']
            assert len(raw)==min(65536,SIZE-req['offset']) and sha(raw)==d['chunk_sha256']
            assert d['next_offset']==req['offset']+len(raw) and d['eof']==(d['next_offset']==SIZE)
            assert index not in chunks or chunks[index]==raw;chunks[index]=raw
            rec.update(chunk_bytes=len(raw),chunk_sha256=d['chunk_sha256']);attempts.append(rec)
    assert sorted(chunks)==list(range(10));data=b''.join(chunks[i] for i in range(10));assert len(data)==SIZE and sha(data)==SHA
    dest=ROOT/'ORIGINAL_ACTUAL_EVIDENCE.private.zip'
    if dest.exists():assert dest.read_bytes()==data
    else:dest.write_bytes(data)
    target=ROOT/'actual_verified';target.mkdir(exist_ok=True)
    verified=[]
    with zipfile.ZipFile(dest) as z:
        names=z.namelist();assert len(names)==len(set(names))==18
        assert sum(x.file_size for x in z.infolist())<=16*1024*1024
        for x in z.infolist():
            p=PurePosixPath(x.filename);assert not p.is_absolute() and '..' not in p.parts and '\\' not in x.filename
            assert not stat.S_ISLNK(x.external_attr>>16) and not x.is_dir()
        mb=z.read('ALL_EVIDENCE_MANIFEST.json');manifest=json.loads(mb);rows=manifest['files']
        assert len(rows)==len({x['path'] for x in rows}) and set(x['path'] for x in rows)==set(names)-{'ALL_EVIDENCE_MANIFEST.json'}
        for row in rows:
            b=z.read(row['path']);assert len(b)==row['bytes'] and sha(b)==row['sha256'];verified.append(row)
        for n in names:
            b=z.read(n);p=target/n;p.parent.mkdir(parents=True,exist_ok=True)
            if p.exists():assert p.read_bytes()==b
            else:p.write_bytes(b)
    result_bytes=(target/'output/RESULT.json').read_bytes();assert sha(result_bytes)=='3d5791c5edbbe465b772639a14ddc4d8681a650fdb55dbb90cef35bddbaae435'
    result=json.loads(result_bytes);receipt=json.loads((target/'EXECUTION_RECEIPT.json').read_bytes())
    assert receipt['worker_passed'] and receipt['worker_exit_code']==0 and result['passed']
    assert (target/'source/probe_worker.py').read_bytes()==(ROOT/'source/probe_worker.py').read_bytes()
    assert (target/'source/PROTOCOL_FROZEN.json').read_bytes()==(ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    report={'schema':'hepta.pocket4.actual-evidence-byte-verification.v1','archive_sha256':SHA,'archive_bytes':SIZE,'archive_version':VERSION,
            'archive_members':18,'manifest_rows_verified':len(verified),'manifest_sha256':sha(mb),'manifest_bytes':len(mb),
            'result_sha256':sha(result_bytes),'result_path':str(target/'output/RESULT.json'),'actual_root':str(target),
            'all_original_files_verified':True,'actual_worker_and_protocol_equal_frozen':True,'read_attempts':len(attempts),
            'read_failures':sum(x['response_is_error'] for x in attempts),'new_forward_or_optimizer_calls':0}
    (ROOT/'ACTUAL_MANIFEST_VERIFICATION.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    (ROOT/'ACTUAL_TRANSFER_ATTEMPT_LEDGER.json').write_text(json.dumps(attempts,sort_keys=True,indent=2)+'\n')
    print(json.dumps(report,sort_keys=True));print('RESULT_KEYS',list(result));print('COUNTS',result['counts'])
if __name__=='__main__':main()
