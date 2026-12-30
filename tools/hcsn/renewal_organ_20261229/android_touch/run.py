"""Disposable Android instrumented test for an isolated SDK emulator only.
Build inputs are app sources and 480 fixed digit choices. No APK is installed
to an external or pre-existing device. Output is restricted to aggregate proofs.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import zipfile

PACKAGE='org.hepta.research.keylab1230'
EXPECTED='d1258fe042b4962b3e5f3548c953b527d111f24159b35d03161a50eaad4daacd'
STAGE="init"
def check(v):
    if not v:
        raise ValueError(STAGE)


def workspace(folder,sources,env):
    global STAGE
    def run(tag,args,timeout=115,data=None):
        global STAGE
        STAGE=tag
        p=subprocess.run(args,input=data,env=env,cwd=folder,capture_output=True,timeout=timeout)
        if p.returncode:
            # Restrict messages to non-private build diagnostics.
            if tag in ('javac','dex','manifest','avd'):
                import re
                err=p.stderr.decode('utf8','replace')
                errors=re.findall(r'(?:error|Error|Exception)(?:: |[ .])([a-zA-Z0-9_ ()=,<>.-]{3,100})',err)
                print(json.dumps(dict(stage=tag,code=p.returncode,messages=errors[:3])),flush=True)
            raise RuntimeError(tag)
        return p.stdout.decode('utf8','replace').strip()
    base=Path(folder)
    for k in ('HOME','ANDROID_USER_HOME','ANDROID_EMULATOR_HOME','ANDROID_AVD_HOME','XDG_CONFIG_HOME',
              'XDG_CACHE_HOME','XDG_RUNTIME_DIR','TMPDIR'):
        d=base/k
        d.mkdir(mode=0o700)
        env[k]=str(d)
    aroot=Path(env["HOME"])/".android"
    (aroot/"avd").mkdir(parents=True,mode=0o700)
    env.update(ANDROID_USER_HOME=str(aroot),ANDROID_EMULATOR_HOME=str(aroot),ANDROID_AVD_HOME=str(aroot/"avd"))
    sdk=Path(env["ANDROID_HOME"])
    tools=next(t for t in sorted((sdk/"build-tools").iterdir(),reverse=True)
               if all((t/n).is_file() for n in ('aapt2','d8','apksigner','zipalign')))
    jar=sdk/'platforms/android-35/android.jar'
    env['ANDROID_SDK_ROOT']=str(sdk)
    env['ANDROID_SDK_HOME']=env['HOME']
    check(jar.is_file())
    items=sources['predictions']
    check(hashlib.sha256(items).hexdigest()==EXPECTED)
    for name in ('DraftProbe.java','DraftActivity.java','AndroidManifest.xml'):
        (base/name).write_text(sources[name],encoding='utf-8')
    check('uses-permission' not in sources['AndroidManifest.xml'])
    (base/"out").mkdir()
    (base/"dex").mkdir()
    run('javac',['javac','-encoding','UTF-8','-source','8','-target','8','-bootclasspath',jar,
          '-d','out','DraftActivity.java','DraftProbe.java'])
    run('manifest',[tools/'aapt2','link','-I',jar,'--manifest','AndroidManifest.xml','-o','base.apk'])
    classes=sorted((base/'out').rglob('*.class'))
    check(len(classes)>1)
    run('dex',[tools/'d8','--min-api','26','--lib',jar,'--output','dex',*classes])
    with zipfile.ZipFile(base/'base.apk','a') as z:
        z.write(base/'dex/classes.dex','classes.dex')
    run('zipalign',[tools/'zipalign','-f','4','base.apk','aligned.apk'])
    pw=secrets.token_urlsafe(18)
    run('lab_key',['keytool','-genkeypair','-alias','fixture','-keystore','local.p12','-keyalg','RSA',
                   '-keysize','2048','-validity','2','-dname','CN=Offline Draft Fixture',
                   '-storepass',pw,'-keypass',pw])
    run('sign',[tools/'apksigner','sign','--ks','local.p12','--ks-pass','stdin',
                '--out','fixture.apk','aligned.apk'],data=(pw+'\n').encode())
    run('verify',[tools/'apksigner','verify','fixture.apk'])
    manifest=run('permissions',[tools/'aapt2','dump','permissions','fixture.apk'])
    check("uses-permission" not in manifest)
    receipt=dict(build=True,requested_permissions=0,apk_bytes=(base/'fixture.apk').stat().st_size,
        apk_sha256=hashlib.sha256((base/'fixture.apk').read_bytes()).hexdigest(),fixture_sha256=EXPECTED)
    print(json.dumps(receipt,sort_keys=True),flush=True)
    STAGE="avd"
    label="HcsnTest"+secrets.token_hex(5)
    image='system-images;android-36;google_apis;x86_64'
    run('avd',['avdmanager','create','avd','-n',label,'-k',image],
        data=b'no\n',timeout=65)
    # Only an unused, local emulator port. The separate adb server never receives
    # a command without an explicit serial except for its own start and stop.
    def available(port):
        with socket.socket() as sock:
            try:
                sock.bind(('127.0.0.1',port))
                return True
            except OSError:
                return False
    port=next(i for i in range(5584,5552,-2) if available(i) and available(i+1))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        server=sock.getsockname()[1]
    env["ANDROID_ADB_SERVER_PORT"]=str(server)
    env["ADB_SERVER_SOCKET"]="tcp:localhost:"+str(server)
    adb=[sdk/'platform-tools/adb','-P',str(server)]
    serial=adb+['-s',f'emulator-{port}']
    emu=None
    try:
        # Start our dedicated server after emulator initialization.
        STAGE='boot'
        cmd=[sdk/'emulator/emulator','-avd',label,'-port',str(port),'-no-snapshot','-no-audio',
             '-no-window','-no-boot-anim','-no-metrics','-gpu','swiftshader_indirect','-feature','-Vulkan','-accel','on','-cores','4','-memory','3584','-skin','480x800','-no-snapshot-save','-camera-front','none','-camera-back','none']
        with open(base/'emulator.log','w') as log:
            emu=subprocess.Popen(cmd,env=env,cwd=folder,stdout=log,stderr=log,start_new_session=True)
        print(json.dumps({'avd_started':True}),flush=True)
        time.sleep(7)
        run('adb_isolated',adb+['start-server'])
        STAGE='boot'
        deadline=time.monotonic()+590
        tick=0
        identified=False
        while time.monotonic()<deadline:
            if emu.poll() is not None:
                STAGE='emulator_exit'
                break
            if not identified:
                namecheck=subprocess.run(serial+['emu','avd','name'],env=env,cwd=folder,
                             capture_output=True,timeout=15)
                identified=label in namecheck.stdout.decode('utf8','replace').splitlines()
                if not identified:
                    if tick in (0,12,35): print(json.dumps({'avd_verified':False,'tick':tick}),flush=True)
                    tick+=1
                    time.sleep(2)
                    continue
                print(json.dumps({'avd_verified':True}),flush=True)
            p=subprocess.run(serial+['shell','getprop','sys.boot_completed'],env=env,cwd=folder,
                             capture_output=True,timeout=30)
            if p.returncode==0 and p.stdout.strip()==b'1':
                break
            tick+=1
            if tick in (1,5,14,25,50,100,130,160,190,230,260) or tick%30==0:
                if p.returncode==0:
                    boot={}
                    for prop in ('init.svc.bootanim','init.svc.zygote','init.svc.surfaceflinger','sys.boot_completed','dev.bootcomplete'):
                        temp=subprocess.run(serial+['shell','getprop',prop],env=env,cwd=folder,capture_output=True,timeout=20)
                        v=temp.stdout.decode('ascii','replace').strip()
                        boot[prop]=v if v in ('running','stopped','restarting','1','0','') else 'other'
                    print(json.dumps(boot),flush=True)
                raw=(base/'emulator.log').read_text(errors='replace')[-16000:].lower()
                print(json.dumps(dict(boot=tick,avd_running=emu.poll() is None,
                    console={k:raw.count(k) for k in ('boot completed','adb','error','fatal','failed','cold boot','kvm','booting')},
                    observation=[t for t in ('offline','not found','unauthorized','cannot connect') if t in p.stderr.decode(errors='replace')])),flush=True)
            time.sleep(2)
        else:
            raise TimeoutError("boot")
        check(emu.poll() is None)
        # Verify this run's unguessable AVD name before any application command.
        current=run('avd_identity',serial+['emu','avd','name'])
        check(label in current.splitlines())
        check(run('api',serial+['shell','getprop','ro.build.version.sdk'])=='36')
        status=run('install',serial+['install','--no-streaming','-t',str(base/'fixture.apk')])
        check('Success' in status)
        out=run('probe',serial+['shell','am','instrument','-w','-e','payload',items.hex(),
                PACKAGE+'/.DraftProbe'],timeout=480)
        expected="PASS records=480 stale_rejections=480 touches=480 reopened=1 matched=480 sha256="+EXPECTED
        if "proof="+expected not in out or "INSTRUMENTATION_CODE: -1" not in out:
            import re
            print(json.dumps(dict(stage="probe",fail=re.findall(r'proof=FAIL stage=([A-Za-z0-9_]+)',out))),
                  flush=True)
            raise ValueError('probe')
        check('Success' in run('remove',serial+['uninstall',PACKAGE]))
        print(json.dumps(dict(proof=expected,api=36,disposable_avd=True,uninstalled=True)),flush=True)
    finally:
        if emu and emu.poll() is None:
            try:
                os.killpg(emu.pid,signal.SIGTERM)
                emu.wait(timeout=14)
            except subprocess.TimeoutExpired:
                os.killpg(emu.pid,signal.SIGKILL)
                emu.wait(timeout=8)
            except ProcessLookupError:
                pass
        subprocess.run(adb+['kill-server'],env=env,cwd=folder,capture_output=True,timeout=12)

def main(sources):
    env={k:os.environ[k] for k in ('PATH','LANG','JAVA_HOME','LD_LIBRARY_PATH') if k in os.environ}
    roots=[Path(os.environ[k]) for k in ('ANDROID_HOME','ANDROID_SDK_ROOT') if k in os.environ]
    roots+=[Path.home()/'Android/Sdk',Path('/opt/android-sdk'),Path('/usr/lib/android-sdk')]
    env["ANDROID_HOME"]=str(next(p for p in roots if (p/"emulator/emulator").is_file()
        and (p/"system-images/android-36/google_apis/x86_64/system.img").is_file()))
    with tempfile.TemporaryDirectory(prefix="hepta_emulator_") as d:
        workspace(d,sources,env)
    check(not Path(d).exists())
    print(json.dumps({"temporary_files_removed":True}),flush=True)

if __name__=="__main__":
    try:
        here=Path(__file__).resolve().parent
        s={n:(here/n).read_text(encoding="utf-8") for n in
            ("DraftActivity.java","DraftProbe.java","AndroidManifest.xml")}
        sys.path.insert(0,str(here.parent))
        import speech_desk as d
        waves,truth=d.inputs(Path(sys.argv[1]).resolve())
        answers=d.predict(waves,Path(sys.argv[2]).resolve())
        s['predictions']=bytes(int(i) for k in d.ARMS for i in answers[k])
        check(hashlib.sha256(s['predictions']).hexdigest()==EXPECTED)
        print(json.dumps(dict(correct={k:int((answers[k]==truth).sum()) for k in d.ARMS},
              counts=[120]*4)),flush=True)
        main(s)
    except Exception as e:
        print(json.dumps({"stage":STAGE,"error":type(e).__name__}),flush=True)
        sys.exit(1)
