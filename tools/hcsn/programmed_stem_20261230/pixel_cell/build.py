"""Desktop only. Compile, inspect, and sign a private self-instrumenting lab APK."""
import json
import os
from hashlib import sha256
from pathlib import Path
import re
import secrets
import struct
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZipInfo,ZIP_STORED

HERE=Path(__file__).resolve().parent
def require(ok):
    if not ok: raise ValueError('invalid lab artifact')

PACKAGE='lab.hepta.eye'
MAIN='EyeProbe'
SDK=Path('/opt/android-sdk')
TOOLS=SDK/'build-tools/35.0.1'
ANDROID=SDK/'platforms/android-35/android.jar'
ANDROID_NS='{http://schemas.android.com/apk/res/android}'
SOURCES=['EyeProbe.java','Screen.java','Lab.java','Eye.java','Lens.java']
OUT=HERE/'.build'


def sha(data):
    return sha256(data).hexdigest()


def checked_manifest():
    doc=ET.parse(HERE/'AndroidManifest.xml').getroot()
    require(doc.tag=='manifest' and doc.get('package')==PACKAGE)
    require([x.tag for x in doc]==['uses-sdk','application','instrumentation'])
    require(all(len(x)==0 for x in doc))
    def attrs(tag):
        return {k.removeprefix(ANDROID_NS):v for k,v in doc.find(tag).attrib.items()}
    require(attrs('application')==dict(testOnly='true',allowBackup='false',debuggable='false',
        usesCleartextTraffic='false',theme='@android:style/Theme.Material.Light.NoActionBar'))
    require(attrs('uses-sdk')==dict(minSdkVersion='26',targetSdkVersion='35'))
    require(attrs('instrumentation')==dict(name='.'+MAIN,targetPackage=PACKAGE,
                                          functionalTest='true',handleProfiling='false'))


def dex_classes(raw):
    require(raw[:4]==b'dex\n' and len(raw)==struct.unpack_from('<I',raw,32)[0])
    def pair(i):
        return struct.unpack_from('<II',raw,i)
    def word(i):
        return struct.unpack_from('<I',raw,i)[0]
    ns,strings=pair(56)
    nt,types=pair(64)
    nc,classes=pair(96)
    def name(i):
        require(i<nt)
        k=word(types+i*4)
        require(k<ns)
        start=word(strings+4*k)
        while raw[start]&128:
            start+=1
        start+=1
        return raw[start:raw.index(0,start)].decode('ascii')
    actual=sorted(name(word(classes+32*i)) for i in range(nc))
    expected=sorted('L'+PACKAGE.replace('.','/')+'/'+n+';' for n in
                    ('EyeProbe','Eye','Screen','Screen$Tile','Lens','Lab','Lab$Surface'))
    require(actual==expected)
    forbidden=(b'getUiAutomation', b'sendPointerSync', b'injectInputEvent', b'getDefaultDisplay',
               b'startActivity', b'WindowManager;', b'AlarmManager;',b'getSystemService',b'ContentResolver;',
               b'Ljava/net/',b'openOrCreateDatabase',b'Ljava/io/FileInputStream;',b'Ljava/io/FileOutputStream;')
    require(not any(marker in raw for marker in forbidden))
    for item in (b'dispatchTouchEvent',b'onTouchEvent',b'onClick',b'getPixels',b'onDraw'):
        require(item in raw)
    return actual


def inspect(apk,call):
    verify=call(TOOLS/'apksigner','verify','--min-sdk-version','26','--verbose','--print-certs',apk)
    certs=re.findall(r'Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})',verify)
    require(len(certs)==1)
    for scheme in ('v2','v3'):
        require(any(s.startswith('Verified using '+scheme+' scheme') and s.endswith('true')
                    for s in verify.splitlines()))
    call(TOOLS/'zipalign','-c','4',apk)
    with ZipFile(apk) as z:
        names=sorted(z.namelist())
        require(len(set(names))==len(names) and set(names) in [
            {'AndroidManifest.xml','classes.dex'},
            {'AndroidManifest.xml','classes.dex','resources.arsc'}])
        require(z.testzip() is None)
        dex=z.read('classes.dex')
        classes=dex_classes(dex)
        manifest=sha(z.read('AndroidManifest.xml'))
    tree=call(TOOLS/'aapt','dump','xmltree',apk,'AndroidManifest.xml')
    tags=re.findall(r'^\s*E: ([\w-]+)',tree,re.M)
    if os.environ.get('LAB_BUILD_INSPECT_TREE')=='yes':
        print(tree,file=sys.stderr)
    require(tags==['manifest','uses-sdk','application','instrumentation'])
    require('package="'+PACKAGE+'"' in tree and 'targetPackage' in tree and MAIN in tree)
    require(any('targetPackage' in s and '"'+PACKAGE+'"' in s for s in tree.splitlines()))
    require(any('testOnly' in s and '0xffffffff' in s for s in tree.splitlines()))
    for attr in ['debuggable','allowBackup','usesCleartextTraffic']:
        require(any(attr in s and ')0x0' in s for s in tree.splitlines()))
    permissions=call(TOOLS/'aapt','dump','permissions',apk)
    require('uses-permission' not in permissions and 'permission:' not in permissions)
    return dict(apk=apk.name,apk_bytes=apk.stat().st_size,apk_sha256=sha(apk.read_bytes()),
        signer_certificate_sha256=certs[0].lower(),signature_schemes_verified=['v2','v3'],
        dex_sha256=sha(dex),classes=classes,manifest_sha256=manifest,compiled_manifest_elements=tags,
        archive_files=names,package=PACKAGE,instrumentation=PACKAGE+'/.'+MAIN,
        test_only=True,permissions=[],activities=0,services=0,providers=0,receivers=0,launcher=False,
        min_api=26,target_api=35)


