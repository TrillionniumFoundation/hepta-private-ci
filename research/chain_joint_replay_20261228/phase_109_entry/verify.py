"""Replay the fixed local-development CLI captures. Always verify bytes and exact arguments."""
from pathlib import Path
import json, hashlib, argparse, sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import clock_math
def need(v,s):
    if not v:raise ValueError(s)
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return dict(sha256=sha(b),bytes=len(b),blob=hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest())
def read(p):return json.loads(p.read_bytes())
def data(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
C='878b8f9bbdd03b642ff9745283126232fa83210e'
TC='e8c27b7b1dc739044b3caece4ee346994e826513'
OTHER='462ddedf6eb777970deb30fafd17c36f751a774f'
CLI='fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9'
Q='config/pon/joint-consensus-qualification-v1.json'
NODE='trillionnium/crates/trnm-pon-node/src/'
ROOT_PINS={
    'source.json':'e6848d0ecfe6b99dac224bb4ad3c923d2f07d09d7f60745e8759d1fb24eb2281',
    'records.jsonl':'81cf752831389274f3e8f0c7e5260423d0272fd65ee6af3cc8c13292c2609f40',
    'compare.json':'984d02d3d48f85774c25e831a5529feed5631a231aa654efcd534956a40edb65',
    'growth/records.jsonl':'46ad2dad791c7e87869e45e54a5dfd906406373cb830bf8af17a8d72c7ba33ca'}
def inputs(a,g,fixed):
    if fixed:
        for k,d in ROOT_PINS.items():need(sha((D/k).read_bytes())==d,'record '+k)
    s=read(a/'source.json');t=read(g/'compare.json')
    q=read(a/'register.json');other=read(g/'other-register.json')
    need(t['tree']==s['tree']==TC and t['commit']==s['commit']==C and t['other_staged_only']==OTHER,'source identities')
    need(t['binary']==s['binary']['sha256']==CLI and s['binary']['size']==44_897_912,'historical CLI')
    need(t['preflight']==s['preflight_sha256'] and s['preflight']['packages']==26 and s['preflight']['result']=='PASS','preflight')
    for name,x in [('collect.py',s),('growth.py',t)]:need(sha((D/name).read_bytes())==x['collector'],'collector '+name)
    need(all(v==t['files'][k]['source']for k,v in s['files'].items()),'capture source overlap')
    changed=sorted(k for k,v in t['files'].items() if v['source']!=v['other'])
    need(changed==sorted([Q,NODE+'store/growth.rs',NODE+'store/growth/confirmation.rs']),'comparison scope')
    for reg,p,column in [(q,a/'register.json','source'),(other,g/'other-register.json','other')]:
        need(blob(p.read_bytes())==t['files'][Q][column],'source register')
        need(len(reg['source_sha256'])==23 and reg['source_sha256']=={k:v[column]['sha256']for k,v in t['files'].items()if v['registered']},'registered source digests')
        missing=[v for group in reg['unknown_parameters'].values()for v in group.values()]
        need(len(missing)==18 and all(v is None for v in missing),'unestimated parameters')
        need(len(reg['obligations'])==13 and all(z['status']=='open'for z in reg['obligations'].values()),'pending obligations')
        need(reg['qualification']=='HOLD_NO_GO' and reg['production_activation'] is False,'qualification')
    need(q['unknown_parameters']==other['unknown_parameters'] and q['obligations']==other['obligations'],'same unresolved definitions')
    dev=read(a/'devnet.json')
    need(blob((a/'devnet.json').read_bytes())==s['files']['config/pon/devnet-v1.json'],'devnet parameters')
    for k,v in [('future_skew_seconds',120),('confirmation_depth',6),('confirmation_work_multiplier',6)]:
        need(dev[k]==q['parameters'][k]==v,'fixture limit '+k)
    return s,dev,dict(source=C,tree=TC,cli=CLI,other_tree_not_run=OTHER,registered_per_tree=23,
        changed_registered=[k for k in changed if k!=Q],callers_equal=[NODE+k for k in ('main.rs','ingress.rs','growth_cli.rs')],
        unknown=18,open=13,production_activation=False,qualification=q['qualification'])
def checked(rows,i,argv,p,inp=b''):
    r=rows[i-1];b=p.read_bytes()
    need(r['i']==i and r['argv']==argv and r['exit']==0 and r['pid']>0,'process '+str(i))
    need(r['stdin']==sha(inp) and r['stderr']==sha(b'') and r['stdout']==sha(b),'native bytes '+str(i))
    return json.loads(b)
def records(path,n):
    rows=[json.loads(v)for v in path.read_bytes().splitlines()]
    need(len(rows)==n and len({r['pid']for r in rows})==n,'separate invocations')
    return rows
def ordinary(a,source,limits):
    origin=(a/'corpus/native.json').read_bytes()
    need(blob(origin)==source['archive_record'] and sha(origin)=='8b7f9e6d8cd8f50275ca3f0f6f7d43c87b46847df878b36de37664525d40a728','archive')
    z=json.loads(origin);ref=z['confirmations'][0]
    need(ref==source['confirmation'] and ref['confirmed'] is True and ref['observed_now']==100 and len(ref)==18,'archive confirmation')
    need(z['starting_source_commit']==source['archived_start'],'historical provenance')
    q=dict(transaction=ref['transaction'],block=ref['included_block'])
    need(read(a/'queries.json')==[q],'batch query')
    tips=[ref['genesis']];packets=[b'']
    for h,art in enumerate(z['packet_artifacts'][:7],1):
        b=(a/f'corpus/h{h}.pnp1').read_bytes()
        loc=source['packets'][h-1]
        le=lambda x,n:int.from_bytes(b[x:x+n],'little')
        need(all(blob(b)[k]==loc[k]for k in blob(b))and all(art[k]==loc[k]for k in ('bytes','sha256','id','path')),'stored packet')
        need(b[:4]==b'PNH1' and b[6:38].hex()==ref['network'] and b[38:70].hex()==ref['parameters'],'namespace')
        need(le(102,8)==loc['height']==h and le(110,8)==loc['timestamp']==1+10*h and b[70:102].hex()==loc['parent']==tips[-1],'parent edge')
        need(le(318,2)==int(h==1) and len(b)==49508+(201 if h==1 else 0),'retained wire sizes')
        tips.append(art['id']);packets.append(b)
    need(tips[-1]==ref['observed_tip'] and tips[1]==ref['included_block'],'historical endpoints')
    rows=records(a/'records.jsonl',52)
    checks={};finals={};sequences=[];wall={};batch=[];i=0
    for backend in ('legacy-v2','authenticated-v1'):
        seq=[];st=[];finals[backend]=[]
        def call(action,h,explicit=False):
            nonlocal i
            i+=1
            argv=[action,'--development','--store',backend,'--workers','1','--genesis-time','1','--state-backend',backend]
            if action=='submit':argv+=['--packet-stdin']
            if action=='confirm':argv+=['--block',q['block'],'--transaction',q['transaction']]
            if action=='confirm-batch':argv+=['--queries','queries.json']
            if explicit:argv+=['--logical-now','100']
            j=checked(rows,i,argv,a/f'raw/{i:02}.out',packets[h]if action=='submit'else b'')
            need(rows[i-1]['height']==h and j['production_activation']is False and j['clock_scope']==('logical-test'if explicit else 'local-wall'),'scope')
            v=j['result']
            if action in ('status','recover','submit'):
                if action=='submit':
                    need(v['block']==tips[h],'selected block')
                    v=v['state']
                need(v['tip']==tips[h] and v['height']==v['generation']==v['events']==h and v['stored_blocks']==h+1,'tip/generation')
                need(all(v[k]==ref[k]for k in ('network','parameters','genesis'))and v['production_activation']is False,'store')
                if len(st)==h:st.append(v)
                else:need(st[h]==v,'reopen state')
                seq.append(v)
                return
            if action=='confirm-batch':
                need(v['ancestry_checked']==h and v['distinct_bodies_checked']==len(v['observations'])==1,'batch reads')
                batch.append(h)
                v=v['observations'][0]
            if explicit:need(v['observed_now']==ref['observed_now'],'explicit seconds')
            else:wall[i]=v['observed_now']
            d=h-1
            present=int(st[h]['chainwork_hex'],16)-int(st[1]['chainwork_hex'],16)
            req=(int(st[1]['chainwork_hex'],16)-int(st[0]['chainwork_hex'],16))*limits['confirmation_work_multiplier']
            ok=d>=limits['confirmation_depth'] and present>=req
            need(v['active_generation']==v['observed_height']==h and v['observed_tip']==tips[h] and v['depth']==d,'observation head')
            need(int(v['work_delta'],16)==present and int(v['required_work_delta'],16)==req and v['confirmed'] is ok,'thresholds')
            need(v['execution_authority'] is v['finalized'] is v['reorged'] is False,'no authority')
            need(1+10*h<=v['observed_now']+limits['future_skew_seconds'],'retained time')
            normalized=dict(v,observed_now=100)
            if h==7:
                need(normalized==ref,'same retained confirmation')
                if not explicit:finals[backend].append(v['observed_now'])
            need(normalized==checks.setdefault(h,normalized),'repeated observation')
            seq.append(normalized)
        call('status',0)
        for h in range(1,8):
            call('submit',h)
            if h in (1,6,7):
                for action,explicit in [('confirm',True),('confirm-batch',True),('confirm-batch',False),('confirm',False)]:
                    call(action,h,explicit)
        call('recover',7)
        for action,explicit in [('confirm',False),('confirm-batch',False),('confirm-batch',True),('confirm',True)]:
            call(action,7,explicit)
        call('status',7)
        latest=finals[backend]
        need(len(latest)==4 and min(latest[2:])>max(latest[:2]),'later wall sample')
        sequences.append(seq)
    need(i==52 and len(wall)==16 and len(batch)==16 and sequences[0]==sequences[1],'backend projection')
    summary=clock_math.account(rows,wall)
    return dict(invocations=i,distinct_chain_packets=7,development_stores=2,default_submits=14,
                queries=32,explicit=16,default=16,one_query_batches=len(batch),batch_ancestry_checked_sum=sum(batch),
                restored_state_equal=True,confirmed_utc_s=finals,projection_without_clock_fields=17,
                thresholds=[[h,checks[h]['depth'],int(checks[h]['work_delta'],16),int(checks[h]['required_work_delta'],16),checks[h]['confirmed']]for h in sorted(checks)],
                archived_starting_commit=z['starting_source_commit'],logic_seconds=ref['observed_now'],timing=summary)
def growth(g):
    d=g/'growth'
    for f,h in [('context.stdout.json','c90f8ef5b23b4e3000d346d8b4cf85015253efb607c973acd0c04909dfd3e80f'),
                ('gate-readback.json','9bb3910620f18a954c652ad78be0b4213c04fc970a190cd6df585f120e053ec7'),
                ('candidate.pnp2','a98b792fd1b87d8227149c70e6ca7a87eba27b9e5f2bbd014098a5aaf3e4d22c')]:need(sha((d/f).read_bytes())==h,'PGH2 '+f)
    ctx=read(d/'context.stdout.json');ref=read(d/'gate-readback.json')['attempts'][0]
    need(ref['id']=='valid' and ref['status']=='accepted' and not ctx['production_activation'],'positive packet')
    block=ref['block_hex'];b=(d/'candidate.pnp2').read_bytes()
    need(b[:12]==b'PNP2PGH2PNH1'and len(b)==50010 and b[78:110].hex()==ctx['genesis_hex'] and int.from_bytes(b[118:126],'little')==ctx['logical_now'],'PGH2 input')
    rows=records(d/'records.jsonl',12);i=0;streams=[]
    for mode in ('wall','logical'):
        results=[];stdout=[]
        for action in ('status','submit','packet-status','recover','export','status'):
            i+=1
            args=['growth-'+action,'--development','--store',mode,'--growth-namespace',ctx['namespace'],'--genesis-time',str(ctx['genesis_time'])]
            supplied=action in ('submit','packet-status')
            if supplied:args+=['--packet-stdin']
            if mode=='logical'and action=='submit':args+=['--logical-now',str(ctx['logical_now'])]
            if action=='export':args+=['--block',block,'--output',mode+'.out']
            j=checked(rows,i,args,d/f'{i:02}.out',b if supplied else b'')
            need(set(j)=={'profile','result'} and j['profile']=='permanent-account-growth-native-v2','PGH2 development contract')
            v=j['result']
            need('observed_now'not in v,'no returned second')
            results.append(v);stdout.append(rows[i-1]['stdout'])
        genesis,submitted,stored,recovered,exported,last=results
        need(genesis['generation']==genesis['height']==0 and genesis['block']==ctx['genesis_hex'],'PGH2 genesis')
        need(submitted['admitted']is True and submitted['block']==submitted['active']==block,'PGH2 selection')
        need(submitted['state']==recovered==last and last['block']==block and last['generation']==last['height']==1,'PGH2 recovery')
        need(all(last[k]==ctx[k+'_hex']for k in ('network','parameters','genesis')),'PGH2 profile')
        need(stored['stored_exact'] is stored['active_chain_member']is True and stored['active_depth']==0 and stored['active_tip']==block,'exact stored')
        need(all(stored[k]is False for k in ('production_activation','confirmation_authority','finality_authority','execution_authority')),'status scope')
        need(exported['block']==block and exported['packet_bytes']==len(b) and (d/f'{mode}.pnp2').read_bytes()==b,'reopened export')
        streams.append(stdout)
    need(streams[0]==streams[1],'exact JSON bytes by process role')
    return dict(invocations=12,development_stores=2,selector_pairs_with_same_bytes=6,distinct_chain_packets=1,
                exported_each_bytes=len(b),block=block,state_root=last['state_root'],logic_seconds=ctx['logical_now'],
                explicit_submits=1,default_submits=1,reported_activation_time=None,confirmation_calls=0,timing=clock_math.account(rows,{}))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',type=Path)
    p.add_argument('--fresh',type=Path,nargs=2,metavar=('ORDINARY','GROWTH'))
    args=p.parse_args()
    a,g=args.fresh or (D,D)
    src,limits,index=inputs(a,g,not args.fresh)
    out=data(dict(schema='native-two-profile-local-clock-v1',sources=index,ordinary=ordinary(a,src,limits),growth=growth(g)))
    if args.check:need(args.check.read_bytes()==out,'output bytes');print('OK',sha(out))
    else:sys.stdout.buffer.write(out)
