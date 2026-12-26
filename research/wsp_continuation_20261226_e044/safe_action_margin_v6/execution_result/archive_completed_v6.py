"""Archive completed v6 evidence only; no scientific imports."""
from pathlib import Path
import hashlib,io,json,os,resource,signal,stat,tarfile,time,zipfile
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()+bytes([10])
def main():
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_CPU,(45,46));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30));resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0));signal.alarm(60)
    start=time.monotonic();cpu=time.process_time();root=Path('/home/qian-qi/hepta-wsp-e044-safe-margin-v6-20261226')
    done=json.loads((root/'science_run_r1'/'PIPELINE_RESULT.json').read_bytes())
    assert done['status']=='exact_no_difference' and done['stage_attempts']==done['stages_completed']==27
    target=root/'delivery';assert not target.exists()
    roots={'startup_and_science':root,'isolated_dependency':Path('/home/qian-qi/hepta-wsp-e044-v6-deps-20261226')}
    files={};unique={};dirs={};total=0
    for prefix,base in roots.items():
        for p in sorted(base.rglob('*')):
            st=p.lstat();name=prefix+'/'+str(p.relative_to(base))
            if stat.S_ISDIR(st.st_mode):dirs[name]=stat.S_IMODE(st.st_mode);continue
            assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=4<<20
            raw=p.read_bytes();after=p.stat()
            assert (st.st_ino,st.st_size,st.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
            ident=pin(raw);files[name]={**ident,'mode':stat.S_IMODE(st.st_mode)};unique.setdefault(ident['sha256'],(p,ident))
            total+=len(raw);assert len(files)<=5000 and total<=1<<30
    assert sum(row['bytes'] for p,row in unique.values())<=128<<20
    manifest={'schema':'hepta-v6-complete-content-addressed-evidence','science_job_id':'1a2b2bda28a-d253-301c9','pipeline':pin((root/'science_run_r1'/'PIPELINE_RESULT.json').read_bytes()),'files':files,'directories':dirs,'objects':{sha:ident for sha,(p,ident) in unique.items()},'coverage':'Every file in immutable startup/science root before delivery creation plus the supplied isolated dependency. Controller job metadata and transport logs are delivered separately.','reconstruction':'Read objects.tar.xz; copy each SHA256 object to every recorded file path and apply the recorded mode.','new_Actor_calls':0,'new_fits':0,'new_worlds':0}
    m=canon(manifest);buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w:xz',preset=6) as tar:
        for sha,(p,ident) in sorted(unique.items()):
            raw=p.read_bytes();assert pin(raw)==ident
            info=tarfile.TarInfo('objects/'+sha);info.size=len(raw);info.mode=0o600;info.mtime=0;info.uid=info.gid=0;info.uname=info.gname=''
            tar.addfile(info,io.BytesIO(raw))
    compressed=buf.getvalue();target.mkdir(mode=0o700);out=target/'Hepta_WSP_Safe_Action_Margin_V6_20261226.private.zip'
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_STORED) as z:
        for name,raw in [('MANIFEST.json',m),('objects.tar.xz',compressed)]:
            info=zipfile.ZipInfo(name,date_time=(2026,12,26,0,0,0));info.external_attr=0o600<<16;z.writestr(info,raw)
    out.chmod(0o600);verified={}
    with zipfile.ZipFile(out) as z:
        assert z.namelist()==['MANIFEST.json','objects.tar.xz'] and z.read('MANIFEST.json')==m
        with tarfile.open(fileobj=io.BytesIO(z.read('objects.tar.xz')),mode='r:xz') as tar:
            for member in tar:
                assert member.isfile() and member.name.startswith('objects/')
                sha=member.name.split('/',1)[1];assert sha not in verified
                raw=tar.extractfile(member).read();ident=pin(raw);assert ident==manifest['objects'][sha] and ident['sha256']==sha;verified[sha]=ident
    assert verified==manifest['objects']
    for row in files.values():assert verified[row['sha256']]=={k:row[k] for k in ('bytes','sha256')}
    receipt={'schema':'hepta-v6-evidence-archive-receipt','archive_path':str(out),'archive':pin(out.read_bytes()),'manifest':pin(m),'file_count':len(files),'unique_object_count':len(unique),'expanded_duplicate_bytes':total,'unique_object_bytes':sum(r['bytes'] for r in verified.values()),'all_decompressed_members_and_reconstructed_file_hashes_verified':True,'new_Actor_calls':0,'new_fits':0,'new_worlds':0,'packaging_CPU_seconds':time.process_time()-cpu,'packaging_wall_seconds':time.monotonic()-start,'scientific_limits_changed':False}
    with (target/'ARCHIVE_RECEIPT.json').open('xb') as f:f.write(canon(receipt));f.flush();os.fsync(f.fileno())
    print(json.dumps(receipt),flush=True);signal.alarm(0)
if __name__=='__main__':main()
