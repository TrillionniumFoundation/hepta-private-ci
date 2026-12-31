"""Five-stage driver for one authorized, private Droidloom test emulator.
The default import has no side effects. Only the explicit CLI flag enables transport.
"""
import hashlib,io,json,os,re,struct,subprocess,sys,tempfile,time,zipfile
from pathlib import Path

PHASES=('ingest','resolve','interrupt','undo','read')
PROBE='org.hepta.dishpanel.DishProbe'
PINS={
  "AndroidManifest.xml": "1978b99c49025cbc5e564fc164350ef04d6a7c63bc40041959152e8d20ae770a",
  "DishActivity.java": "ecb9acc48e4afa0994a797b63e08e1482e4266228c3cca6accbd3838caff200e",
  "DishBoard.java": "2523feedb79d39d0d19becd00f30e64e3474d115ad5a9a39e7c2d944047e0252",
  "DishFlow.java": "20312b477d3a8545ba45fd215b1982bd9507420d1332183293f844b1e82ec8a8",
  "DishProbe.java": "2484d866d19b0362fb98c0c9421976aeb7271c99fed5c599cd821ee658f1a60c",
  "DishSight.java": "f0a6d25026465949574d29d7fb3a5a5073ed6c4d2c0040ec1aaa3f5655d13a13",
  "dish_build.py": "d6b9497bf381313b080be40e9e547dbe69ceca24560ed00a1e6cce8e540d7258"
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
    # Independently frozen host digests, no per-command references or inputs transmitted back to the APK.
    need(sha(packet)=='be293c5df6a4b50ea18487b6e134e0c141f610433d2162e8c7749cfe9f843c53' and sha(order)=='9186fe20018773df8e0edc59080fb9ea59253c346b75efbe8807f85af5848f69')
    phases={
      "ingest": {
        "counts": "432_200_92_0_0_0_124_8_8",
        "private_read": "5a40bc1dbea5ec8358dcd453d7605fcd07a3d42783cf2cee9702a11ef905fd21",
        "state": "e41ab538927219327af7580759c776a099f101163fdd20cc3d63c4631cac88bb"
      },
      "interrupt": {
        "counts": "308_92_0_0_92_0_124_0_0",
        "private_read": "aba627e02bc02d5c00e8764756116ea1d3072c950b3b61b9b57c2cda264d0631",
        "state": "9f7ec9d2933fa9571d39f0f81e3c9cfd1263f29311af257f5ae55a4aa1fad443"
      },
      "read": {
        "counts": "216_0_0_0_0_0_124_0_0",
        "private_read": "d430eb35e52c7ab27a9abb56ddc782c446142dfabe5d637bb76e4d51ac061681",
        "state": "624e636c5f5ab10459d22e5a70568c6fe0fafb7b9ef12bdbc687ba7a55d8ce0b"
      },
      "resolve": {
        "counts": "308_92_0_92_0_0_124_0_0",
        "private_read": "aba627e02bc02d5c00e8764756116ea1d3072c950b3b61b9b57c2cda264d0631",
        "state": "9f7ec9d2933fa9571d39f0f81e3c9cfd1263f29311af257f5ae55a4aa1fad443"
      },
      "undo": {
        "counts": "308_92_0_0_0_92_124_0_0",
        "private_read": "d430eb35e52c7ab27a9abb56ddc782c446142dfabe5d637bb76e4d51ac061681",
        "state": "624e636c5f5ab10459d22e5a70568c6fe0fafb7b9ef12bdbc687ba7a55d8ce0b"
      }
    }
    return {s:dict(packet=sha(packet),order=sha(order),phase=s,status='VERIFIED',**phases[s]) for s in PHASES}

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
    need(re.fullmatch(r'org\.hepta\.dishpanel\.t[0-9a-f]{16}',pkg))
    blob=apk.read_bytes()
    need(type(m['bytes']) is int and len(blob)==m['bytes'] and sha(blob)==m['sha256'])
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names=z.namelist()
        mandatory={'AndroidManifest.xml','classes.dex','assets/packet.bin','assets/order.bin'}
        need(len(names)==len(set(names)) and mandatory.issubset(names))
        need(all(x in mandatory or x=='resources.arsc' or x.startswith('META-INF/') for x in names))
        need(all(z.getinfo(x).file_size<=32768 for x in mandatory if x.startswith('assets/')))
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
        root=Path(tempfile.mkdtemp(prefix='dish_receipts_',dir=base))
        print(json.dumps({'directory':str(root)}),flush=True)
        summary=run(*args[1:],root,runner,pause)
        return 0 if summary['success'] else 1
    except BaseException:return 2
if __name__=='__main__':raise SystemExit(cli(sys.argv[1:],android))
