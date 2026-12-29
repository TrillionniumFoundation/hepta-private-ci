"""Verify the two branch commits and the matching raw Rust test projections."""
from pathlib import Path
import json,hashlib,re,sys
D=Path(__file__).resolve().parent
def need(v,n):
    if not v:raise ValueError(n)
def load(n):return json.loads((D/n).read_bytes())
def h(b):return hashlib.sha256(b).hexdigest()
def report(k,ok,ignored,filtered,tag=None):
    raw=(D/(k+'.stdout')).read_bytes()
    need(h(raw)==load('records.json')['outputs'][k]['projection_sha256'],k)
    lines=raw.decode().splitlines()
    need(lines[0].split()[:2]==['running',str(ok+ignored)],'total')
    p=f'test result: ok. {ok} passed; 0 failed; {ignored} ignored; 0 measured; {filtered} filtered out;'
    need(len([s for s in lines if s.startswith('test result: ')])==1 and any(s.startswith(p)for s in lines),'end')
    found=[l.split()[1]for l in lines if l.startswith('test ') and not l.startswith('test result: ')]
    need(len(found)==len(set(found))==ok+ignored,'roster')
    return found,([json.loads(l.split(tag)[1])for l in lines if tag in l]if tag else [])
def main():
    data=load('records.json')
    fund,archive=data['steps']
    for q in data['steps']:
        need(q['tree']==q['branch']['tree']and q['branch']['dest']==q['branch']['after'],'branch')
        need(q['exit']==0 and q['state']=='succeeded' and all(x['exit']==0 for x in q['commands']),'status')
        need(q['commands'][-1]['command'][-3:]==['--','-D','warnings'],'strict')
        for x in q['commands']:
            if x['label']in ['normal','prior','direct','archive']:
                name='rog-archive'if x['label']=='archive'else x['label']
                need(x['sha256']==data['outputs'][name]['original_sha256'],'raw output')
    need(fund['branch']['dest']==archive['branch']['parent'],'lineage')
    names,_=report('normal',12,2,1594)
    old,_=report('desktop-normal',12,1,1594)
    n1,first=report('prior',1,0,1607,'B11_RELEASE_REOPEN_V1 ')
    nx,before=report('desktop-explicit',1,0,1606,'B11_RELEASE_REOPEN_V1 ')
    n2,second=report('direct',1,0,1607,'B11_RELEASE_PROCESSES_V1 ')
    need(n1==nx and n1[0]in old and set(names)==set(old)|set(n2),'selector sets')
    checks,_=report('rog-archive',29,0,956)
    need(any(v.endswith('::reservation_reuses_only_the_current_catalog_audit')for v in checks),'new lookup test')
    need(first==before and len(first)==len(second)==3,'cross-host')
    dev=data['config']['dev'];ledger=data['config']['ledger']
    need(not dev['production_activation'] and dev['reward_maturity_blocks']==20,'not active')
    size={'32':32,'64':64,'LE64':8,'LE16':2,'u8':1}
    envelope=len(ledger['magic'])+sum(size[s.split(':')[1]]for s in ledger['envelope'] if s!='payload')
    need([x['type']for x in ledger['claim']['payload']]==['hash32','hash32','u64','proof8'],'single leaf')
    fee=ledger['claim']['base_fee_units']+dev['byte_fee_units']*(envelope+32+32+8+1)
    need(fee==432,'fee')
    pids=set();launch=set();computed=[]
    for a,b in zip(first,second):
        steps=b['steps'];launch.add(b['launcher'])
        need([z['phase']for z in steps]==['prepare','read','claim','verify'],'order')
        for i,s in enumerate(steps):
            pids.add(s['pid'])
            need(s['binding']==steps[0]['binding'],'binding')
            need(s['before']==(a['before'] if i<=2 else a['after']) and s['after']==(a['before'] if i<2 else a['after']),'transfer')
            need(s['payment']==(None if i<2 else steps[-1]['payment']),'payment')
        need(a==dict(**steps[0]['binding'],**steps[-1]['payment'],before=a['before'],reopened=a['before'],after=a['after'],cold=a['after']),'same projection')
        x,y=a['before'],a['after']
        need(x['height']==a['maturity']==76 and y['height']==77 and x['nonce']+1==y['nonce'],'one block')
        need(y['generation']==x['generation']+1 and x['tip']!=y['tip'] and x['root']!=y['root'],'state')
        need(x['claims']=={}and y['claims']=={a['subject']:10000}and x['remaining']==10000 and y['remaining']==0,'one claim')
        need(a['reward_credit']==dev['block_subsidy_units']==1000 and a['credit']==a['gross']==10000 and a['fee']==fee,'fee inputs')
        net=y['balance']-x['balance']
        need(net==10000+1000-fee,'balance')
        computed.append([a['backend'],x['balance'],y['balance'],net])
    need(len(set(r[0]for r in computed))==3 and len(pids)==12 and len(launch)==1 and not launch&pids,'independent processes')
    print(json.dumps(dict(funding=fund['branch']['dest'],default=12,opt_in=2,cross_host=3,distinct_children=12,
            rows=computed,archive=archive['branch']['dest'],archive_passed=len(checks),production=False,external_payments=False),indent=2,sort_keys=True))
if __name__=='__main__':main()