def build():
    checked_manifest()
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='stage-',dir=OUT) as t:
        work=Path(t)
        env=dict(PATH='/usr/bin:/bin',HOME=t,TMPDIR=t,LANG='C.UTF-8',
            XDG_CACHE_HOME=t,XDG_CONFIG_HOME=t,ANDROID_SDK_ROOT=str(SDK),
            ANDROID_USER_HOME=t,ANDROID_SDK_HOME=t,
            JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2 -XX:-UsePerfData -Djava.io.tmpdir='+t+' -Duser.home='+t)
        def call(*cmd,private=None):
            p=subprocess.run(cmd,stdin=subprocess.DEVNULL,cwd=t,env=dict(env,**(private or {})),
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
            if p.returncode:
                info='signing command failed' if private else p.stderr.decode('utf8','replace')[-1800:]
                raise RuntimeError(Path(cmd[0]).name+' '+info)
            return p.stdout.decode('utf8','replace')
        apkname=PACKAGE+'.apk'
        classes=work/'classes'
        classes.mkdir()
        cmd=['/usr/bin/javac','--release','8','-g:none','-Xlint:-options','-encoding','UTF-8']
        call(*cmd,'-classpath',ANDROID,'-d',classes,*(HERE/k for k in SOURCES))
        allclasses=sorted(classes.rglob('*.class'))
        require(len(allclasses)==7 and all(c.read_bytes()[:8]==bytes.fromhex('cafebabe00000034') for c in allclasses))
        dex=work/'dex'
        dex.mkdir()
        call(TOOLS/'d8','--min-api','26','--release','--no-desugaring','--output',dex,*allclasses)
        require([p.name for p in dex.iterdir()]==['classes.dex'])
        unsigned=work/'base.apk'
        call(TOOLS/'aapt2','link','-I',ANDROID,'--manifest',HERE/'AndroidManifest.xml' ,'-o',unsigned)
        with ZipFile(unsigned,'a',compression=ZIP_STORED) as archive:
            archive.writestr(ZipInfo('classes.dex',(1980,1,1,0,0,0)),(dex/'classes.dex').read_bytes())
        aligned=work/'aligned.apk'
        call(TOOLS/'zipalign','-f','4',unsigned,aligned)
        # Only this new ephemeral key exists in the isolated signer home.
        password={'LAB_KEY_PASSWORD':secrets.token_hex(24)}
        key=work/'once.p12'
        require(not key.exists())
        apk=work/apkname
        try:
            call('/usr/bin/keytool','-genkeypair','-noprompt','-alias','trial','-keystore',key,
                 '-storetype','PKCS12','-keyalg','RSA','-keysize','2048','-validity','7',
                 '-storepass:env','LAB_KEY_PASSWORD','-keypass:env','LAB_KEY_PASSWORD',
                 '-dname','CN=Ephemeral Offline UI Test',private=password)
            call(TOOLS/'apksigner','sign','--ks',key,'--ks-key-alias','trial',
                 '--ks-pass','env:LAB_KEY_PASSWORD','--key-pass','env:LAB_KEY_PASSWORD',
                 '--v1-signing-enabled','false','--v2-signing-enabled','true',
                 '--v3-signing-enabled','true','--v4-signing-enabled','false',
                 '--out',apk,aligned,private=password)
        finally:
            key.unlink(missing_ok=True)
            password.clear()
        identity=inspect(apk,call)
        identity.update(schema='hepta.lab.pixel.desktop.v1',key_material_retained=False,
            ui_runs=0,device_runs=0,external_actions=0,
            authority='DENY_ALL',android_jar_sha256=sha(ANDROID.read_bytes()),build_tools=TOOLS.name,
            javac=call('/usr/bin/javac','--version').strip(),
            d8=call(TOOLS/'d8','--version').split(' (')[0].strip(),
            source={f:sha((HERE/f).read_bytes()) for f in SOURCES+['build.py','AndroidManifest.xml']})
        require(not (OUT/apkname).exists())
        apk.replace(OUT/apkname)
        return identity


if __name__=='__main__':
    require(len(sys.argv)==1)
    print(json.dumps(build(),sort_keys=True,indent=2))
