"""Reuse pinned sources and the same controller. Only dimension, loading and restart interval change."""
import argparse
import base64
import json
from pathlib import Path
import zlib
from package import HERE, PREVIOUS, program, sha256


def replace_once(src,old,new):
    if src.count(old)!=1:
        raise ValueError(old)
    return src.replace(old,new)


def wide_source(repo,previous=PREVIOUS):
    small=program(previous)
    # Generate a separate Rust adapter without changing the small-model fixture.
    small=small[:small.rindex('\nguard=')]
    small=replace_once(small,"'(32,2)'","'(1024,24)'")
    small=replace_once(small,"    return src\n",'''    change('host.rs','let path=directory.join("weight.f32");',
        'let fd:u32=a[12].parse()?; let path=std::path::PathBuf::from(format!("/proc/self/fd/{fd}"));')
    change('witness.rs','stop_here("crash")?;', 'if next.sequence==8 {stop_here("crash")?;}')
    return src
''')
    for old,new in [('D, LAYERS = 32, 2','D, LAYERS = 1024, 24'),
                    ('len(values)==512','len(values)==196608'),("'<128f'","'<49152f'"),("'<128I'","'<49152I'"),
                    ('proc=subprocess.Popen(cmd,stdin=', 'proc=subprocess.Popen(cmd,pass_fds=(self.fd,),stdin=')]:
        small=replace_once(small,old,new)
    guard=(HERE/'wal.rs').read_text()
    for old,new in [('a.len()!=12','a.len()!=13'),('(recover && stop!=start+1)','(recover && (stop!=16 || start!=7))'),
                    ('pending.reopen(stop,&a[10],prefix_at(stop))?', 'pending.reopen(start+1,&a[10],prefix_at(start+1))?'),
                    ('format!("{stop}.frame")','format!("{}.frame",start+1)'),
                    ('show(&directory,stop,approved','show(&directory,start+1,approved'),
                    ('    }else{\n        for seq in start+1..=stop {', '    }\n    {\n        let first=if recover {start+2} else {start+1};\n        for seq in first..=stop {')]:
        guard=replace_once(guard,old,new)
    raw=(repo/'research/hcsn_owner_tick_20261228/small.jsonl').read_bytes()
    if sha256(raw).hexdigest()!='81ece5ef0c6125304b22883cfbe33d2e013a2cbce4d9b724ca0e9544612b220b':
        raise ValueError('archived 0.1B')
    report=json.loads(raw.splitlines()[0])
    evidence=json.loads((HERE.parents[2]/'research/hcsn_owner_wal_20261228/ARCHIVE.json').read_bytes())
    if evidence['checkpoints']!=[x['checkpoint'] for x in report['ticks']]:
        raise ValueError('archived anchors')
    evidence.update({k:report[k] for k in ('logit_sha256','prediction_sha256')})
    return small+'\nguard='+repr(guard)+'\nevidence='+repr(evidence)+'''
def events(n):
    return external_events[:256*n]
''' +(HERE/'wide.py').read_text()


def wide_suffix(repo,previous=PREVIOUS):
    body=wide_source(repo,previous)+'\nrun_physical(variants[0],helpers)\n'
    raw=base64.b64encode(zlib.compress(body.encode(),9)).decode()
    # Do not replace the loader's global names (e.g. basis, prepare, require).
    return ('''
import base64 as _b64, zlib as _z
_wal_namespace={k:globals()[k] for k in ('roots','pins','provided','files','materialize','cargo','variants')}
_wal_namespace['helpers']={k:globals()[k] for k in ('basis','prepare','panel_input','quant','SIZES','dig')}
exec(_z.decompress(_b64.b64decode('''+repr(raw)+''')),_wal_namespace)
''').encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--repo',type=Path,default=HERE.parents[2])
    p.add_argument('--previous',type=Path,default=PREVIOUS)
    args=p.parse_args()
    raw=wide_suffix(args.repo,args.previous)
    with args.output.open('xb') as f:
        f.write(raw)
    print(len(raw),sha256(raw).hexdigest())
