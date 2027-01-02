"""Verify all checked-in bytes and losslessly reconstruct original scientific evidence."""
from pathlib import Path
import hashlib,json,runpy
ROOT=Path(__file__).resolve().parent
def main():
    checks=0
    def ck(value):
        nonlocal checks
        checks+=1
        assert value,checks
    manifest=json.loads((ROOT/'MANIFEST.json').read_bytes());listed=set()
    for f in manifest['files']:
        name=f['path'];ck(name not in listed and not Path(name).is_absolute() and '..' not in Path(name).parts)
        listed.add(name);p=ROOT/name;ck(p.is_file() and not p.is_symlink())
        raw=p.read_bytes();ck(len(raw)==f['bytes'] and hashlib.sha256(raw).hexdigest()==f['sha256'])
        ck(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==f['git_blob_sha1'])
        ck(len(raw)<=512000)
    ck(listed=={str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file()}-{'MANIFEST.json'})
    recovered,_,receipt=runpy.run_path(str(ROOT/'reconstruct_evidence.py'))['reconstruct']()
    ck(receipt['scientific_files']==45 and receipt['scientific_bytes_identical'])
    for name,raw in recovered.items():
        if (ROOT/name).is_file():ck((ROOT/name).read_bytes()==raw)
    result=json.loads(recovered['analysis_v2/RESULT.json']);audit=json.loads(recovered['compact_audit_v1/RESULT.json'])
    ck(result['status']=='PASS_COMPLETE_REGRADING_AND_INDEPENDENT_STATISTICS')
    ck(result['graded_answers']==10000 and result['author_comparison_mismatches']==0)
    ck(audit['status']=='PASS' and audit['checks']==61345 and audit['repeated_v1_records']==617)
    print(json.dumps({'status':'PASS','checks':checks,'outer_files':len(listed),'reconstruction':receipt,'new_model_generations':0,'new_optimizer_calls':0},sort_keys=True))
if __name__=='__main__':main()
