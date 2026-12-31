#!/usr/bin/python3
"""Read and preserve a completed native 048 recovery transaction; no phone writes."""
import argparse, fcntl, hashlib, json, os, re, shlex, stat, subprocess, sys, time
from pathlib import Path, PurePosixPath

ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
LOCK=Path('/home/qq/.local/state/hepta/razr-operation.lock')
ADB=Path('/usr/lib/android-sdk/platform-tools/adb')
BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
PKG='org.trillionnium.hepta.local'
BASE='/data/user/0/'+PKG
ACTIVE='files/mobi048-app-session.json'
SIDE=('files/mobi048-app-interrupted.json',ACTIVE+'.bak',ACTIVE+'.new')

def need(v,message):
    if not v: raise RuntimeError(message)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def decode(raw):
    def pairs(items):
        value={}
        for key,item in items:
            need(key not in value,'duplicate JSON key');value[key]=item
        return value
    return json.loads(raw.decode('utf-8','strict'),object_pairs_hook=pairs,
                      parse_constant=lambda _:need(False,'nonfinite JSON'))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apk-sha256',required=True);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'use python3 -I -B')
    need(re.fullmatch('[0-9a-f]{64}',a.apk_sha256) is not None,'exact installed APK hash required')
    need(a.out.parent==ROOT and a.out.resolve()==a.out and not a.out.exists(),'new task-owned output directory required')
    need(sha(ADB.read_bytes())=='05a1a4435e436230931acd8737fd68f31542d652731d3ca8c464cab7a42be226','original ADB changed')
    fd=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC)
    prefix=[str(ADB),'-H','127.0.0.1','-P','5037','-s','ZY22LS7WZT']

    def lock():
        shape=lambda x:(x.st_dev,x.st_ino,x.st_uid,x.st_gid,stat.S_IMODE(x.st_mode),x.st_nlink)
        x,y=LOCK.lstat(),os.fstat(fd)
        need(LOCK.resolve()==LOCK and stat.S_ISREG(x.st_mode) and shape(x)==shape(y)==(66306,55364314,1000,1000,0o600,1),'original lock identity changed')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)

    def call(words,private=False):
        lock()
        if private:words=['run-as',PKG]+words
        r=subprocess.run(prefix+['shell',shlex.join(words)],stdin=subprocess.DEVNULL,capture_output=True,timeout=20)
        need(len(r.stdout)<=65536 and len(r.stderr)<=4096,'bounded complete phone read required')
        return r

    def require(words,private=False):
        r=call(words,private)
        need(r.returncode==0,'phone read failed: '+r.stderr.decode('utf-8','replace'))
        return r.stdout

    def read(relative):
        path=PurePosixPath(relative)
        need(str(path)==relative and path.parts[0]=='files' and '..' not in path.parts
             and re.fullmatch('[A-Za-z0-9_./-]+',relative) is not None,'canonical private path required')
        lines=['set -eu','cd '+shlex.quote(BASE),'[ "$(id -u)" = 10481 ]']
        for parent in reversed(path.parents):
            if str(parent)=='.':continue
            q=shlex.quote(str(parent));lines+=['[ -d '+q+' ] && [ ! -L '+q+' ]','[ "$(stat -c %u '+q+')" = 10481 ]']
        lines+=['task_file='+shlex.quote(relative),'[ ! -L "$task_file" ] || exit 41',
          '[ -e "$task_file" ] || exit 40','[ -f "$task_file" ] || exit 42',
          '[ "$(stat -c %u "$task_file")" = 10481 ] || exit 43',
          '[ "$(stat -c %h "$task_file")" = 1 ] || exit 44',
          '[ "$(stat -c %a "$task_file")" = 600 ] || exit 45',
          '[ "$(stat -c %s "$task_file")" -le 65536 ] || exit 46',
          'task_before=$(stat -c "%d:%i:%s:%Y:%Z:%u:%g:%h" "$task_file")',
          'task_sha_before=$(sha256sum "$task_file")','cat "$task_file"',
          'task_after=$(stat -c "%d:%i:%s:%Y:%Z:%u:%g:%h" "$task_file")',
          'task_sha_after=$(sha256sum "$task_file")',
          '[ "$task_before" = "$task_after" ] && [ "$task_sha_before" = "$task_sha_after" ] || exit 70',
          'printf "%s\\n%s\\n" "$task_after" "$task_sha_after" >&2']
        r=call(['sh','-c','\n'.join(lines)],True)
        if r.returncode==40:
            need(not r.stdout and not r.stderr,'unexpected absent-file content')
            return None,{'relative_path':relative,'missing':True}
        need(r.returncode==0,'private read failed: '+relative)
        metadata=r.stderr.decode('utf-8','strict').strip().splitlines()
        need(len(metadata)==2 and metadata[1].split()[0]==sha(r.stdout),'private hash mismatch')
        return r.stdout,{'relative_path':relative,'missing':False,'bytes':len(r.stdout),'sha256':sha(r.stdout),'metadata':metadata[0]}

    def save(name,raw):
        path=a.out/name
        with path.open('xb') as f:f.write(raw)
        return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}

    try:
        need(require(['cat','/proc/sys/kernel/random/boot_id']).decode().strip()==BOOT,'phone boot changed')
        apk=require(['pm','path','--user','0',PKG]).decode().strip()
        need(re.fullmatch(r'package:/data/app/[A-Za-z0-9_~=+./-]+/base\.apk',apk) is not None,'one installed APK required')
        need(require(['sha256sum',apk[8:]]).decode().split()[0]==a.apk_sha256,'installed APK changed')
        need(require(['id','-u'],True).decode().strip()=='10481','App UID changed')
        raw,row=read(ACTIVE);need(raw is not None,'new idle journal missing');idle=decode(raw)
        tx=idle.get('recovery_transaction_id')
        need(idle.get('schema')=='hepta.mobi048.recovery-idle.v1' and idle.get('phase')=='recovery_idle'
             and idle.get('status')=='acknowledged_new_session_idle' and idle.get('app_uid')==10481
             and re.fullmatch('[0-9a-f]{32}',tx or '') is not None,'original recovery has not published a new idle journal')
        need(all(idle.get(k) is False for k in ('pending','running','automatic_resume','new_inference_started'))
             and idle.get('old_native_cleanup')=='unknown','recovery policy changed')
        directory='files/mobi048-acknowledgements/'+tx
        inventory=['find',directory,'-maxdepth','1','-mindepth','1','-print']
        names=sorted(require(inventory,True).decode('utf-8','strict').splitlines())
        need(1<=len(names)<=32 and len(names)==len(set(names))
             and all(re.fullmatch(re.escape(directory)+r'/(?:[A-Z-]+\.(?:record|json)|original-[0-9]{3}\.bin)',n) for n in names),'unexpected archive inventory')
        a.out.mkdir(mode=0o700);row['original']=save('mobi048-app-session.json',raw);rows=[row];data={}
        for name in names:
            b,record=read(name);need(b is not None,'archive entry disappeared')
            filename=PurePosixPath(name).name;record['original']=save(filename,b);rows.append(record);data[filename]=b
        for name in SIDE:
            b,record=read(name);need(b is None,'recovery sidecar remains');rows.append(record)
        barriers=require(['sh','-c','set -eu; cd '+shlex.quote(BASE)+'; for task_name in files/mobi048-app.recovery-pending-*; do [ ! -e "$task_name" ] && [ ! -L "$task_name" ] || printf "%s\\n" "$task_name"; done'],True)
        need(not barriers,'recovery pending barrier remains')
        need(read(ACTIVE)[0]==raw,'active journal changed during collection')
        need(sorted(require(inventory,True).decode().splitlines())==names,'archive inventory changed')
        need(data.get('NEW-IDLE.json')==raw,'archived new idle differs')
        history=decode(data['HISTORICAL.json'])
        need(sha(data['HISTORICAL.json'])==idle.get('historical_evidence_sha256'),'history hash differs')
        need(history.get('schema')=='hepta.mobi048.recovery-history.v1'
             and history.get('prior_request_id')==idle.get('interrupted_request_id')
             and history.get('old_native_cleanup')=='unknown'
             and history.get('missing_ready_is_not_never_started') is True and history.get('signals_sent') is False,'historical policy differs')
        for key,name in [('recovery_prepare_sha256','PREPARE.record'),('recovery_ack_sha256','ACK.record'),('recovery_quiescence_sha256','QUIESCENCE.record')]:
            need(sha(data[name])==idle.get(key),'idle proof hash mismatch: '+key)
        need(all(name in data for name in ('COMMIT.record','READY.record','FINAL-QUIESCENCE.record','BARRIER.record')),'original recovery record missing')
        need(require(['cat','/proc/sys/kernel/random/boot_id']).decode().strip()==BOOT,'phone boot changed')
        result={'schema':'hepta.mobi048.original-recovery-collection.v1','passed':True,'phone_writes':0,'phone_inputs':0,
          'activity_launches':0,'installed_apk_sha256':a.apk_sha256,'boot_id':BOOT,'recovery_transaction_id':tx,
          'idle':idle,'historical_evidence':history,'records':rows,'current_sidecars_and_pending_barriers_absent':True,
          'host_native_verifyReady_executed':False,'scope':'Raw collection and linked hashes; evaluate original native verification and subsequent cold startup separately.',
          'finished_unix_ns':time.time_ns()}
        ref=save('RESULT.json',(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
        print(json.dumps({'passed':True,'result':ref,'transaction_id':tx,'archive_files':len(names),'phone_writes':0},ensure_ascii=False))
    finally:os.close(fd)

if __name__=='__main__':main()
