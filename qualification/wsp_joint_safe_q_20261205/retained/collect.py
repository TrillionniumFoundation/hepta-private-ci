"""Zero-forward archive inventory and exact candidate patch reconstruction."""
from pathlib import Path
import copy
import gzip
import hashlib
import io
import json
import os
import resource
import stat
import struct
import sys
import tarfile
import time

SCOPES={
 'primary':'/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1',
 'certificate':'/home/qian-qi/.local/state/wsp-train64-joint-certificate-20261205-v1',
 'map_initial_resource_failure':'/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v1',
 'map_completed':'/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2',
 'native':'/home/qian-qi/.local/state/wsp-train64-joint-safe-native-20261205-v1'}
PINS={
 'primary/PLAN.json':'d0e3c7d3f377a02d074e35483019cee4c2d37d389c12ea3aa919254ddef7f537',
 'primary/output/RESULT.json':'7cb8670f033ec0556abfd9d20bbf69b50d616fc61d5a3afe9dcac8fa8ac2be4c',
 'certificate/PLAN.json':'9974e26b5c21951cb3d9054c702135dfba6a42f90bf92f1ff89ca0307d397c94',
 'certificate/output/RESULT.json':'3eac004376d9100268c85c3ff77a1f157a020615e570229b2bdb9370a4fe93d9',
 'map_initial_resource_failure/PLAN.json':'097512757dde5cd2b327303575f12a25d864f2651b4bd233c5f367e1e9ca77d9',
 'map_completed/PLAN.json':'e3f532f1865e85d4a04d3c486cad0a577fee92b5e2b4f0df62847b5f157837c6',
 'map_completed/output/RESULT.json':'85a53ead6e462a9de2226b3237ba2d9ec1cf861dec7e71290475aa162d4e34c9',
 'native/PLAN.json':'9767a349e4d69deda5201c03e1d743f5aceadb08035ac5c98b3ec44fe06fd277',
 'native/output/RESULT.json':'71fa3d4f2cf6638cdf159a0f0c9ade65f633e760d1ce024b593e9ea0d285f9c9'}


def sha(x):return hashlib.sha256(x).hexdigest()
def encoded(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def identity(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def inventory():
    entries={}
    for scope,root in SCOPES.items():
        for p in sorted(Path(root).rglob('*')):
            s=p.lstat()
            assert not stat.S_ISLNK(s.st_mode)
            if stat.S_ISDIR(s.st_mode):continue
            assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
            entries[scope+'/'+str(p.relative_to(root))]=(p,identity(s))
    return entries


def words(m):
    n=m['network'];x=[v for row in n['w1'] for v in row]+n['b1']+[v for row in n['w2'] for v in row]+n['b2']
    assert len(x)==4324
    return [struct.pack('<d',v) for v in x]


def main():
    start=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(45,50));resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2)
    out=Path(sys.argv[1]);out.mkdir(mode=0o700,exist_ok=False)
    before=inventory();manifest={}
    for name,(p,stamp) in before.items():
        h=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
        assert identity(p.stat())==stamp
        manifest[name]={'path':str(p),'bytes':stamp[2],'sha256':h.hexdigest(),'stat_identity':list(stamp)}
    assert set(PINS)<=set(manifest)
    for name,pin in PINS.items():assert manifest[name]['sha256']==pin
    assert not any(n.startswith('map_initial_resource_failure/output/') for n in manifest)
    base_path=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts/TRAINED_MODEL.json')
    base_raw=base_path.read_bytes();assert sha(base_raw)=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
    base=json.loads(base_raw);old=words(base)
    mapping=json.loads((Path(SCOPES['map_completed'])/'output/RESULT.json').read_bytes())
    assert mapping['selected_target_index']==1 and len(mapping['targets'])==25
    members={};reconstructions=[]
    for entry in mapping['targets']:
        i=entry['index']
        for key in ['target_constraints','receipt']:
            if key in entry:
                descriptor=entry[key];p=Path(descriptor['path']);raw=p.read_bytes()
                assert len(raw)==descriptor['bytes'] and sha(raw)==descriptor['sha256']
                members['map/'+p.name]=raw
        if 'candidate' not in entry:continue
        pin=entry['candidate'];raw=Path(pin['path']).read_bytes();assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256']
        model=json.loads(raw);new=words(model);changes=[j for j,(a,b) in enumerate(zip(old,new)) if a!=b]
        assert set(changes)<=(set(range(4128,4272))|{4320,4321,4322})
        patch={'original_sha256':sha(base_raw),'candidate':pin,'target_index':i,
               'words':4324,'allowed_words':147,'protected_words':4177,
               'changes':[{'index':j,'old_f64le':old[j].hex(),'new_f64le':new[j].hex()} for j in changes]}
        rebuilt=copy.deepcopy(base)
        for change in patch['changes']:
            j=change['index'];v=struct.unpack('<d',bytes.fromhex(change['new_f64le']))[0]
            if j<4320:rebuilt['network']['w2'][(j-4128)//48][(j-4128)%48]=v
            else:rebuilt['network']['b2'][j-4320]=v
        assert encoded(rebuilt)==raw
        members['patches/%02d.PATCH.json'%i]=encoded(patch)
        reconstructions.append({'target_index':i,'bytes':len(raw),'sha256':sha(raw),'changed_words':len(changes),'full_model_exact_reconstruction':True})
    assert len(reconstructions)==20
    assert inventory()==before and sha(base_path.read_bytes())==sha(base_raw)
    manifest_raw=encoded({'scopes':SCOPES,'files':manifest,'files_unchanged_after_collection':True})
    (out/'RAW_EVIDENCE_MANIFEST.json').write_bytes(manifest_raw)
    members['MODEL_RECONSTRUCTION_RECEIPT.json']=encoded({'original_sha256':sha(base_raw),'candidates':reconstructions})
    payload=io.BytesIO()
    with tarfile.open(fileobj=payload,mode='w') as t:
        for name,raw in sorted(members.items()):
            item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o600;item.mtime=0;t.addfile(item,io.BytesIO(raw))
    archive=gzip.compress(payload.getvalue(),mtime=0);(out/'SMALL_MAP_RECORDS.tar.gz').write_bytes(archive)
    result={'status':'PASS','new_model_calls':0,'new_optimizer_calls':0,'new_draws':0,
            'original_scopes_unchanged':True,'manifest_bytes':len(manifest_raw),'manifest_sha256':sha(manifest_raw),
            'raw_files':len(manifest),'raw_bytes':sum(x['bytes'] for x in manifest.values()),
            'exact_reconstructed_candidates':len(reconstructions),'archive_bytes':len(archive),'archive_sha256':sha(archive),
            'archive_members':len(members),'wall_seconds':time.monotonic()-start}
    (out/'RESULT.json').write_bytes(encoded(result));print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
