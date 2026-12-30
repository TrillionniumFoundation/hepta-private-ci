"""Build a permission-free Android test probe. No Android device access here."""
from pathlib import Path
import json,sys,os,tempfile,secrets,hashlib,subprocess,zipfile
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(binary,out):
    if sha(binary)!='82ba67c68c56dc0272f6cd3618d8e059e7dbb6b41a2bad57d41ce4b2d9c85c7c':raise ValueError('binary')
    if out.exists():raise ValueError('occupied')
    package='org.hepta.gate.s'+secrets.token_hex(8)
    sdk=Path(os.environ.get('ANDROID_HOME','/opt/android-sdk'))
    tools=sdk/'build-tools/35.0.1'
    jar=sdk/'platforms/android-35/android.jar'
    with tempfile.TemporaryDirectory(prefix='hc_span_',dir=HERE) as td:
        tmp=Path(td)
        os.chmod(tmp,0o700)
        env=dict(os.environ,HOME=td,ANDROID_USER_HOME=td,TMPDIR=td,JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2 -Xmx384m')
        def run(*args,data=b''):
            print(Path(args[0]).name,flush=True)
            r=subprocess.run(args,cwd=tmp,env=env,input=data,capture_output=True,timeout=210)
            if r.returncode:
                if 'keytool' not in str(args[0]):print(r.stderr.decode()[-760:],file=sys.stderr)
                raise ValueError(str(args[0]))
            return r.stdout.decode()
        (tmp/'classes').mkdir()
        (tmp/'dex').mkdir()
        m=(HERE/'processhost/AndroidManifest.xml').read_text() .replace('GateProbe','SpanProbe').replace('<application ','<application android:extractNativeLibs="true" ').replace('Offline Gate Probe','Location Memory').replace('"org.hepta.gate"','"'+package+'"')
        if 'android:allowBackup="false"' not in m or 'android:testOnly="true"' not in m or 'uses-permission' in m:raise ValueError('permission')
        (tmp/'AndroidManifest.xml').write_text(m)
        run('javac','-encoding','UTF-8','-source','8','-target','8','-bootclasspath',jar,
            '-d','classes',HERE/'processhost/ProcessField.java',HERE/'processhost/GateHost.java',HERE/'SpanHost.java',HERE/'SpanProbe.java')
        run(tools/'aapt2','link','-I',jar,'--manifest','AndroidManifest.xml','-o','base.apk')
        run(tools/'d8','--thread-count','2','--min-api','26','--lib',jar,'--output','dex',*sorted((tmp/'classes').rglob('*.class')))
        with zipfile.ZipFile(tmp/'base.apk','a',compression=zipfile.ZIP_DEFLATED) as z:
            z.write(tmp/'dex/classes.dex','classes.dex')
            z.write(binary,'assets/process_gates.bin')
            z.write(HERE/'span.bin','assets/span.bin')
            for f in ('libspan.so','libspanjni.so'):
                z.write(HERE/'android'/f,'lib/x86_64/'+f)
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
        sources={n:sha(HERE/n) for n in ('processhost/ProcessField.java','processhost/GateHost.java','processhost/AndroidManifest.xml','SpanHost.java','SpanProbe.java','span_apk_build.py','span_jni.c','android/libspan.so','android/libspanjni.so','span.bin','process_gates.bin')})
if __name__=='__main__':print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
