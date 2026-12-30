"""Recompute every bulk output from bit distances alone. No new runtime commits."""
import argparse
import json
import tempfile
from pathlib import Path
import reader as H
import sensor as S
import score as V
from calendar_form.contract import canonical,require


def reconstruct(codes):
    q=1<<24
    prev=[-3*q]*10
    outputs=[]
    for row in codes:
        symbol=sum(1<<i for i,v in enumerate(row) if v>0)
        require(symbol<10)
        current=[q*(1-2*(symbol^k).bit_count()) for k in range(10)]
        outputs.append([symbol,max(abs(a-b) for a,b in zip(current,prev,strict=True))])
        prev=current
    return outputs


def verify(data):
    lock=H.lock()
    raw=(S.ROOT/'PREDICTIONS.json').read_bytes()
    receipt=json.loads(raw)
    published=json.loads((S.ROOT/'WINDOW.json').read_bytes())
    require(published['predictions']==S.h(raw) and lock==receipt['lock']==published['lock'])
    with tempfile.TemporaryDirectory() as work:
        d=Path(work)

        def compare(name,item):
            blob=canonical(item)+b'\n'
            require(receipt['files'][name]==S.h(blob))
            (d/name).write_bytes(blob)

        count=0
        for number,source in enumerate(S.SOURCES):
            rows=S.features(source,data)
            listing,unique=S.streams(source,rows)
            codes=[S.observe(source,row) for row in rows]
            buf=b''.join(S.token(z) for z in codes)
            panel=[reconstruct(z) for z in codes]
            compare(source+'_bulk.json',dict(source=source,sensor=number,sha=S.h(buf),
                outputs=panel,unique=unique,order=S.h(canonical(listing)),lock=lock))
            count+=sum(map(len,panel))
        for case in published['cases']:
            compare(f"{case['source']}_{case['stream']['slot']}.json",case['stream'])
        (d/'PREDICTIONS.json').write_bytes(raw)
        summary=V.collect(data,d)
        require(len(list(d.iterdir()))==9 and count==42360)
        for v in summary['sources'].values():
            for stage in V.GROUPS:
                require(v['all_rows'][stage]['comparisons']['vs_repeat']==0)
        print('analytic bulk prefix outputs matched',count,'new physical steps',0)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,required=True)
    verify(p.parse_args().data)
