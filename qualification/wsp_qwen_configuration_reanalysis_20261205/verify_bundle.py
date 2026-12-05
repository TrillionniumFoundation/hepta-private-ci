"""Verify the thin publication and all archived evidence bytes; standard library."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
def digest(raw):return hashlib.sha256(raw).hexdigest()
def main():
    checks=0
    def ck(value):
        nonlocal checks
        checks+=1
        assert value,checks
    manifest=json.loads((ROOT/'MANIFEST.json').read_text())
    listed=set()
    for f in manifest['files']:
        name=f['path'];ck(name not in listed and not Path(name).is_absolute()and '..'not in Path(name).parts)
        listed.add(name);p=ROOT/name;ck(p.is_file()and not p.is_symlink())
        b=p.read_bytes();ck(len(b)==f['bytes']and digest(b)==f['sha256'])
        ck(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==f['git_blob_sha1'])
    ck(listed=={str(p.relative_to(ROOT))for p in ROOT.rglob('*')if p.is_file()}-{'MANIFEST.json'})
    raw=(ROOT/'evidence/PUBLIC_EVIDENCE_V1.zip').read_bytes()
    ck(len(raw)==996746 and digest(raw)=='013956ef6e03fad3e60c6fb6f2999c9c9cc99f36f14d05daf7ce5254af16d793')
    with zipfile.ZipFile(ROOT/'evidence/PUBLIC_EVIDENCE_V1.zip')as z:
        names=z.namelist();ck(len(names)==len(set(names))==46)
        ck(all(not Path(n).is_absolute()and '..'not in Path(n).parts for n in names))
        ck(sum(i.file_size for i in z.infolist())<8*1024**2)
        mb=z.read('PUBLIC_EVIDENCE_MANIFEST.json')
        ck(digest(mb)=='d6d88a3d75b1b65db3fbd56adf676616be4e769b067e19d253affc4ed0651b7d')
        inner=json.loads(mb);ck(len(inner['files'])==45)
        ck(set(names)=={f['path']for f in inner['files']}|{'PUBLIC_EVIDENCE_MANIFEST.json'})
        for f in inner['files']:
            b=z.read(f['path']);ck(len(b)==f['bytes']and digest(b)==f['sha256'])
        for n in names:
            if (ROOT/n).is_file():ck((ROOT/n).read_bytes()==z.read(n))
        result=json.loads(z.read('analysis_v2/RESULT.json'))
        audit=json.loads(z.read('compact_audit_v1/RESULT.json'))
        ck(result['status']=='PASS_COMPLETE_REGRADING_AND_INDEPENDENT_STATISTICS')
        ck(result['graded_answers']==10000 and result['author_comparison_mismatches']==0)
        ck(audit['status']=='PASS'and audit['checks']==61345 and audit['repeated_v1_records']==617)
    print(json.dumps({'status':'PASS','checks':checks,'outer_files':len(listed),'inner_evidence_files':45,'new_grading':0,'new_model_generation':0},sort_keys=True))
if __name__=='__main__':main()
