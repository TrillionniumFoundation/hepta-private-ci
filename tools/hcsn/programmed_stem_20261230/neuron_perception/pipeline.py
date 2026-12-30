"""Materialize only raw visible pixels, then freeze all resulting estimates before scoring."""
import argparse,json,subprocess,tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import encoder as E
import paths
from calendar_form.contract import require,canonical,envelope
S=E.S
ROOT=E.ROOT


def observation(row,n,reset):
    require(len(row)==64 and max(row)<=16 and 1<=n<=8)
    require((reset and n in (1,8)) or (not reset and 2<=n<=8))
    return bytes(v if (3*(i%8)+5*(i//8))%8<n else 0 for i,v in enumerate(row))+bytes((n,int(reset)))


def order(rows):
    index=sorted(range(len(rows)),key=lambda i:S.h(f'hepta.sensor.readout.v1|optdigits|{i}'.encode()))
    require(len(set(rows))==len(rows)==1797)
    blocks=[index[i:i+258] for i in range(0,1548,258)]
    require(blocks[:3]==S.streams(S.OPT,rows)[0])
    return blocks


def prefixes(row):
    return b''.join(observation(row,n,n==1) for n in range(1,9))


def payload(rows,ids):
    data=observation(rows[ids[0]],8,True)
    data+=b''.join(prefixes(rows[i]) for i in ids[1:-1])
    data+=observation(rows[ids[-1]],1,True)
    require(len(data)==66*2050)
    return data


def call(binary,here,idx,raw):
    with tempfile.TemporaryDirectory(dir=here) as cwd:
        mode=bytes([0,idx]) if idx>=0 else bytes([1,0])
        out=json.loads(subprocess.check_output([binary],input=mode+raw,cwd=cwd,timeout=1800))
    require(out['bundle']==S.h(E.weights()[0]))
    return out


def execute(binary,here,home,write=False):
    lock=E.lock()
    rows=S.features(S.OPT,home)
    all_prefixes=b''.join(prefixes(row) for row in rows)
    approx=call(binary,here,-1,all_prefixes)
    require(len(approx['data'])==8*1797)
    digest=S.h(canonical(approx))
    print('raw neural outputs',digest,flush=True)
    def trial(pair):
        number,ids=pair
        raw=payload(rows,ids)
        item=call(binary,here,number,raw)
        require(all(item[k]==approx[k] for k in ('bundle','weights','storage')))
        record=item['data']
        require(record['bound_pixels']==S.h(raw) and record['weights']==item['weights'])
        require(record['slot']==number and record['ticks']==record['commits']==2050)
        require(record['external_actions']==0 and record['authority']=='DENY_ALL')
        print('formal',number,S.h(canonical(record)),flush=True)
        return record
    with ThreadPoolExecutor(max_workers=2) as pool:
        streams=list(pool.map(trial,enumerate(order(rows))))
    require(len({s['binding'] for s in streams})==6)
    prior=envelope(external_actions=0,lock=lock,all_inputs=S.h(all_prefixes),all_prefixes=digest,
            storage=approx['storage'],bundle=approx['bundle'],weights=approx['weights'],streams=streams)
    E.prior.save('PREDICTIONS',prior,write,ROOT)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',required=True,type=Path)
    p.add_argument('--source',required=True,type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT) as trial:
        here=Path(trial)
        E.lock()
        paths.prepare(here,args.source)
        binary=paths.compile_native(here)
        execute(binary,here,args.data)
