"""Read existing gradient candidates into exact Q patches; no model calls."""
from fractions import Fraction as Q
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import os
import resource
import stat
import struct
import time

HERE=Path(__file__).resolve().parent
TRAIN=Path('/home/qian-qi/.local/state/wsp-safe-q-gradient-20261204-v1')
NATIVE=Path('/home/qian-qi/.local/state/wsp-safe-q-gradient-native-20261204-v1')
ORIGINAL=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts/TRAINED_MODEL.json')
ALLOW=set(range(4128,4272))|{4320,4321,4322}


def sha(raw):return hashlib.sha256(raw).hexdigest()


def meta(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def snapshot(path,keep=False):
    with path.open('rb')as f:
        before=os.fstat(f.fileno());assert stat.S_ISREG(before.st_mode) and not path.is_symlink()
        h=hashlib.sha256();parts=[]
        for raw in iter(lambda:f.read(1024**2),b''):
            h.update(raw)
            if keep:parts.append(raw)
        assert meta(before)==meta(os.fstat(f.fileno()))==meta(path.stat())
    return {'path':str(path),'bytes':before.st_size,'sha256':h.hexdigest(),'metadata':list(meta(before))},b''.join(parts)


def save(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with path.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def words(model):
    n=model['network'];a=[v for row in n['w1'] for v in row]+n['b1']+[v for row in n['w2'] for v in row]+n['b2']
    assert len(a)==4324
    return [struct.pack('<d',v) for v in a]


def main():
    start=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2);resource.setrlimit(resource.RLIMIT_CPU,(45,47))
    plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
    for expected in plan['inputs']+plan['sources']:
        actual,_=snapshot(Path(expected['path']));assert all(actual[k]==expected[k] for k in ('bytes','sha256'))
    out=HERE/'output';out.mkdir(mode=0o700,exist_ok=False)
    _,training_raw=snapshot(TRAIN/'output/RESULT.json',True);training=json.loads(training_raw)
    _,native_raw=snapshot(NATIVE/'output/RESULT.json',True);native=json.loads(native_raw)
    assert sha(training_raw)=='3bc9b4be1273412e0aa722ddfbb9c1efa0b892c9d7eb762cd24c6b0e64f8274e'
    assert sha(native_raw)=='e5a9eb2c6a4ad670beec0b123e5cac7ae5d80f9f0cb4e9a31251b9b667111fff'
    assert native['status']=='COMPLETE_BOTH_CANDIDATES_RETAINED' and native['native_calls']==64
    original_pin,original_raw=snapshot(ORIGINAL,True);assert sha(original_raw)=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
    original=json.loads(original_raw);a=words(original);patches=[]
    for method in ('fista','adam'):
        check=training['methods'][method]['serialized_exact_check'];expected=check['candidate']
        info,raw=snapshot(Path(expected['path']),True);assert all(info[k]==expected[k] for k in ('bytes','sha256'))
        candidate=json.loads(raw);b=words(candidate)
        indices=[i for i in range(4324) if a[i]!=b[i]];assert indices==sorted(ALLOW)==check['changed_indices']
        delta=[Q.from_float(struct.unpack('<d',b[i])[0])-Q.from_float(struct.unpack('<d',a[i])[0])for i in indices]
        assert sum(abs(v)for v in delta)==Q(check['l1_exact'])<=128
        assert max(abs(v)for v in delta)==Q(check['linf_exact'])<=16
        changes=[{'index':i,'expected_hex':a[i].hex(),'replacement_hex':b[i].hex()}for i in indices]
        rebuilt=json.loads(original_raw)
        for c in changes:
            i=c['index'];value=struct.unpack('<d',bytes.fromhex(c['replacement_hex']))[0]
            if i<4272:rebuilt['network']['w2'][(i-4128)//48][(i-4128)%48]=value
            else:rebuilt['network']['b2'][i-4320]=value
        rebuilt_raw=(json.dumps(rebuilt,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        assert rebuilt_raw==raw
        patch={'schema':'hepta.fit53.matched-gradient.exact-q-patch.v1','method':method,
               'original':{k:original_pin[k]for k in ('bytes','sha256')},'candidate':expected,
               'word_byte_order':'little-endian binary64','tensor':'network.f64','tensor_words':4324,
               'allowed_indices':sorted(ALLOW),'changed_words':147,'protected_words':4177,'changes':changes,
               'delta_l1_exact':check['l1_exact'],'delta_linf_exact':check['linf_exact'],
               'delta_l2_squared_exact':str(sum(v*v for v in delta)),
               'strict_margin_passed':check['final_exact_gate'],'strict_margin_violations':check['exact_violations'],
               'native_all_state_retention':native['methods'][method]['summary']['all_state_retention'],
               'candidate_reconstructed_byte_exact':True}
        patches.append(save(out/(method.upper()+'_EXACT_PATCH.json'),patch))
    records=[];total=0
    for name,root in [('training',TRAIN),('native',NATIVE)]:
        entries=sorted(root.rglob('*'));assert all(not p.is_symlink()for p in entries)
        for path in (p for p in entries if p.is_file()):
            info,_=snapshot(path);total+=info['bytes'];assert len(records)<2000 and total<=1024**3
            records.append({'root':name,'relative_path':str(path.relative_to(root)),**info})
    for record in records:assert meta(Path(record['path']).stat())==tuple(record['metadata'])
    manifest=save(out/'RAW_EVIDENCE_MANIFEST.json',{'roots':{'training':str(TRAIN),'native':str(NATIVE)},'files':records,'file_count':len(records),'total_bytes':total})
    for expected in plan['inputs']+plan['sources']:
        actual,_=snapshot(Path(expected['path']));assert all(actual[k]==expected[k]for k in ('bytes','sha256'))
    result={'status':'PASS','schema':'hepta.fit53.matched-gradient.patch-readback.v1','plan_sha256':sha(plan_raw),
            'patches':patches,'raw_manifest':manifest,'model_calls':0,'optimizer_calls':0,'new_draws':0,
            'both_candidates_reconstructed_byte_exact':True,'inputs_unchanged':True,'files':len(records),'total_bytes':total,
            'finished_utc':datetime.now(timezone.utc).isoformat(),'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()}
    print(json.dumps({'status':'PASS','result':save(out/'RESULT.json',result)}),flush=True)


if __name__=='__main__':main()
