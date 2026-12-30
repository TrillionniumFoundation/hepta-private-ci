"""Prediction has no access to the label columns or any results from other experiments."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,json,subprocess,tempfile
import guard as G
import source
import compile_guard as B
from calendar_form.contract import canonical,envelope,require
S=G.S
P=G.P
ROOT=G.ROOT
KINDS=('semeion','fashion','letters','optical','rot90','rot270','scrambled','degenerate','synthetic')
POSITIONS=('semeion_a','semeion_b','fashion','glyph_O','old_935','blank','sideways','held','reserved')


def synthetic():
    return [bytes(t) for group in S.bank(S.OPT) for t in group]


def sets(home,public):
    rows=S.features(S.OPT,home)
    perm=[0]*64
    for group in S.order(S.OPT):
        for i,j in zip(group,reversed(group),strict=True):
            perm[i]=j
    tests=[bytes(64),bytes([16]*64),bytes(16*((j+j//8)%2) for j in range(64)),
        bytes(16*(j//8==4) for j in range(64)),bytes(16*(j%8==4) for j in range(64)),
        bytes(16*(j==27) for j in range(64))]
    return dict(zip(KINDS,(source.semeion(public),source.fashion(public),source.letters(public),
        rows,[G.turn(r) for r in rows],[G.turn(G.turn(G.turn(r))) for r in rows],
        [bytes(r[i] for i in perm) for r in rows],tests,synthetic()),strict=True))


def slots(sets):
    def ranking(kind):
        rows=sets[kind]
        return sorted(range(len(rows)),key=lambda i:S.h(f'hepta.support.transfer.v1|{kind}|{i}'.encode()))
    def repeat(i):
        return [i]*258
    primary=ranking('semeion')
    prior=P.order(sets['optical'])[3]
    require(prior[256]==934 and len(set(primary[:516]))==516)
    routes=[('semeion',primary[:258]),('semeion',primary[258:516]),
        ('fashion',ranking('fashion')[:258]),('letters',repeat(14)),('optical',prior),
        ('degenerate',repeat(0)),('rot90',prior),('synthetic',repeat(1)),
        ('synthetic',repeat(191))]
    return routes


def packet(sets,slot):
    name,ids=slots(sets)[slot]
    raw=P.payload(sets[name],ids)
    if slot in (7,8):
        raw=raw[:-66]+raw[-132:-66]
    return raw


def native(binary,here,mode,k,raw):
    with tempfile.TemporaryDirectory(dir=here) as space:
        return json.loads(subprocess.check_output([binary],cwd=space,input=bytes((mode,k))+raw,timeout=2200))


def observations(rows):
    return b''.join(P.observation(row,n,False) for row in rows for n in (7,8))


def execute(binary,here,home,public,write=False):
    lock=G.lock()
    evidence=source.verify(public)
    bank=sets(home,public)
    weights=G.weights()[0]
    stage={}
    basis=None
    for name,rows in bank.items():
        chunks=[]
        for start in range(0,len(rows),2048):
            payload=observations(rows[start:start+2048])
            output=native(binary,here,1,0,payload)
            common={k:output[k] for k in ('storage','bundle','weights')}
            if basis is None:
                basis=common
            require(basis==common and output['bundle']==S.h(weights))
            require(len(output['data'])*66==len(payload))
            chunks.append(dict(inputs=S.h(payload),outputs=S.h(canonical(output))))
        stage[name]=chunks
        print(name,len(rows),S.h(canonical(chunks)),flush=True)
    def run(slot):
        raw=packet(bank,slot)
        output=native(binary,here,0,slot,raw)
        require(all(output[k]==v for k,v in basis.items()))
        record=output['data']
        require(record['slot']==slot and record['bound_pixels']==S.h(raw))
        require(record['ticks']==record['commits']==2050)
        require(record['authority']=='DENY_ALL' and record['external_actions']==0)
        print('formal',slot,S.h(canonical(record)),flush=True)
        return record
    with ThreadPoolExecutor(max_workers=2) as pool:
        # The two timing mechanisms go first to detect incompatibility before source trials.
        batches=list(pool.map(run,(7,8,0,1,2,3,4,5,6)))
    records=sorted(batches,key=lambda v:v['slot'])
    require(len({r['binding'] for r in records})==9)
    doc=envelope(external_actions=0,lock=lock,sources=evidence,checks=stage,records=records,**basis)
    G.E.prior.save('PREDICTIONS',doc,write,ROOT)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--public',type=Path,required=True)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        G.lock()
        here=Path(folder)
        B.prepare(here,args.source)
        execute(B.compile_native(here),here,args.data,args.public)
