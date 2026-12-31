"""Isolated readback check. Run in a fresh interpreter for the audit hook."""
from pathlib import Path
from hashlib import sha256
import os
import sys
import json
import numpy as np

BASE=Path(__file__).resolve().parents[2]
U8='aa06733096f99033f3307446a7eb5c23272a0ff32f9838901b3bad4ab37e5b5d'
F32='1275a1b3d45df1a2504a8695c93356b05a7f5b1ede1fa94e3a374d5725df099c'


def main():
    # Deny project key tables, previous models, authoring code and packed source.
    # Diagnostic for accidental dependencies. No security boundary is implied.
    allowed={'engine/stem.py','engine/hia_theta.py','engine/joint_coeff/codec.py',
             'engine/joint_coeff/optics.py','engine/joint_coeff/replay.py',
             'work/binding/visual34.u8','work/binding/visual34.f32'}
    seen=set()
    def audit(event,args):
        if event!='open' or not isinstance(args[0],(str,bytes)):
            return
        name=Path(os.fsdecode(args[0])).absolute()
        if not name.is_relative_to(BASE):
            return
        local=name.relative_to(BASE).as_posix()
        if local.startswith('work/np/'):
            return
        if '/__pycache__/' in local:
            root,tail=local.split('/__pycache__/')
            local=root+'/'+tail.split('.')[0]+'.py'
        if local not in allowed:
            raise RuntimeError('unexpected project dependency')
        seen.add(local)
    sys.addaudithook(audit)
    from codec import open_layer,OFFSET,NBITS,require
    from replay import batch,feed,signature
    layer=BASE/'work/binding/visual34.u8'
    payload=layer.read_bytes()
    require(sha256(payload).hexdigest()==U8 and len(payload)==71680)
    bits=np.frombuffer(payload,dtype='u1')
    require(int(bits.max())<=1)
    reader=open_layer(bits.reshape(2560,28))
    compact=bits[OFFSET:OFFSET+NBITS]
    # The F32 source is only fingerprinted after construction of the reader.
    require('work/binding/visual34.f32' not in seen)
    stream=sha256()
    with layer.with_suffix('.f32').open('rb') as f:
        for part in iter(lambda:f.read(1048576),b''):
            stream.update(part)
    require(stream.hexdigest()==F32)
    require(not {'front','patch','signs','strokes','author'}.intersection(sys.modules))
    allowed.update({'engine/joint_external/PIN.json','engine/joint_external/.scratch/multiple+features.zip'})
    report={}
    for tag in ('dev','held'):
        images,y=batch(tag)
        scores=feed(reader,images)
        classes=np.asarray([reader.decision(t) for t in scores['signed']])
        report[tag]=dict(score_hash=signature(scores,reader.decision),
                         gated=[int((classes==y).sum()),int(((classes>=0)&(classes!=y)).sum()),
                                int((classes<0).sum())])
    # No reference metrics are read until both sets of signatures have been fixed.
    allowed.add('engine/joint_coeff/SHELL.json')
    check=json.loads((Path(__file__).parent/'SHELL.json').read_bytes())
    require(check['weights']==reader.digest())
    for tag,row in report.items():
        ref=check['splits'][tag]
        require(ref['score_hash']==row['score_hash'] and row['gated']==ref['counts']['signed']['gated'])
    return dict(projection=U8,source_weight_file=F32,bytes_read_for_region=len(compact),
                compact_sha256=sha256(compact.tobytes()).hexdigest(),keys=reader.digest(),
                metrics_read_after_both=True,results=report,matching_predictions=True,
                packed_json_used=False,compressed_rows_referenced=False,
                author_loaded=False,old_bank_loaded=False,
                host_numerics={name:sha256((BASE/name).read_bytes()).hexdigest()
                               for name in ['engine/stem.py','engine/hia_theta.py']})


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
