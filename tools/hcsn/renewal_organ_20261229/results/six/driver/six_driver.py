"""Five-stage driver for one authorized, private Droidloom test emulator.
The default import has no side effects. Only the explicit CLI flag enables transport.
"""
import hashlib,io,json,os,re,struct,subprocess,sys,tempfile,time,zipfile
from pathlib import Path

PHASES=('ingest','resolve','interrupt','undo','read')
PROBE='org.hepta.sixpanel.SixProbe'
PINS={
  "AndroidManifest.xml": "ec98bdddb69f26843ad8368f45329d45b1a699ea25d3383162ce6b2c655ef00e",
  "SixActivity.java": "69ab347e7b358b2942843faa1a6e26da31b7f46ec07e4e84fd54e004c6d919b8",
  "SixBoard.java": "b6f81ce502762f5af67c0ee152a035aec31da4e9f174c6a1aa697ac6086865c8",
  "SixFlow.java": "75415c27263055abc79621c4447b69bdb9e42aba99918c1bb33364b9b7d8e61e",
  "SixProbe.java": "c26b4c88e979136acb581bdf06b46abe36e505593c402d849117fbab589eb973",
  "SixSight.java": "b2deab6439317bf1d03eee36e3f57cfd3ca73bbb0e8b8e8ed44b777f1a63d0e7",
  "six_build.py": "bda9415121c0a9fe5a7e56309cf5cfd8b221a2c7a7efb4ed8f26fcaf9cd1a914"
}
PROPERTIES={'ro.hardware':'droidloom','ro.product.model':'Droidloom',
            'ro.product.cpu.abi':'x86_64','ro.build.version.sdk':'37'}

def need(ok):
    if not ok:raise ValueError('protocol')
def sha(v):return hashlib.sha256(v).hexdigest()
def write(path,data):
    with path.open('xb') as f:
        os.fchmod(f.fileno(),0o600)
        f.write(data);f.flush();os.fsync(f.fileno())
def save(path,obj):
    write(path,(json.dumps(obj,ensure_ascii=True,sort_keys=True)+'\n').encode('ascii'))

def expected_fields(packet,order):
    # Pure transfer validation. No references or original host permutation.
    n=int.from_bytes(packet[8:12],'big')
    need(packet[:8]==b'SIXPK01\n' and order[:8]==b'SIXOR01\n')
    need(6<n<=1024 and order[8:12]==packet[8:12])
    need(len(packet)==12+6*n and len(order)==12+4*n)
    good={};invalid=wrong=0
    for j in range(n):
        y=struct.unpack_from('>6b',packet,12+6*j)
        if any(v<0 or v>=m for v,m in zip(y,(4,4,4,25,10,4))):
            invalid+=1;continue
        a,b,c,d,e,f=y
        claim=64000*(j+1)+16000*a+4000*b+1000*c+40*d+4*e+f
        if struct.unpack_from('>i',order,12+4*j)[0]!=claim:
            wrong+=1;continue
        good[j]='%02d%02d%02d%02d'%(4*a+b,25*c+d,e,f)
    k=len(good)
    need(k>=1 and invalid>=2 and wrong==3 and k+invalid+wrong==n)
    result={}
    for s,phase in enumerate(PHASES):
        version=(1,2,2,3,3)[s]
        values=''.join(str(i)+'|'+str(version)+'|'+(seq if version!=3 else '')+'\n' for i,seq in good.items())
        taps=(5*k+7,k+1,k,k+1,1)[s]
        counts=[taps+n+int(s in (0,1)),taps]+[k*int(s==i) for i in range(4)]+[
            invalid,wrong,int(s==0),int(s==0),int(s==0),int(s in (1,4)),int(s==3)]
        observed=''.join(good.get(i,'--------') for i in range(n)) if version==2 else '--------'*n
        result[phase]=dict(packet=sha(packet),order=sha(order),status='VERIFIED',phase=phase,
                counts='_'.join(map(str,counts)),state=sha(values.encode('ascii')),private_read=observed)
    return result

