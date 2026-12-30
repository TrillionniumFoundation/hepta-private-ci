"""Only the dedicated Droidloom test host, random zero-permission package.
All input is a pinned, hand-written English fixture supplied at invocation.
"""
import sys,hashlib,json,os,re,time,zipfile,base64,subprocess
from pathlib import Path
def check(x,label):
    if not x:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def probe(root):
    m=json.loads((root/'span_build_receipt.json').read_bytes())
    expected=json.loads((root/'span_reference.json').read_bytes())
    apk=root/'span_lab.apk';data=(root/'span_fixture.txt').read_bytes()
    pkg=m['package']
    check(re.fullmatch(r'org\.hepta\.gate\.s[0-9a-f]{16}',pkg),'name')
    check(m['permissions']==0 and m['signature_verified'],'staging')
    check(sha(apk.read_bytes())==m['sha256'],'immutable apk')
    check(sha(data)==expected['input_sha']=='b011b69fe4fb948b752f8396b1a3999f0132d7e6022392a9e4a4821b7df1035f','fixture')
    with zipfile.ZipFile(apk) as z:
        check(sha(z.read('assets/process_gates.bin'))==m['sources']['process_gates.bin']=='82ba67c68c56dc0272f6cd3618d8e059e7dbb6b41a2bad57d41ce4b2d9c85c7c','gate')
        check(sha(z.read('assets/span.bin'))==m['sources']['span.bin']=='2addc6ce66101b26835d7dfc28e63ad433ba64c860302809c925fc88abddaa50','weights')
        check(sha(z.read('lib/x86_64/libspan.so'))==m['sources']['android/libspan.so']=='d981425acc2f301527f707fadef149724dc44c2533a38a9ac1c5023b15a199da','native HIA')
        check(sha(z.read('lib/x86_64/libspanjni.so'))==m['sources']['android/libspanjni.so']=='83d43d1089ba499021edea1c8be70a32691011a0b195aab938485c4cd9f2fb39','JNI adapter')
        check(len(set(z.namelist()))==len(z.namelist()) and {p for p in z.namelist() if p.startswith("lib/")}=={'lib/x86_64/libspan.so','lib/x86_64/libspanjni.so'},'library roster')
        check(set(k for k in z.namelist()if k.startswith('assets/'))=={'assets/process_gates.bin','assets/span.bin'},'asset roster')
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
    start=time.monotonic();component=pkg+'/org.hepta.gate.SpanProbe'
    steps=[]
    def run(op,g,alter=''):
        check(verified(),'owner mismatch')
        b=data.replace(b'16 Wait.',b'17 Wait.') if alter=='different' else data.replace(b'drawer',b'atrium') if alter=='unknown' else data
        encoded=base64.urlsafe_b64encode(b).decode('ascii')
        check(re.fullmatch(r'[A-Za-z0-9_-]+=*',encoded),'payload')
        tick=time.monotonic()
        s,reply=adb('shell','am','instrument','-w','-e','op',op,'-e','packet',encoded,component,timeout=45)
        elapsed=time.monotonic()-tick
        if s!=0 or 'INSTRUMENTATION_CODE: -1' not in reply:
            match=re.search(r'(?m)^INSTRUMENTATION_RESULT: failed=([A-Za-z0-9_]+)\s*$',reply)
            raise RuntimeError('instrumentation '+(match[1]if match else 'no result'))
        raw=re.findall(r'(?m)^INSTRUMENTATION_RESULT: receipt=([A-Za-z0-9,]+)\s*$',reply)
        target=expected['expected'][str(g)]
        check(len(raw)==1 and raw[0][:-65]==target and re.fullmatch(r',[0-9a-f]{64}',raw[0][-65:]),'readback')
        steps.append(dict(operation=op,generation=g,altered=alter,receipt_digest=sha(target.encode()),micros=int(elapsed*1e6),frame=raw[0][-64:]))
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
        run('select',-1,'different')
        run('select',-1,'unknown')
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
        parameters=m['sources']['span.bin'],native=m['sources']['android/libspan.so'],adapter=m['sources']['android/libspanjni.so'],input=sha(data),matches_reference=True,
        uninstalled=True,seconds=time.monotonic()-start,ready_tries=ready+1,cleanup_tries=attempt+1)
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(probe(Path.cwd()),sort_keys=True,indent=1))