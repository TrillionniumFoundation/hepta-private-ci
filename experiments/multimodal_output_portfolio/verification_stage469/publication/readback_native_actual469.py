"""Independent read-only checks of both actual native archives; no candidate import."""
from pathlib import Path
from fractions import Fraction
import hashlib, json, os, resource, stat, time, traceback, zipfile

ROOT = Path('/home/qian-qi/work/ndu-multinoise-native-qualification-29c21622-20261226-v1')
BUILD = Path('/home/qian-qi/work/ndu-multinoise-native-reference-29c21622-20261226-v1')
OUT = ROOT / 'independent_readback_v1'
PINS = {
 'compile': (BUILD/'first_compile_v1.original.zip', 3208435, 'f5db0f21a6d856887fd34cd06cae2a3dced541c739b10096591d06247be7f714', 43),
 'qualification': (ROOT/'first_qualification_v1.original.zip', 3312971, '75a70b6154b4111b53fe983be56f99141e8453c402d40d11c8f4d3f8035f5d13', 101),
}

def canonical(v): return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def ident(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def raw(path, cap=32<<20):
    path=Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path,*path.parents)): raise ValueError('Nonsymlink absolute file')
    with path.open('rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>cap: raise ValueError('Bounded regular original')
        b=f.read(cap+1);z=os.fstat(f.fileno())
    if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) or len(b)!=a.st_size: raise ValueError('Stable whole file')
    return b
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f: f.write(b);f.flush();os.fsync(f.fileno())
    if raw(p)!=b: raise ValueError('Whole retained original')
    return ident(b)
def save(p,v):return write(p,canonical(v))
def frac(s):
    if type(s) is not str or len(s)!=16: raise ValueError('Saved F64 word')
    u=int(s,16);e=(u>>52)&2047;f=u&((1<<52)-1)
    if e==2047:raise ValueError('Finite saved word')
    m=f if e==0 else (1<<52)|f
    if u>>63:m=-m
    t=-1074 if e==0 else e-1075
    return Fraction(m*(1<<t),1) if t>=0 else Fraction(m,1<<(-t))

