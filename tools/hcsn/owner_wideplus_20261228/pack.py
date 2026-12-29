"""Emit one Linux offline experiment for the selected width. No fallback or implicit retries."""
import argparse
import base64
import inspect
import json
import os
from pathlib import Path
import sys
import zlib
from hashlib import sha256

HERE=Path(__file__).resolve().parent
REPO=Path(os.environ.get('WIDEPLUS_REPO',HERE.parents[2])).resolve()
WAL=REPO/'tools/hcsn/owner_wal_20261228'
sys.path.insert(0,str(WAL))

from wide_package import wide_source,replace_once
from evidence import deno,large,new_header,heads_after,require,SIZES
from run import owners


def fragment(name):
    return (HERE/name).read_text()


def foundation(size,ev):
    d,n=SIZES[size]
    count=33*d+4*n*(d+1)*d+28*(d+1)
    src=wide_source(REPO)
    # Preserve the reference sources. Do not include unrelated earlier research entry points.
    src=src[:src.index('    def negative(self,')]+src[src.rindex('\nguard='):]
    src=src[:src.index('def weight_bytes(')]+src[src.index('def durable('):]
    src=src[:src.index('def header_data(')]+src[src.index('def decide('):]
    src=src[:src.index('    def __init__(self,folder,code):')]+src[src.index('    def prior(self):'):]
    src=src[:src.index('    def command(self,binary,mode,stop,place=None):')]+src[src.index('    def execute(self,binary,mode,stop):'):]
    src=src[:src.index('\nevidence=')]+'\nevidence='+repr(ev)+'\n'+src[src.index('\ndef events(n):'):]
    src+='\nWEIGHT_BYTES='+str(count*4)+'\n'+fragment('capacity.py')
    src=src.replace("'(1024,24)'",f"'({d},{n})'").replace('==(1024,24)',f'==({d},{n})').replace('1024, 24',f'{d}, {n}')
    src=src.replace('0.1B',size).replace('100824092',str(count)).replace('403296368',str(count*4))
    src=src.replace('28*1025*4',f'28*{d+1}*4').replace('basis(1024)',f'basis({d})').replace('heads,1024',f'heads,{d}')
    src=src.replace("'1024','24'",f"'{d}','{n}'")
    src=src.replace('49152',str(2*d*n)).replace('196608',str(8*d*n)).replace('196816',str(8*d*n+208))
    # The SHA-256 strings in checked source data are never width-substituted.
    src=src[:src.index('\nevidence=')]+'\nevidence='+repr(ev)+'\n'+src[src.index('\ndef events(n):'):]
    if size=='0.1B':
        return pred(src,ev)
    for a,b in [('        fd,external_events,heads,construction=',
                 "        capacity('before-weights',2*WEIGHT_BYTES)\n        fd,external_events,heads,construction="),
                ('            t0=time.monotonic()', "            capacity('first',WEIGHT_BYTES)\n            t0=time.monotonic()"),
                ("            supervisor.execute(binary,'resume',16)",
                 "            capacity('recovery',WEIGHT_BYTES)\n            supervisor.execute(binary,'resume',16)"),
                ('report=dict(scope=', 'report=dict(budgets=budgets,scope=')]:
        src=replace_once(src,a,b)
    return src


def pred(src,ev):
    def template(name):
        source=fragment(name)
        for field,value in dict(ev,anchor=ev['checkpoints'][7],weights_bytes=list(bytes.fromhex(ev['weights'])),
                                head_bytes=list(bytes.fromhex(ev['head']))).items():
            source=source.replace('@'+field+'@',str(value))
        require('@' not in source,'template '+name)
        return source
    src=src[:src.index('def run_physical(')]+src[src.index('WEIGHT_BYTES='):]
    for a,b in [('step=transition(head,seq,x,scores,previous)','step=transition(head,seq,x,scores,previous,1 if seq<=8 else 2)'),
                ('next.sequence==8','next.sequence==9'),
                ('    inputs=assets[',"""    x,_=assets['panel_input']([evidence['y']]*8)
    inputs=assets[""")]:
        src=replace_once(src,a,b)
    ns={}
    exec(src,ns)
    guard=ns['guard']
    for old,new in [('generation!=1 || ',''),
                    ('start!=7','start!=8'),
                    ('        store.reopen(start,&a[7],prefix_at(start))?;',
                     '''        store.identity=first_identity;
        store.reopen(start,&a[7],prefix_at(start))?;
        store.identity=identity;'''),
                    ('create_new(start==0 && !recover)','create_new(!recover)'),
                    ('NeuronRuntime::recover(f,native,scope(),32,cfg.clone(),old,witness.clone())?',
                     '''let old_file=OpenOptions::new().read(true).write(true).open(directory.join("old.journal"))?;
        NeuronRuntime::test_pred_transition(old_file,f,parent,native,scope(),cfg.clone(),old,witness.clone())?'''),
                    ('if !out.tick.abstain','if out.model_runtime.weights_digest != digest || !out.tick.abstain')]:
        guard=replace_once(guard,old,new)
    src=replace_once(src,'guard='+repr(ns['guard']),'guard='+repr(guard))
    src=replace_once(src,'    return src\n',"""    change('host.rs','    let mut file=File::open(&path)?;',switch_rs+'    let mut file=File::open(&path)?;')
    change('host.rs','    assert_eq!(format!("{digest}"),a[4]);',
           '    if digest.to_string()!=a[4] {return Err("physical version mismatch".into());}')
    change('host.rs','    let initial=Frame',attach_rs+'    let initial=Frame')
    return src
""")
    for part in ('switch','attach','seed','bridge'):
        src+='\n'+part+'_rs='+repr(template(part+'.rs'))
    return '\n'.join([src,fragment('pilot.py'),inspect.getsource(new_header),inspect.getsource(heads_after),fragment('trial.py')])


def formulate(size,models):
    ev,pins=deno(REPO,models) if size=='0.1B' else large(REPO,models,size)
    source=foundation(size,ev)
    ns={}
    exec(compile(source,'<offline owner plus>','exec'),ns)
    require(ns['D']==SIZES[size][0] and ns['LAYERS']==SIZES[size][1] and ns['evidence']==ev,'source profile')
    return source,ns,pins


def suffix(source,size):
    program='bridge_trial' if size=='0.1B' else 'run_physical'
    complete=source+f'\nisolated({size!r},variants,{program},helpers)\n'
    blob=base64.b64encode(zlib.compress(complete.encode(),9)).decode()
    return ('''
import base64 as _b64, zlib as _z
_plus={k:globals()[k] for k in ('roots','pins','provided','files','materialize','cargo','variants')}
_plus['helpers']={k:globals()[k] for k in ('basis','prepare','panel_input','quant','SIZES','dig')}
exec(_z.decompress(_b64.b64decode('''+repr(blob)+''')),_plus)
''').encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('size',choices=SIZES)
    p.add_argument('models',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    source,ns,_=formulate(args.size,args.models)
    data=suffix(source,args.size)
    with args.output.open('xb') as out:
        out.write(data)
    print(args.size,len(data),sha256(data).hexdigest())
