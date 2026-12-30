"""Offline Android 14 consumer of a 72-element turn-policy array. Authorization is a separate command."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
BASE_PIN='23df0bc223a70d5975693ea543017fc4fa43338082988daaad56885891dc69eb'
SLOTS=range(72)
FIELDS={'intent','time','reply','correct','commit'}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def pinned(path,pin):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=4194304,'input file')
    raw=path.read_bytes()
    require(sha256(raw).hexdigest()==pin,'input digest')
    return raw


def baseline():
    rows=pinned(HERE/'mobile_alarm.sha256',BASE_PIN).decode('ascii').splitlines()
    require(len(rows)==11,'base inventory')
    for row in rows:
        pin,name=row.split('  ')
        require(Path(name).name==name,'base path')
        pinned(HERE/name,pin)


def decode(raw):
    def unique(entries):
        d=dict(entries)
        require(len(d)==len(entries),'duplicate field')
        return d
    def forbidden(x):
        raise ValueError('noninteger or nonfinite')
    return json.loads(raw.decode('utf-8'),object_pairs_hook=unique,parse_float=forbidden,parse_constant=forbidden)


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)


def shape(v,fields):
    return type(v) is dict and set(v)==fields


def confirm(clock):
    require(type(clock) is str and re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',clock),'permit time')
    return dict(intent='set',time=clock,reply='accept',correct=False,commit=True)


def identifier(i):
    return 'S%02d'%i


def authorize(reference,ref_pin):
    # No prediction argument. Never pass dialogue text to Android or retain it here.
    raw=pinned(reference,ref_pin)
    lines=raw.splitlines()
    require(len(lines)==72,'reference count')
    selected=[]
    for i,line in enumerate(lines):
        r=decode(line)
        require(shape(r,{'history','utterance','expected'}),'reference row')
        x=r['expected']
        require(shape(x,FIELDS) and type(x['commit']) is bool,'reference label')
        if x['commit']:
            require(canonical(x)==canonical(confirm(x['time'])),'inconsistent positive')
            selected.append(dict(tx=identifier(i),epoch=1,scope='confirm_set',time=x['time'],start=0,stop=2))
    require(len(selected)==12,'expected 12 approvals')
    return dict(schema='alarm.permits.72.v1',reference=ref_pin,permits=selected)


def load_plan(raw):
    plan=decode(raw)
    require(shape(plan,{'schema','reference','permits'}) and plan['schema']=='alarm.permits.72.v1'
            and re.fullmatch('[0-9a-f]{64}',plan['reference']),'permit header')
    items=plan['permits']
    require(type(items) is list and len(items)==12,'permit count')
    table={}
    for obj in items:
        require(shape(obj,{'tx','epoch','scope','time','start','stop'}) and
                type(obj['tx']) is str and re.fullmatch('S[0-9]{2}',obj['tx']),'permit shape')
        i=int(obj['tx'][1:])
        confirm(obj['time'])
        expected=dict(tx=identifier(i),epoch=1,scope='confirm_set',time=obj['time'],start=0,stop=2)
        require(i in SLOTS and i not in table and canonical(obj)==canonical(expected),'permit fields')
        table[i]=obj
    require(list(table)==sorted(table),'permit order')
    return table


def encode_rows(raw):
    arr=decode(raw)
    require(type(arr) is list and len(arr)==72,'policy count')
    # Never merge a supplied tx/epoch. Nonconforming objects become invalid wire lines.
    return [canonical(dict(x,tx=identifier(i),epoch=1)) if shape(x,FIELDS) else ''
            for i,x in enumerate(arr)]


def apply(deps_dir,plan,plan_pin,policy,policy_pin):
    from mobile_alarm_runtime import offline,deps,compile_ui
    offline()
    from mobile_alarm import Fixture
    permits=load_plan(pinned(plan,plan_pin))
    rows=encode_rows(pinned(policy,policy_pin))
    cp=deps(deps_dir)
    views=[]
    ids={}
    steps=[]
    def view(x):
        token=canonical(x)
        if token not in ids:
            ids[token]=len(views)
            views.append(x)
        return ids[token]
    def step(phase,i,**event):
        record=app.step(event,rows)
        effects=[[x['op'],x['tx'],x['epoch'],x['minute'],x['clock'],view(x['during']),view(x['reopened'])]
                 for x in record['effects']]
        steps.append([phase,i,record['status'],record['jvm'],record['tick'],view(record['read']),effects])
    with TemporaryDirectory(prefix='mobile-alarm-') as path:
        root=Path(path)
        compile_ui(root,cp)
        app=Fixture(root,deps_dir,cp)
        try:
            app.launch()
            for i,p in permits.items():
                step('grant',i,op='grant',permit=p)
            for i in SLOTS:
                step('first',i,op='present',line=i)
                step('repeat',i,op='present',line=i)
            step('restart',None,op='restart')
            step('advance',None,op='advance',tick=1)
            for i in SLOTS:
                step('recover',i,op='restore',tx=identifier(i),epoch=1)
            for i in SLOTS:
                step('withdraw',i,op='withdraw',tx=identifier(i),epoch=1)
            require(not app.loaded and not app.gate.active and not app.gate.permits,'outstanding entries')
            step('restart',None,op='restart')
            for i in SLOTS:
                step('retry',i,op='present',line=i)
                step('recover_closed',i,op='restore',tx=identifier(i),epoch=1)
            step('advance',None,op='advance',tick=2)
            step('final',None,op='reopen')
            require(not app.loaded and not app.gate.active and not app.gate.permits,'nonempty exit')
        finally:
            app.finish()
    return dict(schema='alarm.bridge.72.v1',engine='Robolectric-API34',delivery=False,device=False,
                plan=plan_pin,policy=policy_pin,steps=steps,views=views,jvms=app.profiles)


def main():
    os.umask(0o077)
    baseline()
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    p=sub.add_parser('authorize')
    p.add_argument('reference',type=Path)
    p.add_argument('ref_pin')
    p=sub.add_parser('apply')
    p.add_argument('deps_dir',type=Path)
    for key in ('plan','policy'):
        p.add_argument(key,type=Path)
        p.add_argument(key+'_pin')
    kwargs=vars(parser.parse_args())
    f=authorize if kwargs.pop('action')=='authorize' else apply
    print(canonical(f(**kwargs)))


if __name__=='__main__':
    main()
