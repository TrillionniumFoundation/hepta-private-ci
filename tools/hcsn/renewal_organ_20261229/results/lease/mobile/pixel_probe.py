"""Run the zero-permission probe only on the explicitly connected Droidloom test host.
One unexported activity and its own PixelCopy window only. Only a private virtual display. No device-wide input or screenshots.
"""
import json,hashlib,subprocess,sys,re,time,zipfile
from pathlib import Path
def check(x,label):
    if not x:raise ValueError(label)
def run(apk,receipt):
    m=json.loads(receipt.read_bytes())
    pkg=m['package']
    check(re.fullmatch(r'org\.hepta\.pixels\.t[0-9a-f]{16}',pkg),'name')
    check(m['permissions']==0 and m['signature_verified'],'staging')
    check(hashlib.sha256(apk.read_bytes()).hexdigest()==m['sha256'],'immutable apk')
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
    adopted=False
    verified_ready=False
    result={}
    failure=None
    expected={}
    for mode in ['ingest','interrupt','undo','read']:
        x=hashlib.sha256()
        for i in range(48):
            seq=11 if i%4 in (0,3) else 11+10*((i//4)%4//2)+(i//4)%2
            x.update(bytes((i,seq,1)if mode in ['ingest','interrupt']else (i,0,2)))
        expected[mode]=x.hexdigest()
    try:
        status,reply=adb('install','-R','-t','--no-streaming',str(apk),timeout=100)
        check(status==0 and re.search(r'(?m)^Success\s*$',reply),'install')
        adopted=True
        for ready in range(10):
            if verified() and adb('shell','pm','list','instrumentation',pkg)==(0,'instrumentation:'+pkg+'/org.hepta.pixels.PixelProbe (target='+pkg+')'):
                verified_ready=True
                break
            time.sleep(1)
        check(verified_ready,'package')
        for phase,digest in expected.items():
            check(verified(),'before stage')
            s,log=adb('shell','am','instrument','-w','-e','stage',phase,pkg+'/org.hepta.pixels.PixelProbe',timeout=150)
            diagnostic=re.findall(r'(?m)^INSTRUMENTATION_RESULT: diagnostic=([a-zA-Z0-9_]{1,85})\s*$',log)
            if diagnostic:raise ValueError(phase+' '+diagnostic[0])
            check(s==0 and 'INSTRUMENTATION_CODE: -1' in log,'instrument '+phase)
            def value(k):
                hits=re.findall(r'(?m)^INSTRUMENTATION_RESULT: '+k+r'=([0-9a-zA-Z_]+)\s*$',log)
                check(len(hits)==1,k)
                return hits[0]
            check(value('phase')==phase and value('state')==digest and value('status')=='VERIFIED','state')
            fields=['frames','touches','saves','undo','rolled','stale','blocked','retried','recall','pixel_frames','view_frames','private_presentation','fallback_reason']
            numbers=list(map(int,value('counts').split('_')))
            check(len(numbers)==len(fields),'count')
            d=dict(zip(fields,numbers))
            if phase=='ingest':
                check(d['saves']==d['blocked']==d['retried']==d['recall']==48 and d['touches']==192 and d['frames']==552,'ingest')
                d['model']=value('model')
                d['numeric']=value('numeric')
                d['audit_us']=int(value('audit_us'))
                names=['writes','steps','renewals','changed_pairs','changed_first','changed_second','same_layout','base','joint','hidden','restored','relay_us']
                raw=list(map(int,value('behavior').split('_')))
                check(len(raw)==len(names),'behavior')
                d['behavior']=dict(zip(names,raw))
                check(d['model']==m['sources']['lease.dat']=='b64183d01df7810ffdbf592ce56725a04277ab7fe2f4e6285c0bb5e42b2de7b0','model')
                check(d['numeric']=='0bd7621721645a19a50b03323290b73efcfa904a1836653451026d739525b1de','numeric')
                check(raw[:-1]==[432,960,48,9,6,6,36,3,12,12,3],'controlled effects')
            if phase=='interrupt':check(d['rolled']==d['touches']==48 and d['frames']==96,'interrupt')
            if phase=='undo':check(d['undo']==d['stale']==48 and d['touches']==96 and d['frames']==144,'undo')
            if phase=='read':check(d['frames']==48 and d['touches']==0,'read')
            check(d['frames']==d['pixel_frames'] and not d['view_frames'] and d['private_presentation']==1 and d['fallback_reason']==0,'no fallback')
            d['ordered_sqlite_sha256']=value('state')
            result[phase]=d
    except ValueError as e:
        failure=str(e)if re.fullmatch(r'[A-Za-z0-9 _]{1,120}',str(e))else 'invalid result'
    except Exception as e:
        failure=type(e).__name__
    finally:
        for attempt in range(6):
            if verified():
                status,reply=adb('uninstall',pkg,timeout=90)
                if not status and 'Success' in reply:adopted=False
            if absent() and adb('shell','pm','list','packages',pkg)==(0,''):break
            time.sleep(1)
        else:raise RuntimeError('cleanup unconfirmed')
    return dict(test_only=True,api=37,apk_sha256=m['sha256'],one_ready=True,hardware='Droidloom',abi='x86_64',permissions=0,
        signed_digest_verified=verified_ready,uninstalled=True,phases=result,success=failure is None,
        error=failure,seconds=round(time.monotonic()-t0,3))
if __name__=='__main__':
    try:status=run(Path(sys.argv[1]),Path(sys.argv[2]))
    except Exception as e:
        print(json.dumps(dict(success=False,error=type(e).__name__,cleanup_confirmed=False)))
        sys.exit(2)
    print(json.dumps(status,sort_keys=True))
    if not status['success']:sys.exit(1)
