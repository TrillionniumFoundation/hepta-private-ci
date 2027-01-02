#!/usr/bin/env python3
"""Enumerate actual r4 ABI failures with original readers; does not change gates."""
import argparse, hashlib, io, json, os, stat, types, zipfile
from pathlib import Path

PINS = {
    'parent_jar': (8343561, '860d6402e95fa6de28ab1eaa8920c7c3d9541521663afc017ac9318b699cec91'),
    'candidate_jar': (8339714, '924e5c63801e2b62ef065305e9e43403fa803dd66cf0ae9f47b158917664506b'),
    'reader': (43404, 'faa86d378c96b0f22c1235051262528118a455721829e5e5920b1f63361b4969'),
    'helper018': (23036, '54c82cfa2753a8eb9462c66494f1bd530b5c6b409ed82359a32cf7290cf287cf')}

def sha(raw): return hashlib.sha256(raw).hexdigest()
def need(ok, why):
    if not ok: raise ValueError(why)
def read(path, expected=None):
    path = Path(path).absolute()
    need(path.resolve(strict=True) == path, 'symlink input')
    with os.fdopen(os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)), 'rb') as stream:
        a=os.fstat(stream.fileno());need(stat.S_ISREG(a.st_mode) and 0<a.st_size<=32*1024*1024,'bounded input')
        raw=stream.read(32*1024*1024+1);b=os.fstat(stream.fileno())
    stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(raw)==a.st_size,'changed input')
    if expected is not None: need((len(raw),sha(raw))==tuple(expected),'actual pin differs '+str(path))
    return raw
def module(name,path,raw):
    value=types.ModuleType(name);value.__file__=str(path)
    exec(compile(raw,str(path),'exec'),value.__dict__);return value
def items(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();need(len(set(names))==len(names),'duplicate ZIP entry')
        return {n:z.read(n) for n in names if n.endswith('.class')}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plan',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();plan_raw=read(a.plan);plan=json.loads(plan_raw);raw={}
    need(plan.get('kind')=='classes','actual class plan')
    for key,expected in PINS.items():
        ref=plan[key];need((ref['bytes'],ref['sha256'])==expected,'fixed actual plan artifact '+key)
        raw[key]=read(ref['path'],expected)
    reader=module('actual_original_class_info',plan['reader']['path'],raw['reader'])
    helper=module('actual_original_018_abi',plan['helper018']['path'],raw['helper018'])
    old,new=items(raw['parent_jar']),items(raw['candidate_jar']);failures=[];checked=[]
    for name in sorted(set(old)&set(new)):
        if old[name]==new[name]: continue
        x,y=reader.class_info(old[name]),reader.class_info(new[name]);errors=[]
        if helper.header(old[name])!=helper.header(new[name]): errors.append({'kind':'header','old':helper.header(old[name]),'new':helper.header(new[name])})
        for kind in ('fields','methods'):
            present={(v['name'],v['descriptor'],v['access']) for v in y[kind]}
            lost=[v for v in x[kind] if not v['access']&2 and (v['name'],v['descriptor'],v['access']) not in present]
            if lost: errors.append({'kind':kind,'lost_nonprivate':lost,'new_members':y[kind]})
        try: helper.strict_abi({name:old[name]},{name:new[name]},reader.class_info);original_pass=True
        except AssertionError: original_pass=False
        need(original_pass==(not errors),'enumeration differs from actual original strict_abi')
        checked.append(name)
        if errors: failures.append({'class':name,'old_sha256':sha(old[name]),'new_sha256':sha(new[name]),'errors':errors})
    for key in PINS: need(read(plan[key]['path'],PINS[key])==raw[key],'input changed after analysis')
    need(read(a.plan)==plan_raw,'plan changed')
    out=a.out.absolute();need(not out.exists() and not out.is_symlink() and out.parent.resolve(strict=True)==out.parent,'fresh ordinary output')
    need(out not in [Path(v['path']).absolute() for v in plan.values() if isinstance(v,dict) and 'path' in v],'input output overlap')
    result={'schema':'hepta.actual-r4-full-abi-enumeration.v1','scope':'HOST_READ_ONLY_DIAGNOSTIC','plan':{'bytes':len(plan_raw),'sha256':sha(plan_raw)},
        'checked_changed_existing_classes':checked,'failures':failures,'failure_class_count':len(failures),'deleted_classes':sorted(set(old)-set(new)),
        'original_gate_changed':False,'exemptions':[],'phone_operations':0,'build_or_runtime_qualification':False}
    data=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    with out.open('xb') as stream: stream.write(data);stream.flush();os.fsync(stream.fileno())
    need(read(out)==data,'output readback')
    print(json.dumps({'output':str(out),'bytes':len(data),'sha256':sha(data),'failure_class_count':len(failures)}))
    return 0
if __name__=='__main__': raise SystemExit(main())
