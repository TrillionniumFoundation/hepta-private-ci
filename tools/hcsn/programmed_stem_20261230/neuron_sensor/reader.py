"""Freeze feature-only protocol and collect all locked logits before scoring."""
from pathlib import Path
import json,subprocess,tempfile,os
import build as B
import sensor as S
from calendar_form.contract import canonical,require,envelope

ROOT=S.ROOT
NAMES=('PROTOCOL_ZH.md','sensor.py','sensor.rs','build.py','reader.py')
UPSTREAM='31485195b2cf78871f23cb8d3e667125c36ab6a487f8e3389267eb058a48eb5f'


def save(name,data,write=False,root=ROOT):
    raw=canonical(data)+b'\n'
    dest=root/(name+'.json')
    if write and not dest.exists():
        with dest.open('xb') as f:
            f.write(raw)
    require(dest.read_bytes()==raw)
    print(name,S.h(raw),len(raw),flush=True)
    return S.h(raw)


def lock(write=False):
    raw=(B.ROOT/'LOCK.json').read_bytes()
    require(S.h(raw)==UPSTREAM)
    for name,sha in json.loads(raw)['files'].items():
        require(S.h((B.ROOT/name).read_bytes())==sha)
    prior=json.loads((B.TASK/'LOCK.json').read_bytes())
    require(S.h((B.TASK/'LOCK.json').read_bytes())==json.loads(raw)['parent']['LOCK'])
    for name,sha in prior['files'].items():
        require(S.h((B.TASK/name).read_bytes())==sha)
    B.C.prior()
    return save('LOCK',envelope(scope='seen-public-test.transfer.v1',external_actions=0,
                inputs=S.SOURCES,strokes=S.STROKE_SHA,readout=UPSTREAM,
                files={name:S.h((ROOT/name).read_bytes()) for name in NAMES},
                banks={source:S.bank_digest(source) for source in S.SOURCES}),write)


def call(binary,folder,mode,modality,stream,payload):
    with tempfile.TemporaryDirectory(dir=folder) as cwd:
        data=bytes([mode,modality,stream])+payload
        return json.loads(subprocess.check_output([binary],cwd=cwd,input=data,timeout=1500))


def collect(binary,folder,home):
    digest=lock()
    for number,source in enumerate(S.SOURCES):
        rows=S.features(source,home)
        print('classifying prefixes',source,len(rows),flush=True)
        all_codes=[S.observe(source,row) for row in rows]
        buf=b''.join(S.token(group) for group in all_codes)
        panel=call(binary,folder,1,number,0,buf)
        require(len(panel)==len(rows) and all(len(row)==8 for row in panel))
        packets,indexes,unique=S.split(source,rows,all_codes)
        batch=dict(source=source,sensor=number,sha=S.h(buf),outputs=panel,
                   unique=unique,order=S.h(canonical(indexes)),lock=digest)
        save(source+'_bulk',batch,True,folder)
        for j,packet in enumerate(packets):
            dst=folder/f'{source}_{j}.json'
            if dst.is_file():
                # Resume only an exact previously committed output of this run.
                item=json.loads(dst.read_bytes())
                require(item['lock']==digest and item['source']==number and item['slot']==j
                        and item['raw_codes']==S.h(packet) and item['commits']==2050)
            else:
                print('running',source,j,flush=True)
                item=call(binary,folder,0,number,j,packet)
                require(item['source']==number and item['slot']==j and item['raw_codes']==S.h(packet))
                save(f'{source}_{j}',dict(item,lock=digest),True,folder)
    receipt=envelope(lock=digest,external_actions=0,
        files={p.name:S.h(p.read_bytes()) for p in folder.glob('*_*.json') if p.name.startswith(tuple(S.SOURCES))})
    require(len(receipt['files'])==8)
    save('PREDICTIONS',receipt,True,folder)
    return receipt
