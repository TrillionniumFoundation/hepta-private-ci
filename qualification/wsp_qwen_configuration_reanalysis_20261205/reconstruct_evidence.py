"""Recover exact original evidence files from natural experiment-condition members."""
from pathlib import Path
import gzip,hashlib,io,json,zipfile,zlib
ROOT=Path(__file__).resolve().parent
def digest(b):return hashlib.sha256(b).hexdigest()
def safe_name(n):
    assert isinstance(n,str) and n and not Path(n).is_absolute() and '..' not in Path(n).parts
    return n
def reconstruct():
    m=json.loads((ROOT/'evidence/STORAGE_MAP.json').read_bytes())
    assert m['schema']=='hepta.qwen-semantic-evidence-storage.v2' and m['science_files_unchanged']
    manifest=(ROOT/safe_name(m['source_manifest_path'])).read_bytes()
    assert digest(manifest)==m['source_manifest_sha256']=='d6d88a3d75b1b65db3fbd56adf676616be4e769b067e19d253affc4ed0651b7d'
    original=json.loads(manifest)
    expected={f['path']:f for f in original['files']}
    assert len(expected)==len(original['files'])==45
    assert len(m['source_files'])==45 and sum(f['bytes'] for f in m['source_files'])<8*1024**2
    result={}
    for f in m['source_files']:
        name=safe_name(f['path']);assert name not in result and name in expected
        assert (f['bytes'],f['sha256'])==(expected[name]['bytes'],expected[name]['sha256'])
        if f['storage']=='identity':
            raw=(ROOT/safe_name(f['storage_path'])).read_bytes()
        else:
            assert name=='analysis_v2/PER_ANSWER.jsonl' and f['storage']=='concatenate_condition_gzip_in_order'
            order=['think35__base','think35__edited','nothink35__base','nothink35__edited','think35t10__base']
            assert [p['condition'] for p in f['parts']]==order
            data=[]
            for p in f['parts']:
                b=(ROOT/safe_name(p['storage_path'])).read_bytes()
                assert len(b)==p['storage_bytes'] and digest(b)==p['storage_sha256']
                assert p['uncompressed_bytes']<=2*1024**2
                with gzip.GzipFile(fileobj=io.BytesIO(b)) as g:
                    item=g.read(p['uncompressed_bytes']+1)
                assert len(item)==p['uncompressed_bytes'] and digest(item)==p['uncompressed_sha256']
                rows=item.splitlines(keepends=True)
                assert len(rows)==p['records']==2000 and all(x.endswith(b'\n') and json.loads(x)['condition']==p['condition'] for x in rows)
                data.append(item)
            raw=b''.join(data)
        assert len(raw)==f['bytes'] and digest(raw)==f['sha256']
        result[name]=raw
    assert set(result)==set(expected)
    result['PUBLIC_EVIDENCE_MANIFEST.json']=manifest
    hist=m['historical_zip'];infos=hist['entries']
    assert len(infos)==len({i['filename'] for i in infos})==46 and {i['filename'] for i in infos}==set(result)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.comment=bytes.fromhex(hist['comment_hex'])
        for i in infos:
            zi=zipfile.ZipInfo(safe_name(i['filename']),tuple(i['date_time']))
            for k in ('compress_type','create_system','create_version','extract_version','flag_bits','internal_attr','external_attr'):setattr(zi,k,i[k])
            zi.extra=bytes.fromhex(i['extra_hex']);zi.comment=bytes.fromhex(i['comment_hex'])
            z.writestr(zi,result[i['filename']],compresslevel=i['compresslevel'])
    packed=out.getvalue()
    receipt={'scientific_files':45,'scientific_bytes_identical':True,'historical_zip_bytes':len(packed),'historical_zip_sha256':digest(packed),
             'historical_zip_identical':len(packed)==hist['bytes'] and digest(packed)==hist['sha256'],
             'zlib_runtime':zlib.ZLIB_RUNTIME_VERSION,'stored_zlib_runtime':hist['zlib_runtime_version'],'new_grading':0}
    return result,packed,receipt
def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path)
    args=parser.parse_args();files,packed,receipt=reconstruct()
    if args.output:
        args.output.mkdir(parents=True,exist_ok=False)
        for name,raw in files.items():
            path=args.output/safe_name(name);path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f:f.write(raw)
        if receipt['historical_zip_identical']:
            with (args.output/'PUBLIC_EVIDENCE_V1.zip').open('xb') as f:f.write(packed)
    print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
