"""Verify the fixed receiver experiment. Counts refer to direct, serialized rows unless labelled derived."""
from pathlib import Path
from datetime import datetime
from collections import Counter,defaultdict
import sys,re,hashlib,json,argparse
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from receipts import prior,recover,source,timeline,GRID,ORDER,digest,sha
from model import need,all_orders,projection,credit,MODES,routes,grid,path
def stamp(t):return int(datetime.fromisoformat(t.replace('Z','+00:00')).timestamp())
def events(raw,key):
    return [json.loads(line.split(key+' ',1)[1])for line in raw.decode().splitlines()if key+' 'in line]
def success(raw,case,tag,count):
    need(raw.count(b'running 1 test\n')==1 and raw.count(('test '+case+' ... '+tag+' ').encode())==1,'one selected native test')
    need(raw.count(b'\nok\n\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1710 filtered out;')==1,'passing result')
    samples=events(raw,tag)
    need(len(samples)==count,'sample count')
    return samples
def policy(p):
    reg=json.loads(p['register.json']);ref=json.loads(p['devnet.json']);gate=json.loads(p['gate-require-qualified.json'])
    need(all(ref[k]==v for k,v in reg['parameters'].items())and ref['not_mainnet']is True,'development parameters')
    need(set(reg['source_sha256'])==set(gate['source_sha256'])and len(reg['source_sha256'])==23,'registry file count')
    nulls=[v for row in reg['unknown_parameters'].values()for v in row.values()]
    need(len(nulls)==gate['unknown_parameter_count']==18 and all(v is None for v in nulls),'undetermined parameters')
    need(sorted(reg['obligations'])==gate['open_obligations']and len(reg['obligations'])==13 and all(v['status']=='open'for v in reg['obligations'].values()),'open obligations')
    need(not gate['production_activation']and not gate['execution_authority']and not gate['finalized']and gate['qualification']=='HOLD_NO_GO'and not gate['native_semantics_formally_verified'],'no qualification')
    step=credit(reg['parameters'],reg['native_semantics'])
    return step