def staged(apk,manifest,pin):
    for path,size in ((manifest,32768),(apk,8*1024*1024)):
        need(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=size)
    encoded=manifest.read_bytes()
    need(sha(encoded)==pin)
    m=json.loads(encoded)
    need(set(m)=={'package','sha256','bytes','permissions','signature_verified','packet','order','sources'})
    need(m['sources']==PINS and m['signature_verified'] is True)
    need(type(m['permissions']) is int and m['permissions']==0)
    pkg=m['package']
    need(re.fullmatch(r'org\.hepta\.sixpanel\.t[0-9a-f]{16}',pkg))
    blob=apk.read_bytes()
    need(type(m['bytes']) is int and len(blob)==m['bytes'] and sha(blob)==m['sha256'])
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names=z.namelist()
        mandatory={'AndroidManifest.xml','classes.dex','assets/packet.bin','assets/order.bin'}
        need(len(names)==len(set(names)) and mandatory.issubset(names))
        need(all(x in mandatory or x=='resources.arsc' or x.startswith('META-INF/') for x in names))
        need(all(z.getinfo(x).file_size<=8192 for x in mandatory if x.startswith('assets/')))
        packet=z.read('assets/packet.bin');order=z.read('assets/order.bin')
    need(sha(packet)==m['packet'] and sha(order)==m['order'])
    return blob,pkg,m['sha256'],expected_fields(packet,order)

def parse(stdout,expected):
    # Preserve stdout bytes separately. Never return a reconstructed expected receipt.
    row={};codes=[]
    for line in stdout.decode('ascii').splitlines():
        if not line.strip():continue
        if line.startswith('INSTRUMENTATION_CODE: '):
            codes.append(line);continue
        need(line.startswith('INSTRUMENTATION_RESULT: '))
        key,sep,value=line[len('INSTRUMENTATION_RESULT: '):].partition('=')
        need(sep and key in expected and key not in row)
        row[key]=value
    need(codes==['INSTRUMENTATION_CODE: -1'] and row==expected)
    return row

def android(argv,timeout):
    # No shell, global input, screen capture, storage grants or access to other packages.
    r=subprocess.run(['adb',*argv],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE,timeout=timeout,check=False)
    return r.returncode,r.stdout,r.stderr

class Device:
    def __init__(self,runner,pkg,digest,pause):
        self.runner=runner;self.pkg=pkg;self.digest=digest;self.pause=pause;self.serial=None
    def args(self,*cmd):
        need(self.serial is not None)
        return ['-s',self.serial,*cmd]
    def command(self,*cmd,timeout=35):
        code,data,err=self.runner(self.args(*cmd),timeout)
        if cmd[0]=='install':
            # adb push progress may arrive on stderr. Ownership additionally
            # requires the package name and installed file hash to match.
            text=(data+b'\n'+err).decode('utf-8','replace').strip()
            need('Failure' not in text and 'failed' not in text)
            return code,text
        need(not err.strip())
        return code,data.decode('ascii').strip()
    def check_target(self):
        status,listing,err=self.runner(['devices'],15)
        lines=[x.strip() for x in listing.decode('ascii').splitlines() if x.strip()]
        need(not status and not err.strip() and len(lines)==2 and lines[0]=='List of devices attached')
        pair=lines[1].split()
        need(len(pair)==2 and pair[1]=='device' and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}',pair[0]))
        need(self.serial is None or self.serial==pair[0])
        self.serial=pair[0]
        for key,value in PROPERTIES.items():need(self.command('shell','getprop',key)==(0,value))
    def status(self):
        rc,path=self.command('shell','pm','path',self.pkg)
        if rc in (0,1) and not path:
            need(self.command('shell','pm','list','packages',self.pkg)==(0,''))
            return 'absent'
        need(rc==0 and re.fullmatch(r'package:/data/app/(?:[A-Za-z0-9_~=+-]+/)?'+
             re.escape(self.pkg)+r'-[A-Za-z0-9_~=+-]+/base\.apk',path))
        rc,text=self.command('shell','sha256sum',path[8:])
        need(rc==0 and text.split()==[self.digest,path[8:]])
        return 'ours'
    def owned(self):
        self.check_target()
        need(self.status()=='ours')
        need(self.command('shell','pm','list','instrumentation',self.pkg)==(
                0,'instrumentation:'+self.pkg+'/'+PROBE+' (target='+self.pkg+')'))
    def cleanup(self,confirmed,ambiguous):
        # Never remove on an unverified install, a changed device or a changed APK.
        # A lost install acknowledgement is deliberately not an ownership grant.
        uninstalled=False
        for attempt in range(5):
            if attempt:self.pause(.6)
            try:
                self.check_target()
                state=self.status()
                if state=='absent':
                    if ambiguous and not confirmed:continue
                    return 'confirmed_absent'
                if not confirmed:return 'manual_review'
                if not uninstalled:
                    uninstalled=True
                    self.command('uninstall',self.pkg,timeout=90)
            except Exception:continue
        return 'manual_review'
    def stage(self,phase,receipt_dir,expected):
        self.owned()
        args=self.args('shell','am','instrument','-w','-e','stage',phase,self.pkg+'/'+PROBE)
        try:
            rc,out,err=self.runner(args,180)
        except subprocess.TimeoutExpired as e:
            write(receipt_dir/(phase+'.stdout'),e.output or b'')
            write(receipt_dir/(phase+'.stderr'),e.stderr or b'')
            raise
        write(receipt_dir/(phase+'.stdout'),out)
        write(receipt_dir/(phase+'.stderr'),err)
        need(not rc and not err.strip())
        row=parse(out,expected)
        self.owned()
        return row

