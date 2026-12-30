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
    check(re.fullmatch(r'org\.hepta\.story\.t[0-9a-f]{16}',pkg),'name')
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
    check(sdk=='37','test api')
    def absent():
        code,t=adb('shell','pm','path',pkg)
        return code in (0,1) and not t
    def verified():
        s,loc=adb('shell','pm','path',pkg)
        if s or not re.fullmatch(r'package:/data/app/[A-Za-z0-9~_=./-]+/base\.apk',loc) or '/'+pkg+'-' not in loc:return False
        s,d=adb('shell','sha256sum',loc[8:])
        return s==0 and d.split()[:1]==[m['sha256']]
    check(absent(),'already present or not verifiable')
    t0=time.monotonic()
    status,reply=adb('install','-R','-t','--no-streaming',str(apk),timeout=100)
    if status!=0 or not re.search(r'(?m)^Success\s*$',reply):
        problem=re.search(r'INSTALL_[A-Z_]+',reply)
        raise RuntimeError('install '+(problem.group(0) if problem else 'not completed'))
    try:
        for ready in range(8):
            if verified() and adb('shell','pm','list','instrumentation',pkg)==(0,'instrumentation:'+pkg+'/org.hepta.story.StoryProbe (target='+pkg+')'):break
            time.sleep(1)
        else:raise RuntimeError('not ready')
        s,log=adb('shell','am','instrument','-w',pkg+'/org.hepta.story.StoryProbe',timeout=240)
        if s or 'status=REOPENED' not in log: print('probe',s,log[:480],file=sys.stderr)
        r=re.search(r'(?m)^INSTRUMENTATION_RESULT: failure=([a-zA-Z0-9_.]+)',log)
        check(s==0 and 'INSTRUMENTATION_CODE: -1' in log and 'status=REOPENED' in log,
            'test '+(r.group(1) if r else 'not confirmed'))
        got=[]
        for i in range(6):
            row=re.search(r'(?m)^INSTRUMENTATION_RESULT: head'+str(i)+r'=([0-9a-f]{64})',log)
            check(row is not None,'missing decision')
            got.append(row.group(1))
        check(got==expected['heads'],'mismatched outputs')
        for k in ('trace','report','rows'):
            row=re.search(r'(?m)^INSTRUMENTATION_RESULT: '+k+r'=([a-f0-9,]+)',log)
            check(row is not None and row.group(1)==str(expected[k]),k)
        replay=re.search(r'(?m)^INSTRUMENTATION_RESULT: replay=([0-9]+)',log)
        check(replay is not None and int(replay.group(1))>expected['fields']['events'],'reopen')
    finally:
        for attempt in range(5):
            if verified():
                s,msg=adb('uninstall',pkg,timeout=80)
                if s or 'Success' not in msg: print('remove',s,msg[:120],file=sys.stderr)
            if absent() and adb('shell','pm','list','packages',pkg)==(0,''):break
            time.sleep(1)
        else: raise RuntimeError('cleanup')
    return dict(program=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        apk=m['sha256'],hardware='Droidloom',abi='x86_64',api=sdk,zero_permissions=True,
        rows=expected['rows'],events_with_replay=int(replay.group(1)),heads=got,trace=expected['trace'],report=expected['report'],sqlite_reopened=1,rollback=True,uninstalled=True,verified_on_device=True,ready_tries=ready+1,cleanup_tries=attempt+1,seconds=time.monotonic()-t0)
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),json.loads(Path(sys.argv[3]).read_bytes())),indent=1,sort_keys=True))