def native(o,p,summary):
    step=policy(p)
    original=success(o['order.log'],ORDER,'PON_RECEIVER_ORDER',4)
    need(original==json.loads(p['order.json']),'four fixed receiver controls')
    rows=success(o['grid.log'],GRID,'PON_RECEIVER_GRID',60)
    ref,=events(p['twice_selected.log'],'GROWTH_PAYMENT_INCLUSIONS_V1')
    bases=ref['samples']
    need(len(bases)==6,'legacy controls')
    first=bases[0]['batch']['observations']
    genesis=first[0]['genesis'];payer=first[0]['transaction']
    need(digest(genesis)and digest(payer)and first[1]['transaction']==payer,'one payment')
    proposed=[(word,mode) for word in routes()for mode in MODES]
    ids={};edges=defaultdict(Counter);first_counts=Counter();fronts=Counter()
    defined={};moments=[];totals=Counter();generation_count=Counter();swaps=Counter()
    for observed,(word,mode)in zip(rows,proposed,strict=True):
        need(set(observed)=={'route','cold','trace','views'}and observed['route']==word and
             all(type(b)is bool for b in observed['cold'])and tuple(observed['cold'])==mode,'route and entries')
        trace,expected,steps=projection(word,step)
        first_side=expected[0][0]
        index=next(i+1 for i,v in enumerate(trace)if v[1])
        fronts[first_side,index]+=1;first_counts[first_side]+=1
        for pos,((edge,(a,b)),(side,gen),line)in enumerate(zip(path(word),trace,observed['trace'],strict=True)):
            pin,current,generation=line
            letter=word[pos];num=(a if letter=='A'else b)+1
            need(digest(pin)and digest(current)and type(generation)is int and generation==gen,'admission metadata')
            need(ids.setdefault((letter,num),pin)==pin,'one identifier per branch height')
            target=genesis if side=='G'else ids[side,8 if side=='A'else 9]
            need(current==target,'observed active tip')
            edges[mode][edge]+=1
            need(defined.setdefault(edge,line)==line,'fixed edge record')
        itinerary=[0 if first_side=='A'else 1,1,2,3,4,5]
        seconds=[]
        for n,(record,refidx,spec)in enumerate(zip(observed['views'],itinerary,expected,strict=True)):
            side,h,generation,d,w,c=spec
            master=bases[refidx]
            need(set(record)=={'batch','nonces','balances'}and record['nonces']==master['nonces']==[2]and record['balances']==master['balances']==[9998701,1000],'single-payment readbacks')
            batch=record['batch'];reference=master['batch']
            need(set(batch)=={'ancestry_checked','distinct_bodies_checked','observations'}and batch['ancestry_checked']==h and
                 batch['distinct_bodies_checked']==2 and len(batch['observations'])==2,'ancestry and bodies')
            now=batch['observations'][0]['observed_now']
            need(type(now)is int and stamp(summary['grid_started'])<=now<=stamp(summary['grid_ended']),'local clock sample')
            moments.append(now);seconds.append(now)
            for i,(obs,base)in enumerate(zip(batch['observations'],reference['observations'],strict=True)):
                member='AB'[i]==side
                role='AB'[i];inc=(2,4)[i]
                need(type(obs['active_generation'])is int and obs['active_generation']==generation and obs['observed_now']==now,'clock and generation')
                need({**base,'active_generation':generation,'observed_now':now}==obs,'complete row except two explicit coordinates')
                need(obs['transaction']==payer and obs['included_height']==inc and obs['included_block']==ids[role,inc],'ordered inclusion')
                need(obs['observed_height']==h and obs['reorged']is (not member) and obs['confirmed']is (c and member),'membership and gates')
                need(obs['finalized']is False and obs['execution_authority']is False,'no application authority')
                need(obs['required_work_delta']==f'{6*step:0128x}' and obs['depth']==(d if member else None)and
                     obs['work_delta']==(f'{w:0128x}'if member else None),'double threshold')
                if member:need((h-inc,d*step)==(d,w)and (h-inc>=6 and w>=12)==c,'selection depth')
                totals['confirmed']+=obs['confirmed'];totals['active']+=member;totals['inactive']+=not member
                totals['raw_rows']+=1
                if h in (8,9):need(ids[side,h]==obs['observed_tip'],'prefix-to-sample tip')
            generation_count[generation]+=1
        swaps['hold_later_seconds']+=seconds[3]>seconds[2]
        swaps['last_later_seconds']+=seconds[5]>seconds[4]
    need(len(ids)==len(set(ids.values()))==15 and genesis not in ids.values(),'opaque block IDs')
    need(len(defined)==127 and all(set(edges[k])==grid()for k in MODES),'transition set covered independently')
    need(first_counts==Counter(A=32,B=28)and len(fronts)==15 and set(fronts.values())=={4},'entry coverage')
    need(totals==Counter(confirmed=272,active=360,inactive=360,raw_rows=720),'forward row counts')
    return dict(native_stores=len(rows),direct_traces=sum(sum(x.values())for x in edges.values()),
        per_mode_edges=[len(edges[k])for k in MODES],unique_edges=len(defined),unique_prefix_ids=len(ids),
        activation_frontiers=len(fronts),first=dict(first_counts),forward_observed=dict(totals),
        batches=len(moments),seconds=[min(moments),max(moments)],distinct_seconds=len(set(moments)),
        observed_nondecreasing=moments==sorted(moments),generation_counts={str(k):v for k,v in generation_count.items()},
        later_clock_pairs=dict(swaps),derived_native_admissions=20*len(rows),derived_reverse_checks=2*len(moments),
        derived_reopen_reads=20*len(rows),derived_manual_recoveries=60,derived_reopens=120,derived_readbacks=6*len(rows),
        shared_operators_proved=False,controls_repeated=4,production_activation=False)
def result():
    p=prior();jobs,o=recover()
    tree=source(o,p);history=timeline(jobs,o,p)
    return dict(identity=tree,process=history,native=native(o,p,history),finite=all_orders(),production_activation=False,
        unknowns=18,open=13,actual_lifetime_bound=None)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--check',action='store_true');ap.add_argument('--extract',type=Path)
    args=ap.parse_args()
    raw=(json.dumps(result(),indent=1,sort_keys=True)+'\n').encode()
    if args.check:need(raw==(D/'verified.json').read_bytes(),'sealed result')
    if args.extract:
        args.extract.mkdir(mode=0o700,parents=True,exist_ok=False)
        for k,v in recover()[1].items():
            with (args.extract/k).open('xb')as f:f.write(v)
    sys.stdout.buffer.write(raw)
