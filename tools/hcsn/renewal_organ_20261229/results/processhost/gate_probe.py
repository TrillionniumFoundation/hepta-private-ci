"""Only the dedicated Droidloom test host, random zero-permission package.
All input is a pinned, hand-written English fixture supplied at invocation.
"""
import sys,hashlib,json,os,re,time,zipfile,gzip,base64,subprocess
from pathlib import Path
def check(x,label):
    if not x:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def probe(root):
    m=json.loads((root/'gate_build.json').read_bytes())
    expected=json.loads((root/'gate_reference.json').read_bytes())
    apk=root/'gates.apk';data=(root/'paragraphs.txt').read_bytes()
    pkg=m['package']
    check(re.fullmatch(r'org\.hepta\.gate\.t[0-9a-f]{16}',pkg),'name')
    check(m['permissions']==0 and m['signature_verified'],'staging')
    check(sha(apk.read_bytes())==m['sha256'],'immutable apk')
    check(sha(data)==expected['input']['sha256']=='154e81ccb7689a03d1715c35923bf479913e1925154ccec5fe4b5f75868feb9e','fixture')
    with zipfile.ZipFile(apk) as z:
        check(sha(z.read('assets/process_gates.bin'))==expected['binary']=='82ba67c68c56dc0272f6cd3618d8e059e7dbb6b41a2bad57d41ce4b2d9c85c7c','bank')
        check(set(k for k in z.namelist()if k.startswith('assets/'))=={'assets/process_gates.bin'},'asset roster')
    dev=subprocess.run(['adb','devices'],capture_output=True,timeout=15)
    items=[x.split() for x in dev.stdout.decode().splitlines()[1:] if x.strip()]
    check(dev.returncode==0 and len(items)==1 and len(items[0])>1 and items[0][1]=='device','single test device')
    def adb(*cmd,timeout=45):
        try:
            r=subprocess.run(['adb','-s',items[0][0],*cmd],capture_output=True,timeout=timeout)
        except Exception:
            return 99,''
        return r.returncode,(r.stdout+r.stderr).decode(errors='replace').strip()
    for k,v in [('ro.hardware','droidloom'),('ro.product.model','Droidloom'),('ro.product.cpu.abi','x86_64'),('ro.build.version.sdk','37')]:
        check(adb('shell','getprop',k)==(0,v),'test host identity')
    def absent():
        code,t=adb('shell','pm','path',pkg)
        return code in (0,1) and not t
    def verified():
        s,loc=adb('shell','pm','path',pkg)
        if s or not re.fullmatch(r'package:/data/app/[A-Za-z0-9~_=./-]+/base\.apk',loc) or '/'+pkg+'-' not in loc:return False
        s,d=adb('shell','sha256sum',loc[8:])
        return s==0 and d.split()[:1]==[m['sha256']]
    check(absent() and adb('shell','pm','list','packages',pkg)==(0,''),'package conflict')
    start=time.monotonic();component=pkg+'/org.hepta.gate.GateProbe'
    steps=[]
    def run(op,g,alter=False):
        check(verified(),'owner mismatch')
        b=data if not alter else data+b"pen|A pen rests on a tray.\n"
        encoded=base64.urlsafe_b64encode(gzip.compress(b,mtime=0)).decode('ascii')
        check(re.fullmatch(r'[A-Za-z0-9_-]+=*',encoded),'payload')
        tick=time.monotonic()
        s,reply=adb('shell','am','instrument','-w','-e','op',op,'-e','packet',encoded,component,timeout=45)
        elapsed=time.monotonic()-tick
        check(s==0 and 'INSTRUMENTATION_CODE: -1' in reply,'instrumentation')
        raw=re.findall(r'(?m)^INSTRUMENTATION_RESULT: receipt=([A-Za-z0-9,]+)\s*$',reply)
        target='REJECTED' if g<0 else str(g)+','+expected['expected'][g%2]
        check(raw==[target],'readback')
        steps.append(dict(operation=op,generation=g,altered=alter,receipt_digest=sha(target.encode()),micros=int(elapsed*1e6)))
    try:
        status,reply=adb('install','-R','-t','--no-streaming',str(apk),timeout=95)
        check(status==0 and re.search(r'(?m)^Success\s*$',reply),'installation')
        for ready in range(8):
            if verified() and adb('shell','pm','list','instrumentation',pkg)==(0,'instrumentation:'+component+' (target='+pkg+')'):break
            time.sleep(1)
        else:raise RuntimeError('not ready')
        run('select',-1)
        run('init',0)
        run('init',-1)
        run('select',-1,True)
        run('select',1)
        run('select',-1)
        run('retain',1)
        run('undo',2)
        run('select',-1)
        run('retain',-1)
        run('reopen',2)
    finally:
        for attempt in range(6):
            if verified():adb('uninstall',pkg,timeout=80)
            if absent() and adb('shell','pm','list','packages',pkg)==(0,''):break
            time.sleep(1)
        else:raise RuntimeError('cleanup not confirmed')
    return dict(program=sha(Path(__file__).read_bytes()),apk=m['sha256'],hardware='Droidloom',
        abi='x86_64',api=37,permissions=0,verified=True,readback=steps,
        parameters=expected['binary'],input=sha(data),matches_reference=True,
        uninstalled=True,seconds=time.monotonic()-start,ready_tries=ready+1,cleanup_tries=attempt+1)
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(probe(Path.cwd()),sort_keys=True,indent=1))
