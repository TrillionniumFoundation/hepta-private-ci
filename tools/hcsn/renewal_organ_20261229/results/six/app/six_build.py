"""Build a permission-free Android test probe. No Android device access here."""
from pathlib import Path
import json,sys,os,tempfile,secrets,hashlib,subprocess,zipfile
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(packet,order,out):
    if out.exists():raise ValueError('occupied')
    blob=packet.read_bytes()
    if not blob.startswith(b'SIXPK01\n') or len(blob)>12+4096*6:raise ValueError('fixture')
    stamp=order.read_bytes()
    if not stamp.startswith(b'SIXOR01\n') or len(stamp)>12+4096*4:raise ValueError('order')
    n=int.from_bytes(blob[8:12],'big')
    if not (6<n<=1024 and len(blob)==12+n*6 and len(stamp)==12+n*4 and stamp[8:12]==blob[8:12]):raise ValueError('size')
    package='org.hepta.sixpanel.t'+secrets.token_hex(8)
    sdk=Path(os.environ['ANDROID_HOME'])
    tools=sdk/'build-tools/35.0.1'
    jar=sdk/'platforms/android-35/android.jar'
    with tempfile.TemporaryDirectory(prefix='six_apk_',dir=HERE) as td:
        tmp=Path(td)
        os.chmod(tmp,0o700)
        env=dict(os.environ,HOME=td,ANDROID_USER_HOME=td,TMPDIR=td,JAVA_TOOL_OPTIONS='-Duser.home='+td)
        def run(*args,data=b''):
            r=subprocess.run(args,cwd=tmp,env=env,input=data,capture_output=True,timeout=100)
            if r.returncode:
                if 'keytool' not in str(args[0]):print(r.stderr.decode()[-500:],file=sys.stderr)
                raise ValueError(str(args[0]))
            return r.stdout.decode()
        (tmp/'classes').mkdir()
        (tmp/'dex').mkdir()
        m=(HERE/'AndroidManifest.xml').read_text().replace('"org.hepta.sixpanel"','"'+package+'"')
        if 'uses-permission' in m:raise ValueError('permission')
        (tmp/'AndroidManifest.xml').write_text(m)
        run('javac','-encoding','UTF-8','-source','8','-target','8','-bootclasspath',jar,
            '-d','classes',HERE/'SixBoard.java',HERE/'SixSight.java',HERE/'SixFlow.java',HERE/'SixActivity.java',HERE/'SixProbe.java')
        run(tools/'aapt2','link','-I',jar,'--manifest','AndroidManifest.xml','-o','base.apk')
        run(tools/'d8','--min-api','29','--lib',jar,'--output','dex',*sorted((tmp/'classes').rglob('*.class')))
        with zipfile.ZipFile(tmp/'base.apk','a',compression=zipfile.ZIP_DEFLATED) as z:
            z.write(tmp/'dex/classes.dex','classes.dex')
            z.writestr('assets/packet.bin',blob)
            z.writestr('assets/order.bin',stamp)
        run(tools/'zipalign','4','base.apk','aligned.apk')
        pw=secrets.token_urlsafe(22)
        run('keytool','-genkeypair','-alias','offline','-keystore','local.p12',
            '-keyalg','RSA','-keysize','2048','-validity','2','-dname','CN=HCSN Fixture','-storepass',pw,'-keypass',pw)
        run(tools/'apksigner','sign','--ks','local.p12','--ks-pass','stdin','--out','lab.apk','aligned.apk',data=(pw+'\n').encode())
        run(tools/'apksigner','verify','lab.apk')
        if 'uses-permission' in run(tools/'aapt2','dump','permissions','lab.apk'):raise ValueError('permissions')
        with out.open('xb') as f:f.write((tmp/'lab.apk').read_bytes())
        out.chmod(0o600)
    return dict(package=package,sha256=sha(out),bytes=out.stat().st_size,permissions=0,signature_verified=True,
        packet=hashlib.sha256(blob).hexdigest(),order=hashlib.sha256(stamp).hexdigest(),
        sources={n:sha(HERE/n)for n in ['SixBoard.java', 'SixSight.java', 'SixFlow.java', 'SixActivity.java', 'SixProbe.java', 'AndroidManifest.xml', 'six_build.py']})
if __name__=='__main__':print(json.dumps(build(*(Path(x).resolve()for x in sys.argv[1:])),sort_keys=True,indent=1))
