"""Local, in-memory transport only. No adb, SDK, APK deployment or device access."""
import io,json,sys,struct,zipfile,tempfile,contextlib,subprocess,stat
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import six_driver as drv

def never(*a,**kw):raise AssertionError('external process forbidden')
def need(c):
    if not c:raise AssertionError('synthetic regression')
SERIAL='TEST_ONLY_PRIVATE_ID'
PKG='org.hepta.sixpanel.t0000000000000000'
LOCATION='/data/app/~~Unit_Test==/'+PKG+'-Test==/base.apk'
NAME='SYNTHETIC_PRIVATE_MARKER'
Y=(1,0,2,3,4,2)
Z=(3,3,0,0,0,3)
BLANK=(-1,)*6
PIXEL='04530402'
def synthetic(folder,scenario):
    # Explicitly invalid placeholders in a ZIP, not installable code.
    pk=bytearray(b'SIXPK01\n'+struct.pack('>i',7))
    order=bytearray(b'SIXOR01\n'+struct.pack('>i',7))
    for i,(raw,expected) in enumerate(((Y,Y),(Z,Z),(BLANK,BLANK),((1,2,0,25,0,0),Y),(Y,Z),(Z,Y),(Z,Y))):
        pk.extend(struct.pack('>6b',*raw))
        h=i+1
        for radix,digit in zip((4,4,4,25,10,4),expected):h=h*radix+digit
        order.extend(struct.pack('>i',h if expected!=BLANK else 0))
    p=folder/'not_an_apk.mock';receipt=folder/'mock.json'
    with zipfile.ZipFile(p,'w') as z:
        z.writestr('AndroidManifest.xml',b'Unusable test placeholder')
        z.writestr('classes.dex',b'Invalid unexecutable placeholder')
        z.writestr('assets/packet.bin',pk)
        z.writestr('assets/order.bin',order)
    m=dict(package=PKG,sha256=drv.sha(p.read_bytes()),bytes=p.stat().st_size,permissions=0,
           signature_verified=True,packet=drv.sha(pk),order=drv.sha(order),sources=drv.PINS.copy())
    if scenario=='source':m['sources']['SixProbe.java']='0'*64
    if scenario=='package':m['package']='invalid'
    if scenario=='permission':m['permissions']=1
    if scenario=='signature':m['signature_verified']=False
    if scenario=='digest':m['sha256']='0'*64
    if scenario=='asset':m['order']='0'*64
    receipt.write_bytes(json.dumps(m).encode())
    pin='0'*64 if scenario=='pin' else drv.sha(receipt.read_bytes())
    return (str(p),str(receipt),pin),m

def make_receipts(m):
    result={}
    values=PIXEL+'15000003'
    for j,name in enumerate(drv.PHASES):
        ver=(1,2,2,3,3)[j]
        table=''
        for i in range(2):table+=f"{i}|{ver}|{values[8*i:8*i+8] if ver!=3 else ''}\n"
        codes=['25_17_2_0_0_0_2_3_1_1_1_0_0','11_3_0_2_0_0_2_3_0_0_0_1_0',
               '9_2_0_0_2_0_2_3_0_0_0_0_0','10_3_0_0_0_2_2_3_0_0_0_0_1','8_1_0_0_0_0_2_3_0_0_0_1_0']
        row={'packet':m['packet'],'order':m['order'],'status':'VERIFIED','phase':name,'counts':codes[j],
             'state':drv.sha(table.encode()),'private_read':values+'-'*40 if ver==2 else '-'*56}
        result[name]=row
    return result

def serialize(row):
    raw=''.join('INSTRUMENTATION_RESULT: '+k+'='+x+'\r\n' for k,x in reversed(list(row.items())))
    return (raw+'INSTRUMENTATION_CODE: -1\r\n').encode()

