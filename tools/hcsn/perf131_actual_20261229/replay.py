"""Read-only local trial replay with numeric clocks, resource costs and hashes only."""
import base64
import hashlib
import json
from pathlib import Path
import re
import sys
import zlib

TRIAL='89f17073951b94ff7b273f1cb852a0330def2a50'
DRIVER='8408e8a7c8ef0c9f1aa6b5ffca696794861e2afab1b7cb99c1170aa588ea16eb'
PROTOCOL='fc849c154a13b3944b75fada1f66ac5492b5b314081ece699acfaf23bc4a50b1'
PROFILE='1bf3ebfa7c3323155d36c8c6f4f58c8c2175e18cc593f4467a92a4b95ddf4af4'
NUMBERS="""lanes window_ns total_ns to_B_ns after_B_ns actor_us actor_pre_B_us actor_post_B_us
scorer_us template_builder_us template_builder_ns throttle_us memory_peak task_peak scorer_mem_peak
scorer_task_peak scorer_throttle_us driver_ns collected_lane_us builder_process_us live_B_ns
live_B2_ns live_C_ns inspection_ns""".split()
ORDER='RTRTTRTRRT'

def check(ok,why):
    if not ok:raise ValueError(why)
def wire(obj):
    return (json.dumps(obj,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()
def sha(data):return hashlib.sha256(data).hexdigest()
def body(path):
    check(path.is_file() and path.resolve()==path and path.stat().st_size<=4<<20,'file')
    return path.read_bytes()
def get(path):
    b=body(path)
    j=json.loads(b)
    check(wire(j)==b,'not canonical')
    return j
def setup(root,pin):
    folder=root/'protocol'
    source=folder/'pin130.json'
    check(sha(body(source))==pin,'pin')
    info=get(source)
    check(info['revision']==TRIAL and info['profile']==PROFILE,'build')
    check(sha(wire(info['scripts']))==PROTOCOL,'script set')
    for name,h in info['scripts'].items():
        check(sha(body(folder/name))==h,'script')
    sys.path.insert(0,str(folder))
    from prepare130 import verify_installation
    check(verify_installation('controller',None,pin)==info,'installation')
    for k in ('unit','cli','cases','junit','log'):
        check(re.fullmatch('[a-f0-9]{64}',info[k]),'identity')
    return info
def capture(root,journal,pin,n):
    check(1<=n<=len(ORDER),'count')
    info=setup(root,pin)
    from review130 import examine
    from reg72_contract import ids
    from reg96_tickcheck import ORDER as stages
    from nanos import timeline
    expected=timeline(stages)
    rows=[]
    nonces=set()
    for i in range(n):
        mode=ORDER[i]
        batch=6 if i<2 else 8
        label=f'LocalTrial{i:02d}'
        intent=dict(pin=pin,mode=mode,program=info['program'],slot=i,driver=DRIVER,kind='local')
        check(wire(intent)==body(journal/(label+'.intent')),'intent')
        ctl=get(journal/(label+'.relay'))
        check(ctl['driver']==DRIVER and ctl['kind']=='local' and ctl['label']==label
              and ctl['ix']==batch and ctl['variant']=='RT'.index(mode),'relay')
        a,b=journal/'actor'/label,journal/'scorer'/label
        rec=examine(ctl,a,b,pin,info['program'])
        data=wire(dict(rec,pin=pin,driver=DRIVER,qualification=False,transport='local',diagnostic=True))
        check(data==body(journal/(label+'.checked')),'checked replay')
        charge=get(a/'charge.json')
        nonce=charge['template']['nonce']
        check(nonce not in nonces,'reused template')
        nonces.add(nonce)
        lanes=[]
        for key,h in zip(ids(batch),rec['log_hashes'],strict=True):
            log=body(a/(key+'.log'))
            check(sha(log)==h,'log')
            spans=[]
            previous=0
            marks=[s.split() for s in log.decode().splitlines() if s.startswith(('CPUPOINT ','SUBPOINT '))]
            for (tag,name),(kind,label_value,v) in zip(expected,marks,strict=True):
                check((tag,name)==(kind,label_value),'marker')
                t=int(v)
                check(t>=previous and t>0,'clock')
                spans.append(t-previous)
                previous=t
            lanes.append(spans)
        rt=rec['runtime']
        check([sum(r) for r in zip(*lanes,strict=True)]==rt['detail']['segments_ns'],'sum')
        check(rt['executor']=={'R':'two','T':'current'}[mode],'arm')
        phases=[charge['process']['phases'][k][0] for k in ('B','B2','C')]
        costs={k:rec[k] for k in NUMBERS}
        check(all(type(x) is int and x>=0 for x in costs.values()),'resource')
        rows.append(dict(slot=i,arm=mode,live_ns=phases,lane_segments_ns=lanes,
                         runtime_sha=sha(wire(rt)),replay_sha=sha(data),template_sha=rt['template_id'],
                         mutations=len(set(rec['refused'])),costs=costs))
    return dict(qualification=False,mode='local',pin=pin,driver=DRIVER,trial=TRIAL,
                build={k:info[k] for k in ('cli','unit','cases','junit','log','profile')},
                protocol=PROTOCOL,rows=rows)
def compress(obj):
    b=wire(obj)
    return sha(b)+' '+base64.b64encode(zlib.compress(b,9)).decode()
def unpack(raw):
    h,enc=(raw.decode() if isinstance(raw,bytes) else raw).split()
    b=zlib.decompress(base64.b64decode(enc,validate=True))
    check(sha(b)==h and len(b)<=1<<20,'digest or length')
    return json.loads(b)
if __name__=='__main__':
    _,root,journal,pin,n=sys.argv
    print(compress(capture(Path(root).resolve(strict=True),Path(journal).resolve(strict=True),pin,int(n))))
