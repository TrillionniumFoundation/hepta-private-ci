"""Build and execute a single task-isolated offscreen Adreno inference job."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

SERIAL='ZY22LS7WZT'
REMOTE='/data/local/tmp/hepta-hcsn-growth-85cbbb-20261229-v1'
OLD=Path('/home/qq/hepta-razr-hcsn-6e5b8fc16353-20261227')
TOOL_REPORT=OLD/'build-r2/build-report.json'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    with path.open('w') as f:
        f.write(json.dumps(value,indent=2)+'\n');f.flush();os.fsync(f.fileno())


def main(root):
    manifest=json.loads((root/'MANIFEST.json').read_text())
    for name,digest in manifest['files'].items():
        if sha(root/name)!=digest:raise ValueError('input binding: '+name)
    output=root/'executed_v1'
    output.mkdir(exist_ok=False)
    tool_report=json.loads(TOOL_REPORT.read_text())
    tools=tool_report['tools']
    for name,item in tools.items():
        if sha(item['path'])!=item['sha256']:raise ValueError('tool binding: '+name)
    report=dict(schema='hepta.hcsn.growth-runtime.adreno-host.v1',host='ai395',serial=SERIAL,
        remote_directory=REMOTE,manifest_sha256=sha(root/'MANIFEST.json'),tools=tools,
        commands=[],remote_execution_attempted=False,passed=False,optimizer_steps=0,backward_calls=0,
        app_install_operations=0,input_operations=0,activity_launch_operations=0,screen_capture_operations=0)
    def save():write(output/'HOST_RESULT.json',report)
    def run(argv,timeout=30,check=True):
        started=time.monotonic_ns()
        result=subprocess.run([str(x) for x in argv],capture_output=True,text=True,timeout=timeout)
        report['commands'].append(dict(argv=[str(x) for x in argv],returncode=result.returncode,
            stdout=result.stdout,stderr=result.stderr,elapsed_ns=time.monotonic_ns()-started))
        save()
        if check and result.returncode:raise RuntimeError('command failed: '+str(argv[0])+': '+str(result.returncode))
        return result
    def adb(*args,**kwargs):return run(['/usr/bin/adb','-s',SERIAL,*args],**kwargs)
    save()
    try:
        build=output/'build';build.mkdir();classes=build/'classes';classes.mkdir();dex=build/'dex';dex.mkdir()
        run([tools['javac']['path'],'-encoding','UTF-8','-source','8','-target','8','-bootclasspath',tools['android_jar']['path'],'-d',classes,root/'GrowthAdreno.java'])
        classjar=build/'growth-classes.jar'
        with zipfile.ZipFile(classjar,'w',zipfile.ZIP_DEFLATED) as z:
            for path in sorted(classes.rglob('*.class')):z.write(path,path.relative_to(classes).as_posix())
        run([tools['java']['path'],'-cp',tools['r8_jar']['path'],'com.android.tools.r8.D8','--release','--min-api','30','--lib',tools['android_jar']['path'],'--output',dex,classjar])
        jar=build/'growth-adreno.jar'
        with zipfile.ZipFile(jar,'w',zipfile.ZIP_DEFLATED) as z:z.write(dex/'classes.dex','classes.dex')
        report['build_outputs']={name:dict(sha256=sha(path),bytes=path.stat().st_size) for name,path in [('growth-adreno.jar',jar),('classes.dex',dex/'classes.dex')]}
        if adb('get-state').stdout.strip()!='device':raise RuntimeError('expected connected device')
        report['boot_id_before']=adb('shell','cat','/proc/sys/kernel/random/boot_id').stdout.strip()
        report['model']=adb('shell','getprop','ro.product.model').stdout.strip()
        report['soc']=adb('shell','getprop','ro.soc.model').stdout.strip()
        if report['model']!='XT2551-3':raise RuntimeError('unexpected phone model')
        exists=adb('shell','test','-e',REMOTE,check=False)
        if exists.returncode!=1:raise RuntimeError('task directory already exists or check failed')
        adb('shell','mkdir',REMOTE)
        payload={'growth-adreno.jar':jar,'INPUT.json':root/'INPUT.json','growth.comp':root/'growth.comp','MANIFEST.json':root/'MANIFEST.json'}
        report['device_inputs']={name:dict(sha256=sha(path),bytes=path.stat().st_size) for name,path in payload.items()}
        for name,path in payload.items():
            adb('push',path,REMOTE+'/'+name)
            actual=adb('shell','sha256sum',REMOTE+'/'+name).stdout.split()[0]
            if actual!=sha(path):raise RuntimeError('device content binding: '+name)
        command=['shell','env','CLASSPATH='+REMOTE+'/growth-adreno.jar','/system/bin/timeout','-s','KILL','45','/system/bin/app_process','/system/bin','org.trillionnium.hepta.growth.GrowthAdreno',
            REMOTE+'/INPUT.json',REMOTE+'/growth.comp',REMOTE+'/RESULT.json',sha(root/'INPUT.json'),sha(root/'growth.comp')]
        write(output/'EXECUTION_INTENT.json',dict(adb_serial=SERIAL,argv=command,single_attempt=True,device_watchdog_seconds=45,internal_deadline_ms=30000))
        report['remote_execution_attempted']=True;save()
        actual=adb(*command,timeout=60,check=False)
        report['execution_returncode']=actual.returncode
        report['boot_id_after']=adb('shell','cat','/proc/sys/kernel/random/boot_id').stdout.strip()
        if report['boot_id_after']!=report['boot_id_before']:raise RuntimeError('phone boot changed')
        adb('pull',REMOTE+'/RESULT.json',output/'DEVICE_RESULT.json')
        remote_sha=adb('shell','sha256sum',REMOTE+'/RESULT.json').stdout.split()[0]
        if remote_sha!=sha(output/'DEVICE_RESULT.json'):raise RuntimeError('device result hash')
        result=json.loads((output/'DEVICE_RESULT.json').read_text())
        report['device_result_sha256']=remote_sha
        report['device_summary']={k:v for k,v in result.items() if k not in ('profiles','metadata_boundaries')}
        report['profile_summaries']=[{k:v for k,v in item.items() if k!='observations'} for item in result.get('profiles',[])]
        report['boundary_summary']={k:v for k,v in result.get('metadata_boundaries',{}).items() if k!='observations'}
        report['passed']=actual.returncode==0 and result['passed']
        for name,path in payload.items():
            actual=adb('shell','sha256sum',REMOTE+'/'+name).stdout.split()[0]
            if actual!=sha(path):raise RuntimeError('post-execution device input changed: '+name)
        report['device_inputs_unchanged']=True
    except BaseException as error:
        report['passed']=False;report['error']=type(error).__name__+': '+str(error);save();raise
    finally:save()
    print(json.dumps({k:v for k,v in report.items() if k not in ('commands','tools')},indent=2))
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main(Path(sys.argv[1]).resolve()))
