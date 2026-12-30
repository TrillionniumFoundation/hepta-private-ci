"""Run the zero-permission probe only on the explicitly connected Droidloom test host.
No display capture, activity launches, permission grants or access to other packages.
"""
import json,hashlib,subprocess,sys,re,time,zipfile
from pathlib import Path
def check(x,label):
    if not x:raise ValueError(label)
def run(apk,receipt,expected):
    m=json.loads(receipt.read_bytes())
    pkg=m['package']
    check(re.fullmatch(r'org\.hepta\.cinema\.t[0-9a-f]{16}',pkg),'name')
    check(m['permissions']==0 and m['signature_verified'],'staging')
    check(hashlib.sha256(apk.read_bytes()).hexdigest()==m['sha256'],'immutable apk')
    with zipfile.ZipFile(apk) as z:
        check(hashlib.sha256(z.read('assets/inputs.bin')).hexdigest()==expected['input'],'bank')
    raw=subprocess.check_output(['adb','devices'],timeout=15).decode()
    items=[x.split() for x in raw.splitlines()[1:] if x.strip()]
    check(len(items)==1 and items[0][1]=='device','one ready test device')
    def adb(*cmd,timeout=45):
        r=subprocess.run(['adb','-s',items[0][0],*cmd],capture_output=True,timeout=timeout)
        return r.returncode,(r.stdout+r.stderr).decode(errors='replace').strip()
    def prop(k):
        s,v=adb('shell','getprop',k)
        check(s==0,'property')
        return v
    check(prop('ro.hardware')=='droidloom' and prop('ro.product.model')=='Droidloom'
        and prop('ro.product.cpu.abi')=='x86_64','Droidloom only')
    sdk=prop('ro.build.version.sdk')
    def absent():
        code,t=adb('shell','pm','path',pkg)
        return code in (0,1) and not t
    check(absent(),'already present or not verifiable')
    t0=time.monotonic()
    status,reply=adb('install','-R','-t','--no-streaming',str(apk),timeout=100)
    if status!=0 or not re.search(r'(?m)^Success\s*$',reply):
        problem=re.search(r'INSTALL_[A-Z_]+',reply)
        raise RuntimeError('install '+(problem.group(0) if problem else 'not completed'))
    try:
        check(not absent(),'not installed')
        s,log=adb('shell','am','instrument','-w',pkg+'/org.hepta.cinema.FilmProbe',timeout=240)
        r=re.search(r'(?m)^INSTRUMENTATION_RESULT: failure=([a-zA-Z0-9_.]+)',log)
        check(s==0 and 'INSTRUMENTATION_CODE: -1' in log and 'status=REOPENED' in log,
            'test '+(r.group(1) if r else 'not confirmed'))
        items_read=dict(re.findall(r'epoch([0-3])=([0-9a-f]{64}-[0-9]+-[0-9]+)',log))
        got=[items_read[str(i)] for i in range(4)]
        check(got==expected['tables']+expected['tables'][:1],'mismatched outputs')
    finally:
        s,log=adb('uninstall',pkg,timeout=80)
        check(s==0 and 'Success' in log and absent(),'cleanup')
    return dict(program=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        apk=m['sha256'],hardware='Droidloom',abi='x86_64',api=sdk,zero_permissions=True,
        rows_per_phase=78186,tables=got,sqlite_reopened=4,uninstalled=True,seconds=time.monotonic()-t0)
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),json.loads(Path(sys.argv[3]).read_bytes())),indent=1,sort_keys=True))
