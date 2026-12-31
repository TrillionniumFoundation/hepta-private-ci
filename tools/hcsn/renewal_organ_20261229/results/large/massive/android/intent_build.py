"""Build a permission-free Android test probe. No Android device access here."""
from pathlib import Path
import json,sys,os,tempfile,secrets,hashlib,subprocess,zipfile
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def link(tmp,obj,sdk,run):
    tools=sdk/'ndk/28.2.13676358/toolchains/llvm/prebuilt/linux-x86_64/bin'
    lib=tmp/'libroute.so'
    run(tools/'x86_64-linux-android29-clang','-fPIC','-fvisibility=hidden','-O2','-Wall','-Wextra','-Werror',
        '-Wl,-z,max-page-size=16384','-Wl,-z,noexecstack','-Wl,--no-undefined','-Wl,-soname,libroute.so',
        '-shared',HERE/'bridge.c',obj,'-o',lib)
    sections=run(tools/'llvm-readelf','--program-headers','--dynamic',lib)
    deps=[x.split('[')[-1].split(']')[0]for x in sections.splitlines()if '(NEEDED)'in x]
    if not set(deps)<=set(['libc.so','libdl.so','libm.so']) or 'libc.so'not in deps or 'TEXTREL'in sections:
        raise ValueError('abi')
    if 'RWE'in sections or 'RWX'in sections:raise ValueError('permissions')
    return lib,deps
def build(obj,lanes,out):
    if out.exists():raise ValueError('occupied')
    if sha(obj)!='76e87cdcb42257490d9b67674a2127f9af6a0d0a248a612effe4251e36ee9754':raise ValueError('object')
    if sha(lanes)!='1976a19ee74e972278748844aa1f2a9b9fbee24ca28d4853b5d1ff9f8d83b5bf':raise ValueError('packet')
    package='org.hepta.intentlab.t'+secrets.token_hex(8)
    sdk=Path(os.environ['ANDROID_HOME'])
    tools=sdk/'build-tools/35.0.1'
    jar=sdk/'platforms/android-35/android.jar'
    with tempfile.TemporaryDirectory(prefix='intent_apk_',dir=HERE) as td:
        tmp=Path(td)
        os.chmod(tmp,0o700)
        env=dict(os.environ,HOME=td,ANDROID_USER_HOME=td,TMPDIR=td,JAVA_TOOL_OPTIONS='-Duser.home='+td)
        def run(*args,data=b''):
            r=subprocess.run(args,cwd=tmp,env=env,input=data,capture_output=True,timeout=100)
            if r.returncode:
                if 'keytool' not in str(args[0]):print(r.stderr.decode()[-500:],file=sys.stderr)
                raise ValueError(str(args[0]))
            return r.stdout.decode()
        lib,deps=link(tmp,obj,sdk,run)
        (tmp/'classes').mkdir()
        (tmp/'dex').mkdir()
        m=(HERE/'AndroidManifest.xml').read_text().replace('"org.hepta.intentlab"','"'+package+'"')
        if 'uses-permission' in m:raise ValueError('permission')
        (tmp/'AndroidManifest.xml').write_text(m)
        run('javac','-encoding','UTF-8','-source','8','-target','8','-bootclasspath',jar,
            '-d','classes',HERE/'Route.java',HERE/'DraftStore.java',HERE/'IntentProbe.java')
        run(tools/'aapt2','link','-I',jar,'--manifest','AndroidManifest.xml','-o','base.apk')
        run(tools/'d8','--min-api','29','--lib',jar,'--output','dex',*sorted((tmp/'classes').rglob('*.class')))
        with zipfile.ZipFile(tmp/'base.apk','a',compression=zipfile.ZIP_DEFLATED) as z:
            z.write(tmp/'dex/classes.dex','classes.dex')
            z.write(lib,'lib/x86_64/libroute.so')
            z.write(lanes,'assets/lanes.bin')
            for item in ('terms.txt','requests.tsv'):z.write(HERE/item,'assets/'+item)
        linked=sha(lib)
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
        packet=sha(lanes),native=linked,deps=deps,
        sources={n:sha(HERE/n)for n in ["AndroidManifest.xml","Route.java","DraftStore.java","IntentProbe.java","bridge.c","terms.txt","requests.tsv","intent_build.py"]})
if __name__=='__main__':print(json.dumps(build(*(Path(x).resolve()for x in sys.argv[1:])),sort_keys=True,indent=1))
