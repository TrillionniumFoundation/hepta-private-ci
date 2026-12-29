"""Optional binding to the archived execution logs. No host access."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('offline129',ROOT/'verify.py')
v=importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
need=v.need
REVIEW={
    's119review98':['d00c48b13c296983eb9b7e5e14c5bb7df07e3178',v.TREE['base']],
    's125review':['7ddee17b1ffffa4929accabb91d793427270acae','baebd543ff3ed42ee12b91abb465e9f3650b064e'],
    's126review':[v.COMMIT,v.TREE['combined']]}
BUILD={'base':'s120cap','time':'s120time','small1':'s122small1','small2':'s125small2',
       'combined':'s126combined','trace1':'s124trace1','trace2':'s129trace2'}
PAIRS={'paired':'s124pairs','paired129':'s129pairs'}


def origin(host,logs,source):
    d,seal=v.unpack(host)
    out=v.audit(d)
    f=d['files']
    receipts={}
    suffix='0' if host=='rog' else '1'
    def logged(tag,provider=host):
        raw=(logs/(provider+'-'+tag+'-succeeded.json')).read_bytes()
        item=v.load(raw)
        need((item['host'],item['tag'],item['state'],item['exit'])==(provider,tag,'succeeded',0),'wrapper receipt '+tag)
        receipts[tag]=v.sha(raw)
        if tag==seal['source_tag']:
            need(item['job_id']==seal['job_id'],'collector job')
        return item['output']
    for name,(commit,tree) in REVIEW.items():
        body=logged(name,'desktop')
        need(body.splitlines().count('verified '+commit+' '+tree)==1,'commit receipt')
        if name=='s126review':
            edited=dict(re.findall(r'^(trillionnium/\S+) ([a-f0-9]{40})$',body,re.M))
            need(len(edited)==5,'changed sources')
    collect=logged(seal['source_tag'])
    need('tree '+d['tree']+' 5694 36222' in collect and
         'sealed {raw_bytes} {raw_sha256} {size} {sha256} '.format(**seal)+
         str(len(f))+' '+str(len(d['bins'])) in collect,'seal record')
    calls={}
    attempts={}
    ready={}
    for kind,binrec in d['bins'].items():
        body=logged(BUILD[kind]+suffix)
        expected='ready '+kind+' {name} {sha256} {roster} {count}'.format(**binrec)
        need(body.splitlines().count(expected)==1,'instrument identity '+kind)
        left,right=body.split(expected)
        tid='tree '+v.TREE[kind]+' 5694 36222'
        need(tid in left and tid in right,'before and after '+kind)
        ready[kind]=dict(tree=v.TREE[kind],binary=binrec['sha256'],roster=binrec['roster'])
        if kind=='combined':
            need('tree '+REVIEW['s125review'][1]+' 5694 36222' in left,
                 'combined independent prior')
            changed=re.findall(r'^edit (\S+) ([0-9a-f]{40}) ([0-9a-f]{64})$',body,re.M)
            observed={k:b for k,b,digest in changed}
            need(len(changed)==5,'exact edits')
            source_pins={}
            for name,blob,digest in changed:
                rel=Path(name)
                need(not rel.is_absolute() and '..' not in rel.parts,'source path')
                raw=(source/rel).read_bytes()
                need(v.sha(raw)==digest and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==blob,'source blob')
                source_pins[name]=digest
                if name.endswith('/shard_plan_capacity.rs'):
                    src=raw.decode()
                    literal=re.search(r'128 => \(\s+1_440_802,\s+\[([^]]+)\]',src)
                    need(literal and ''.join(re.findall(r'0x(..)',literal[1]))==v.PIN,'CRP1 pin in source')
            need(observed==edited,'reviewed edits')
        for k,rc,n,digest in re.findall(r'^([\w-]+) (\d+) (\d+) ([a-f0-9]{64}) ',body,re.M):
            need(k+'.log' not in calls,'duplicate prep')
            calls[k+'.log']=[int(rc),int(n),digest]
        for k,rc,digest in re.findall(r'^run (\S+) (\d+) ([a-f0-9]{64}) ',body,re.M):
            need(k not in attempts and out['attempts'][k]['bin']==kind,'duplicate run or wrong binary')
            attempts[k]=[int(rc),digest]
    for key in (['paired','paired129'] if host=='rog' else ['paired129']):
        body=logged(PAIRS[key]+suffix)
        need('paired '+f[key+'-plan.json'] in body,'paired plan')
        order=[]
        for k,rc,digest in re.findall(r'^run (\S+) (\d+) ([a-f0-9]{64}) ',body,re.M):
            need(k not in attempts and k.startswith(key+'-'),'paired log')
            attempts[k]=[int(rc),digest]
            order.append([k[-1],int(rc)])
        need('series '+str(order)+' ' in body and ''.join(x[0] for x in order)==v.SEQUENCE[host],'pair series')
    cold=logged('s126cold'+suffix)
    coldpin=v.sha(f['reopen126/steps.jsonl'].encode())
    need('done '+coldpin in cold,'readback steps digest')
    for row in out['reopen126']:
        marker='actual {tag} {case} {rc} {after} '.format(**row)
        need(marker in cold,'cold result')
    result=dict(host=host,review=REVIEW,preflight_receipts=receipts,sources=edited,ready_source_sha256=source_pins,
                wrapper_preparations=calls,worker_statuses=attempts,ready=ready,steps_sha256=coldpin,
                transfer_sha256=seal['sha256'],file_count=len(f),collection_tag=seal['source_tag'])
    need(calls=={r['log']:[r['rc'],r['size'],r['sha256']] for r in v.table(f['calls.jsonl'])},'calls')
    need(attempts=={r['label']:[r['rc'],r['output_sha256']] for r in v.table(f['attempts.jsonl'])},'statuses')
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('host',choices=['rog','desktop'])
    ap.add_argument('--logs',type=Path,default=ROOT.parent/'logs')
    ap.add_argument('--source',type=Path,default=ROOT.parent/'capacity120/ready')
    a=ap.parse_args()
    print(json.dumps(origin(a.host,a.logs,a.source),indent=2,sort_keys=True))
