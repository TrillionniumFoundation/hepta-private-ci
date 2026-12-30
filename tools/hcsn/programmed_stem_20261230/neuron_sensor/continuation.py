"""Post hoc extension. Same observer, next three nonoverlapping streams per source."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,json,tempfile
import reader as H
import sensor as S
from calendar_form.contract import require,canonical,envelope


def seal(write=False):
    root=S.ROOT
    return H.save('CONTINUATION_LOCK',envelope(host=H.lock(),external_actions=0,
        design='after aggregate scoring; next three disjoint blocks per source; same runtime gates',
        primary=S.h((root/'RESULTS.json').read_bytes()),
        program=S.h(Path(__file__).read_bytes())),write)


def compile_distinct(here,source):
    # New test identities. This string is the only adapter difference.
    H.B.prepare(here,source)
    binary=H.B.compile_native(here)
    tree=here/'compiled'
    code=tree/'src/sensor.rs'
    src=code.read_bytes()
    name=b'offline.sensor.v1.'
    require(src==(S.ROOT/'sensor.rs').read_bytes() and src.count(name)==1)
    code.write_bytes(src.replace(name,b'offline.continue.v1.'))
    H.B.builder(here).cargo(tree,'build','--locked','--quiet')
    return binary


def plan(source,home):
    rows=S.features(source,home)
    primary,unique=S.streams(source,rows)
    require(unique==len(rows))
    order=sorted(range(len(rows)),key=lambda i:S.h(f'hepta.sensor.readout.v1|{source}|{i}'.encode()))
    require(order[:774]==sum(primary,[]) and len(order)>=1548)
    blocks=[order[i:i+258] for i in range(774,1548,258)]
    require(len({rows[i] for i in order[:1548]})==1548)
    material=[]
    for ids in blocks:
        codes=[S.observe(source,rows[i]) for i in ids]
        stream=[codes[0][-1]]+sum(codes[1:-1],[])+[codes[-1][0]]
        require(len(stream)==2050)
        material.append((ids,stream,S.token(stream)))
    return rows,material


def run(home,here,source,write=False):
    lock=seal()
    binary=compile_distinct(here,source)
    packages=[]
    for number,kind in enumerate(S.SOURCES):
        _,plans=plan(kind,home)
        for j,(_,_,raw) in enumerate(plans):
            packages.append((number,j,raw))
    def trial(params):
        n,j,raw=params
        event=H.call(binary,here,0,n,j,raw)
        require(event['raw_codes']==S.h(raw) and event['slot']==j and event['source']==n)
        require(event['ticks']==event['commits']==2050)
        print('complete',n,j,S.h(canonical(event)),flush=True)
        return event
    with ThreadPoolExecutor(max_workers=2) as pool:
        streams=list(pool.map(trial,packages))
    H.save('CONTINUATION',envelope(lock=lock,streams=streams,external_actions=0),write)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--source',type=Path,required=True)
    args=p.parse_args()
    with tempfile.TemporaryDirectory(dir=S.ROOT) as folder:
        run(args.data,Path(folder),args.source)
