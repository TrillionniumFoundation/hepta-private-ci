"""Self-test on the one prequalified lab Android runtime. Consume only the pinned test build."""
import base64,hashlib,json,re,subprocess,sys
PKG='lab.hepta.eye'
PIN='f2a68043058329237a013ab57bc629d723cc4074c39e24226b1038f1276be863'


def need(x):
    if not x: raise ValueError('lab state or artifact mismatch')


def run(blob):
    need(len(blob)==28876 and hashlib.sha256(blob).hexdigest()==PIN)
    rows=subprocess.check_output(['adb','devices'],timeout=8).decode().strip().splitlines()[1:]
    need(len(rows)==1 and rows[0].split()[-1]=='device')
    def shell(cmd,data=b'',seconds=20):
        p=subprocess.run(['adb','-s',rows[0].split()[0],'shell','-T',cmd],input=data,
                         capture_output=True,timeout=seconds)
        if p.returncode:
            raise ValueError('self-test command failed: '+cmd.split()[0])
        return p.stdout.decode().strip()
    need(shell('getprop ro.product.model')=='Droidloom' and
         shell('getprop ro.build.version.sdk')=='37' and
         shell('getprop ro.product.cpu.abi')=='x86_64' and
         shell('am get-current-user')=='0')
    def absent():
        return not shell('pm list packages -u '+PKG)
    def exact():
        names=shell('pm path --user 0 '+PKG).splitlines()
        need(len(names)==1 and re.fullmatch(r'package:/data/app/[A-Za-z0-9_~/=.\-]+/base\.apk',names[0]))
        need(shell('sha256sum '+names[0][8:]).split()[0]==PIN)
    need(absent())
    status=shell('pm install -R -t --user 0 -S '+str(len(blob)),blob,75)
    need(status=='Success')
    try:
        exact()
        reply=shell('am instrument -w --user 0 '+PKG+'/.EyeProbe',seconds=100)
        result=[line.split('=',1)[1] for line in reply.splitlines()
                if line.startswith('INSTRUMENTATION_RESULT: hepta=')]
        need(len(result)==1 and len(result[0])<4096)
        value=json.loads(result[0])
        code=reply.splitlines()[-1]
        need(code in ('INSTRUMENTATION_CODE: -1','INSTRUMENTATION_CODE: 0'))
        need(value.get('schema')=='hepta.lab.pixel-ledger.v1')
    finally:
        exact()
        need(shell('pm uninstall --versionCode 1 '+PKG,seconds=35)=='Success')
        need(absent())
        print('temporary_test_package_removed',file=sys.stderr)
    return dict(apk_sha256=PIN,android_api=37,abi='x86_64',test_runtime=True,
                pre_absent=True,installed_digest_checks=2,post_absent=True,
                code=int(code.split()[-1]),hepta=value)


if __name__=='__main__':
    print(json.dumps(run(b''.join(base64.b64decode(s,validate=True) for s in json.load(sys.stdin))),sort_keys=True))