class Sim:
    def __init__(self,m,scenario):
        self.m=m;self.s=scenario;self.results=make_receipts(m)
        self.installed=scenario=='preexisting'
        self.installs=self.uninstalls=self.devices=0
        self.invoked=[];self.saved={}
    def __call__(self,args,timeout):
        s=self.s
        def reply(msg,rc=0):return rc,(msg+'\n').encode('ascii'),b''
        if args==['devices']:
            self.devices+=1
            dev=SERIAL
            if s=='identity_changed' and self.invoked:dev+='2'
            items=dev+'\t'+('offline' if s=='offline' else 'device')
            if s=='many':items+='\nOTHER\tdevice'
            if s=='none':items=''
            return reply('List of devices attached\n'+items)
        need(args[:2]==['-s',SERIAL])
        a=args[2:]
        if a[:2]==['shell','getprop']:
            return reply('BAD' if s==a[2] else drv.PROPERTIES[a[2]])
        if a==['shell','pm','path',PKG]:
            if not self.installed:return 1,b'',b''
            return reply('package:'+LOCATION)
        if a==['shell','pm','list','packages',PKG]:
            return reply('package:'+PKG if self.installed else '')
        if a==['shell','sha256sum',LOCATION]:
            digest='a'*64 if s=='digest_changed' and self.invoked else self.m['sha256']
            return reply(digest+'  '+LOCATION)
        if a==['shell','pm','list','instrumentation',PKG]:
            return reply('instrumentation:'+PKG+'/'+drv.PROBE+' (target='+PKG+')' if s!='instrument_missing' else '')
        if a[0]=='install':
            self.installs+=1;need(not self.installed)
            need(a[:4]==['install','-R','-t','--no-streaming'] and len(a)==5)
            need(drv.sha(Path(a[4]).read_bytes())==self.m['sha256'])
            self.installed=True
            if s=='lost_ack':raise subprocess.TimeoutExpired(args,timeout)
            return 0,b'Success\n',b'push progress\n'
        if a==['uninstall',PKG]:
            self.uninstalls+=1
            if s=='uninstall_unconfirmed':return reply('Failure',1)
            self.installed=False;return reply('Success')
        need(a[:6]==['shell','am','instrument','-w','-e','stage'] and len(a)==8 and a[-1]==PKG+'/'+drv.PROBE)
        phase=a[6];need(phase==drv.PHASES[len(self.invoked)])
        self.invoked.append(phase)
        row=self.results[phase].copy();err=b'';rc=0
        if phase=='resolve' and s in row:row[s]=NAME
        raw=serialize(row)
        if phase=='resolve':
            if s=='duplicate':raw+=b'INSTRUMENTATION_RESULT: packet=x\n'
            if s=='diagnostic':raw+=b'INSTRUMENTATION_RESULT: diagnostic='+NAME.encode()+b'\n'
            if s=='code':raw=raw.replace(b'CODE: -1',b'CODE: 0')
            if s=='extra_code':raw+=b'INSTRUMENTATION_CODE: -1\n'
            if s=='truncated':raw=raw[:30]
            if s=='timeout':raise subprocess.TimeoutExpired(args,timeout,output=raw[:60],stderr=NAME.encode())
            if s=='stderr':err=NAME.encode()
            if s=='command':rc=1
        self.saved[phase]=raw
        return rc,raw,err

def one(scenario,base):
    with tempfile.TemporaryDirectory(dir=base) as td:
        folder=Path(td)
        args,m=synthetic(folder,scenario)
        sim=Sim(m,scenario)
        out=io.StringIO();err=io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
            code=drv.cli(['--pocket4',*args],sim,folder,pause=lambda _:None)
        doc=json.loads(out.getvalue());need(list(doc)==['directory'] and not err.getvalue())
        root=Path(doc['directory']);need(root.parent==folder and root.name.startswith('six_receipts_'))
        need(stat.S_IMODE(root.stat().st_mode)==0o700)
        need(all(f.is_file() and stat.S_IMODE(f.stat().st_mode)==0o600 for f in root.iterdir()))
        public=(root/'summary.json').read_text()+out.getvalue()
        need(not any(v in public for v in (SERIAL,NAME,PKG,PIXEL,'private_read')))
        summary=json.loads((root/'summary.json').read_text())
        need(summary['success']==(code==0)==(scenario=='ok'))
        pre={'pin','source','package','signature','permission','digest','asset','none','offline','many','preexisting',
             *drv.PROPERTIES.keys()}
        if scenario in pre:
            need(sim.installs==sim.uninstalls==0 and not sim.invoked)
            if scenario=='preexisting':need(sim.installed)
        elif scenario in ('identity_changed','digest_changed','lost_ack'):
            need(sim.installs==1 and sim.uninstalls==0 and summary['cleanup']=='manual_review')
        elif scenario=='uninstall_unconfirmed':
            need(sim.uninstalls==1 and summary['cleanup']=='manual_review')
        else:
            need(sim.installs==sim.uninstalls==1 and summary['cleanup']=='confirmed_absent')
            if scenario=='ok':
                need(json.loads((root/'phases.json').read_bytes())==sim.results)
                need(tuple(sim.invoked)==drv.PHASES)
            elif scenario!='instrument_missing':
                need(sim.invoked==['ingest','resolve'])
                need(list(json.loads((root/'partial.json').read_text()))==['ingest'])
                if scenario=='timeout':
                    need((root/'resolve.stderr').read_bytes()==NAME.encode())
        for phase,raw in sim.saved.items():need((root/(phase+'.stdout')).read_bytes()==raw)
        return summary['success']
if __name__=='__main__':
    # Guard against accidental process creation. The only transport is Sim.
    subprocess.run=never;subprocess.Popen=never
    names=['ok','pin','source','package','signature','permission','digest','asset','none','offline','many',
           'preexisting',*drv.PROPERTIES.keys(),'identity_changed','digest_changed','instrument_missing','lost_ack',
           'uninstall_unconfirmed','packet','order','counts','status','phase','private_read','state','duplicate',
           'diagnostic','code','extra_code','truncated','timeout','stderr','command']
    outcomes=[one(k,Path(__file__).resolve().parent) for k in names]
    print(json.dumps(dict(scope='synthetic_transport_only',simulations=len(names),accepted=sum(outcomes),
        refused=len(names)-sum(outcomes),raw_mock_preserved=True,private_permissions_checked=True,
        printed_only_directory=True,no_external_program=True,no_device=True),indent=1,sort_keys=True))
