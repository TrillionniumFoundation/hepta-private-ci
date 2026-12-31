"""Build a permission-free Android test probe. No Android device access here."""
from pathlib import Path
import json,sys,os,tempfile,secrets,hashlib,subprocess,zipfile
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(out):
    if out.exists():raise ValueError('occupied')
    package='org.hepta.pixels.t'+secrets.token_hex(8)
    sdk=Path(os.environ['ANDROID_HOME'])
    tools=sdk/'build-tools/35.0.1'
    jar=sdk/'platforms/android-35/android.jar'
    with tempfile.TemporaryDirectory(prefix='hc_table_',dir=HERE) as td:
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
        m=(HERE/'AndroidManifest.xml').read_text().replace('"org.hepta.pixels"','"'+package+'"')
        if 'uses-permission' in m:raise ValueError('permission')
        (tmp/'AndroidManifest.xml').write_text(m)
        run('javac','-encoding','UTF-8','-source','8','-target','8','-bootclasspath',jar,
            '-d','classes',HERE/'Lease.java',HERE/'Eye.java',HERE/'BoardActivity.java',HERE/'PixelProbe.java')
        run(tools/'aapt2','link','-I',jar,'--manifest','AndroidManifest.xml','-o','base.apk')
        run(tools/'d8','--min-api','26','--lib',jar,'--output','dex',*sorted((tmp/'classes').rglob('*.class')))
        with zipfile.ZipFile(tmp/'base.apk','a',compression=zipfile.ZIP_DEFLATED) as z:
            z.write(tmp/'dex/classes.dex','classes.dex')
            if sha(HERE/'lease.dat')!='b64183d01df7810ffdbf592ce56725a04277ab7fe2f4e6285c0bb5e42b2de7b0':raise ValueError('weights')
            z.write(HERE/'lease.dat','assets/lease.dat')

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
        sources={n:sha(HERE/n) for n in ('PixelProbe.java','Lease.java','lease.dat','Eye.java','BoardActivity.java','AndroidManifest.xml','pixel_build.py')})
if __name__=='__main__':print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