def run(apk,manifest,pin,root,runner,pause=time.sleep):
    """Only return a sanitized summary. All phase values remain under root."""
    start=time.monotonic()
    summary=dict(success=False,step='input',cleanup='not_attempted',complete_stages=0,elapsed_ms={})
    confirmed=False;attempted=False;ambiguous=False;records={}
    try:
        blob,pkg,digest,expected=staged(Path(apk),Path(manifest),pin)
        target=Device(runner,pkg,digest,pause)
        summary['step']='target'
        target.check_target()
        summary['step']='vacant'
        need(target.status()=='absent')
        with tempfile.TemporaryDirectory(prefix='staging_',dir=root) as td:
            tmp=Path(td)/'lab.apk';write(tmp,blob)
            summary['step']='install'
            attempted=True;ambiguous=True
            rc,reply=target.command('install','-R','-t','--no-streaming',str(tmp),timeout=100)
            need(not rc and re.search(r'(?m)^Success\s*$',reply))
            confirmed=True;ambiguous=False
        summary['step']='attestation'
        for k in range(10):
            try:
                target.owned()
                break
            except Exception:
                if k==9:raise
                pause(.7)
        for stage in PHASES:
            summary['step']=stage;t0=time.monotonic()
            records[stage]=target.stage(stage,root,expected[stage])
            summary['elapsed_ms'][stage]=round(1000*(time.monotonic()-t0))
            summary['complete_stages']=len(records)
        summary['step']='cleanup'
    except BaseException:
        pass
    finally:
        if attempted:
            try:summary['cleanup']=target.cleanup(confirmed,ambiguous)
            except BaseException:summary['cleanup']='manual_review'
        complete=len(records)==len(PHASES)
        save(root/('phases.json' if complete else 'partial.json'),records)
        if complete and summary['cleanup']=='confirmed_absent':
            summary['step']='complete';summary['success']=True
        summary['elapsed_total_ms']=round(1000*(time.monotonic()-start))
        save(root/'summary.json',summary)
    return summary

def cli(args,runner,base='/tmp',pause=time.sleep):
    # Only the randomly generated directory is printed, never arguments or receipt data.
    if len(args)!=4 or args[0]!='--pocket4':return 2
    os.umask(0o077)
    try:
        root=Path(tempfile.mkdtemp(prefix='six_receipts_',dir=base))
        print(json.dumps({'directory':str(root)}),flush=True)
        summary=run(*args[1:],root,runner,pause)
        return 0 if summary['success'] else 1
    except BaseException:return 2
if __name__=='__main__':raise SystemExit(cli(sys.argv[1:],android))
