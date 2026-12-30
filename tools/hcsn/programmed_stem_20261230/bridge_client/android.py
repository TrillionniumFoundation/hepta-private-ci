"""Run the fixed, offline DEX from a private throwaway directory on one test runtime."""
import base64,hashlib,json,re,struct,subprocess,sys
from pathlib import Path

def check(x):
    if not x: raise ValueError('device or fixture mismatch')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run(payload):
    def un(b):
        return base64.b64decode(b.strip(),validate=True)
    jar=un(payload['jar'])
    check(sha(jar)=='fe34fcc091ae466f5c61bbf883becd5fcce9d6bcfcb20ee51bac9609949d5946')
    msg=un(payload['body'])
    check(sha(msg)=='07f76b51c2044b7f267fbaa3d43df1625aa408d8b6b9d9668b981294fd784273')
    listing=subprocess.check_output(['adb','devices'],timeout=10).decode().strip().splitlines()[1:]
    check(len(listing)==1 and listing[0].split()[-1]=='device')
    def adb(command,b=b''):
        return subprocess.run(['adb','-s',listing[0].split()[0],'shell','-T',command],
          input=b,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45,check=True).stdout
    api=adb('getprop ro.build.version.sdk').strip()
    abi=adb('getprop ro.product.cpu.abi').strip()
    check(api==b'37' and abi==b'x86_64' and adb('getprop ro.product.model').strip()==b'Droidloom')
    p=adb('umask 077 && mktemp -d /data/local/tmp/hcsn-rows.XXXXXXXX').strip().decode('ascii')
    check(re.fullmatch(r'/data/local/tmp/hcsn-rows\.[A-Za-z0-9]{8}',p))
    f=p+'/HeptaRows.jar'
    try:
        h=adb('umask 077 && cat > '+f+' && chmod 400 '+f+' && sha256sum '+f,jar)
        check(h.split()[0].decode()==sha(jar))
        cmd='CLASSPATH='+f+' app_process /system/bin HeptaRows'
        v=adb(cmd,msg)
        check(sha(v)=='f6eaed57e4422ee63cdb554bd09073fbb5b0a65bea99fa6ca6ecae4004ebbb52')
        baseline=json.loads(v)
        check(baseline['ok'] and baseline['accepted']==11 and baseline['undo']==baseline['replays_rejected']==22 and baseline['empty'])
        bad=[msg[:-1],msg+b'X',msg[:42]+bytes([msg[42]^1])+msg[43:]]
        for offset,val in [(8,0),(40,7),(64,2100),(68,struct.unpack_from('<i',msg,52)[0]),(180,0),(184,7),(256,8321)]:
            x=bytearray(msg[:-32])
            struct.pack_into('<i',x,offset,val)
            check(bytes(x)!=msg[:-32])
            bad.append(bytes(x)+hashlib.sha256(x).digest())
        for changed in bad:
            x=json.loads(adb(cmd,changed))
            check(x['ok']==False and x['authority']=='DENY_ALL')
        check(adb(cmd,msg)==v)
    finally:
        check(adb('rm -f '+f+' && rmdir '+p+' && test ! -e '+p+' && echo done').strip()==b'done')
    return dict(result=baseline,negative=len(bad),valid=2,equal_jvm=True,removed=True,
                input_sha256=sha(msg),jar_sha256=sha(jar),stdout_sha256=sha(v),
                runtime='Android ART',sdk=int(api),abi=abi.decode(),external_actions=0,installed=False)


if __name__=='__main__':
    print(json.dumps(run(json.load(sys.stdin)),indent=1,sort_keys=True))
