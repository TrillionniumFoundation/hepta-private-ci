"""Five-stage driver for one authorized, private Droidloom test emulator.
The default import has no side effects. Only the explicit CLI flag enables transport.
"""
import hashlib,io,json,os,re,struct,subprocess,sys,tempfile,time,zipfile
from pathlib import Path

PHASES=('base','interrupt','edit','undo','verify')
PROBE='org.hepta.intentlab.IntentProbe'
PINS={
  "AndroidManifest.xml": "b84138fa16cfc35dfe21542c66887059f47736916f5c3d37835d8fdb8167f013",
  "Route.java": "32d76ba169d66056b524b712dbbbd72024a55baf17a65aa30c70591acf644636",
  "DraftStore.java": "7c82a88ce13c6b9f78aa468507283f540a058ca868a5147fff5a9cf15008d945",
  "IntentProbe.java": "c06747193873060d2bacb60fde641ed125469e6759355a7a8359be786edd1065",
  "bridge.c": "8524d6dcc9bb82a61e87373648f8c76adbcaeb13d90302ada118089f31c3a847",
  "terms.txt": "6303847fae52d146e4c7722363cbe91a6195163dbb6d17144492eb98dd0a63e9",
  "requests.tsv": "ffc9e6ba1d167ebba1fbf1ee9c67e2624cb99a962428c88243ff37fcf5880182",
  "intent_build.py": "d2014d6d68960676f4808cec03441f185ae5513996d4d89029916597ad28b5b2"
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

def expected_fields():
    # Offline, three pre-locked decisions streams and an independently computed database snapshot.
    return {
      "base": {
        "phase": "base",
        "status": "VERIFIED",
        "streams": "8f2079e3a2c450ced7a4337d4529ab5896246b31e0681e6ae502eac3b6f97f24_2d7afea4795113821a78075969255cb756847d89e6bde6b6ee597d9fed8a9f81_2bec72439527299954a54badc4770d1d9e76b87c4935c9dcf6bc84d66f8f6b5d",
        "decisions": "70a3f9c83d28120df25c151c7a5df9986da4f5615135c4c61053e919ef724c88",
        "state": "0_-1_0_e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855_1_0_12_26a4211f8d521751262c84f525c891f4ae4bec345062d1bf49b9f32932089a37"
      },
      "interrupt": {
        "phase": "interrupt",
        "status": "VERIFIED",
        "streams": "8f2079e3a2c450ced7a4337d4529ab5896246b31e0681e6ae502eac3b6f97f24_2d7afea4795113821a78075969255cb756847d89e6bde6b6ee597d9fed8a9f81_2bec72439527299954a54badc4770d1d9e76b87c4935c9dcf6bc84d66f8f6b5d",
        "decisions": "70a3f9c83d28120df25c151c7a5df9986da4f5615135c4c61053e919ef724c88",
        "state": "1_0_12_26a4211f8d521751262c84f525c891f4ae4bec345062d1bf49b9f32932089a37_1_0_12_26a4211f8d521751262c84f525c891f4ae4bec345062d1bf49b9f32932089a37"
      },
      "edit": {
        "phase": "edit",
        "status": "VERIFIED",
        "streams": "8f2079e3a2c450ced7a4337d4529ab5896246b31e0681e6ae502eac3b6f97f24_2d7afea4795113821a78075969255cb756847d89e6bde6b6ee597d9fed8a9f81_2bec72439527299954a54badc4770d1d9e76b87c4935c9dcf6bc84d66f8f6b5d",
        "decisions": "70a3f9c83d28120df25c151c7a5df9986da4f5615135c4c61053e919ef724c88",
        "state": "1_0_12_26a4211f8d521751262c84f525c891f4ae4bec345062d1bf49b9f32932089a37_2_1_16_7782c3d8d623870fcc0a8c83724525af3cfff1b6b5ae9114a7d8be9424c2d733"
      },
      "undo": {
        "phase": "undo",
        "status": "VERIFIED",
        "streams": "8f2079e3a2c450ced7a4337d4529ab5896246b31e0681e6ae502eac3b6f97f24_2d7afea4795113821a78075969255cb756847d89e6bde6b6ee597d9fed8a9f81_2bec72439527299954a54badc4770d1d9e76b87c4935c9dcf6bc84d66f8f6b5d",
        "decisions": "70a3f9c83d28120df25c151c7a5df9986da4f5615135c4c61053e919ef724c88",
        "state": "2_1_16_7782c3d8d623870fcc0a8c83724525af3cfff1b6b5ae9114a7d8be9424c2d733_3_0_12_26a4211f8d521751262c84f525c891f4ae4bec345062d1bf49b9f32932089a37"
      },
      "verify": {
        "phase": "verify",
        "status": "VERIFIED",
        "streams": "8f2079e3a2c450ced7a4337d4529ab5896246b31e0681e6ae502eac3b6f97f24_2d7afea4795113821a78075969255cb756847d89e6bde6b6ee597d9fed8a9f81_2bec72439527299954a54badc4770d1d9e76b87c4935c9dcf6bc84d66f8f6b5d",
        "decisions": "70a3f9c83d28120df25c151c7a5df9986da4f5615135c4c61053e919ef724c88",
        "state": "3_0_12_26a4211f8d521751262c84f525c891f4ae4bec345062d1bf49b9f32932089a37_3_0_12_26a4211f8d521751262c84f525c891f4ae4bec345062d1bf49b9f32932089a37"
      }
    }

def staged(apk,manifest,pin):
    for path,size in ((manifest,32768),(apk,8*1024*1024)):
        need(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=size)
    encoded=manifest.read_bytes()
    need(sha(encoded)==pin)
    m=json.loads(encoded)
    need(set(m)=={'package','sha256','bytes','permissions','signature_verified','packet','native','deps','sources'})
    need(m['sources']==PINS and m['signature_verified'] is True)
    need(type(m['permissions']) is int and m['permissions']==0)
    pkg=m['package']
    need(re.fullmatch(r'org\.hepta\.intentlab\.t[0-9a-f]{16}',pkg))
    blob=apk.read_bytes()
    need(type(m['bytes']) is int and len(blob)==m['bytes'] and sha(blob)==m['sha256'])
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names=z.namelist()
        mandatory={'AndroidManifest.xml','classes.dex','lib/x86_64/libroute.so','assets/lanes.bin','assets/terms.txt','assets/requests.tsv'}
        need(len(names)==len(set(names)) and mandatory.issubset(names))
        need(all(x in mandatory or x=='resources.arsc' or x.startswith('META-INF/') for x in names))
        need(all(0<z.getinfo(x).file_size<409600 for x in mandatory))
        need(sha(z.read('assets/lanes.bin'))==m['packet']=='1976a19ee74e972278748844aa1f2a9b9fbee24ca28d4853b5d1ff9f8d83b5bf')
        for name in ('terms.txt','requests.tsv'):need(sha(z.read('assets/'+name))==PINS[name])
        need(sha(z.read('lib/x86_64/libroute.so'))==m['native']=='8812792e7d1145970e864460d2b58cd2b7668450f263dedf37b41fd60e506b0a')
        need(set(m['deps'])=={'libc.so','libdl.so'})
    return blob,pkg,m['sha256'],expected_fields()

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
        root=Path(tempfile.mkdtemp(prefix='intent_receipts_',dir=base))
        print(json.dumps({'directory':str(root)}),flush=True)
        summary=run(*args[1:],root,runner,pause)
        return 0 if summary['success'] else 1
    except BaseException:return 2
if __name__=='__main__':raise SystemExit(cli(sys.argv[1:],android))