def main():
    if Path(__file__)!=ROOT/'INDEPENDENT_READBACK.py' or Path.cwd()!=ROOT:raise ValueError('Fixed read-only entry')
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20));resource.setrlimit(resource.RLIMIT_CPU,(40,50))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.umask(0o077);OUT.mkdir(exist_ok=False);began=time.monotonic();checks=[];error=None
    try:
        for role,(path,size,sha,count) in PINS.items():
            before=ident(raw(path))
            if before!={'bytes':size,'sha256':sha}:raise ValueError('Actual whole archive pin '+role)
            with zipfile.ZipFile(path) as z:
                mfraw=z.read('FILE_MANIFEST.json');mf=json.loads(mfraw)
                rows=mf['files']+[{'name':'FILE_MANIFEST.json',**ident(mfraw)}]
                if len(rows)!=count or z.namelist()!=[r['name'] for r in rows] or len(set(z.namelist()))!=count:raise ValueError('Exact archive member set/order')
                for row in rows:
                    name=row['name']
                    if name.startswith('/') or any(p in ('','.','..') for p in name.split('/')):raise ValueError('Canonical member')
                    with z.open(name) as f:b=f.read((32<<20)+1)
                    if ident(b)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('Full member SHA/CRC/EOF '+name)
                    checks.append({'archive':role,'name':name,**ident(b),'full_SHA_CRC_EOF':True})
                    if not name.startswith('artifacts/'):
                        write(OUT/'retained'/role/name,b)
            if ident(raw(path))!=before:raise ValueError('Archive changed during complete readback')
        qc=OUT/'retained/qualification'
        comp=json.loads(raw(OUT/'retained/compile/RESULT.json'))
        result=json.loads(raw(qc/'RESULT.json'));counts=json.loads(raw(qc/'ACTUAL_COUNTS.json'))
        if comp['normal_job_id']!='1a2b716945e-d253-3cf23' or result['normal_job_id']!='1a2b71ad3a3-d253-3cf85':raise ValueError('Actual producer normal IDs')
        if not comp['passed'] or not result['passed'] or comp['error'] is not None or result['error'] is not None:raise ValueError('Producer success originals')
        if (counts['combined_fresh_forward_returns'],counts['combined_successful_VJP_returns'],counts['frozen_test_groups'],counts['new_wire_requests'])!=(92,21,16,14):raise ValueError('Actual frozen counts')
        fd=json.loads(raw(qc/'tests/SAVED_FD_CHECKS.json'))['checks']
        if len(fd)!=32:raise ValueError('Saved 32 finite-difference comparisons')
        ratios=[]
        for r in fd:
            a,b,bound=(frac(r[k]) for k in ('analytic_word','fd_word','bound_word'))
            if not (bound>0 and abs(a-b)<=bound and abs(a)>100*bound):raise ValueError('Original exact FD tolerance/signal')
            ratio=abs(a-b)/bound;ratios.append(ratio)
        fixtures=json.loads(raw(qc/'tests/WIRE_INPUTS_FROM_TEST_RETURNS.json'))
        wire=[]
        for kind in ('component','radial'):
            d=qc/('wire_'+kind);req=[];ret=[]
            for i in range(1,8):
                a=raw(d/('%02d_REQUEST.json'%i));b=raw(d/('%02d_RESPONSE.original.json'%i))
                req.append(a);ret.append(b);v=json.loads(b)
                if v['request_sha256']!=hashlib.sha256(a[:-1]).hexdigest() or v['sequence']!=i or not a.endswith(b'\n'):raise ValueError('Complete wire request/response binding')
            if b''.join(req)!=raw(d/'stdin.original') or b''.join(ret)!=raw(d/'stdout.original') or raw(d/'stderr.original')!=b'':raise ValueError('Complete unfiltered wire streams')
            answer=[json.loads(x) for x in ret];f=fixtures[kind]
            for i in (1,2):
                for k,v in f['base_return'].items():
                    if answer[i].get(k)!=v:raise ValueError('Cross-ELF saved primal word')
            for k,v in f['base_vjp'].items():
                if answer[3].get(k)!=v:raise ValueError('Cross-ELF saved VJP word')
            if answer[4]['chosen_index']!=0 or answer[4]['active_mask']!=[True,True] or answer[5]['selected_vjp']!=f['base_vjp']:raise ValueError('Saved tie/max VJP')
            proc=json.loads(raw(d/'PROCESS.json'))
            if not proc['passed'] or proc['exit_code']!=0 or proc['error'] is not None or proc['finalization_errors'] or proc['request_attempts']!=7:raise ValueError('Actual child terminal')
            wire.append({'risk':kind,'requests':7,'full_streams':True,'cross_ELF_primal_VJP_words_identical':True})
        report={'passed':True,'checked_archive_members':len(checks),'archives':{k:{'path':str(v[0]),'bytes':v[1],'sha256':v[2],'members':v[3]} for k,v in PINS.items()},
            'checks':checks,'FD_exact_word_checks':32,'max_FD_error_over_frozen_bound':{'numerator':max(ratios).numerator,'denominator':max(ratios).denominator},
            'wire_checks':wire,'actual_counts':counts,'candidate_imports':0,'candidate_executions':0,'target_reads':0,
            'does_not_reconstruct_Q16_five_unprinted_error_strings':True,'wall_seconds':time.monotonic()-began}
        save(OUT/'REPORT.json',report)
    except BaseException as e:
        error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        save(OUT/'FAILED_PREFIX.json',{'passed':False,'error':error,'checks_completed':checks})
    save(OUT/'ERROR.original.json',error)
    files=[{'name':str(p.relative_to(OUT)),**ident(raw(p))} for p in sorted(OUT.rglob('*')) if p.is_file()]
    save(OUT/'FILE_MANIFEST.json',{'files':files})
    files.append({'name':'FILE_MANIFEST.json',**ident(raw(OUT/'FILE_MANIFEST.json'))})
    bundle=ROOT/'independent_readback_v1.original.zip'
    with zipfile.ZipFile(bundle,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for r in files:z.write(OUT/r['name'],r['name'])
    with bundle.open('rb') as f:os.fsync(f.fileno())
    with zipfile.ZipFile(bundle) as z:
        if z.namelist()!=[r['name'] for r in files]:raise ValueError('Readback archive membership')
        for r in files:
            with z.open(r['name']) as f:b=f.read((32<<20)+1)
            if ident(b)!={k:r[k] for k in ('bytes','sha256')}:raise ValueError('Readback full SHA/CRC/EOF')
    receipt={'passed':error is None,'error':error,'archive':{'path':str(bundle),**ident(raw(bundle)),'members':len(files),'full_SHA_CRC_EOF':True},
        'producer_archives_members_checked':len(checks),'new_candidate_executions':0,'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID')}
    save(ROOT/'independent_readback_v1.RECEIPT.json',receipt);print(canonical(receipt).decode(),end='')
    if error is not None:raise SystemExit(1)

if __name__=='__main__':main()
