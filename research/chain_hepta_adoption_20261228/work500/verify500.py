"""Reconstruct P497 accounting and optimize on the recorded five per-piece lengths.
Only a single Base64-compressed JSON input is needed. No model or remote calls.
"""
import base64
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import runpy
import struct
import zlib

P=Path(__file__).resolve().parent
x=runpy.run_path(str(P/'choice500.py'))
require=x['require'];account=x['account'];choose=x['choose']
PINS=dict(receipt='b6674e87cb4eac0f459adcbf915c6b9a8a26177fc38c81094bdf0d832e85fb7b',
          codec='50ed701d87fced66b15afdf7ddd343bd7d174465d7a17fc9c4c82adfc7b4e9dc',
          program='76533f33d79ab0e71e8eb2b444ffe75220d4a8f1e32f3ed5bebd67f83a90d0a0',
          base='3f08c678fb8f0ef7380418f8dd1359d5feea292bf750fcd44c3607c25a98ced2')
def sha(b):return sha256(b).hexdigest()
def rat(q):return q.numerator if q.denominator==1 else str(q)
def compact(b):return json.dumps(b,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def evidence():
    f=next(folder/'delta497.b64' for folder in (P.parent/'work497',P.parent/'recap497',P)
           if (folder/'delta497.b64').exists())
    b=f.read_bytes()
    require(sha(b)==PINS['receipt'],'frozen receipt')
    r=json.loads(zlib.decompress(base64.b64decode(b,validate=True)))
    require(all(r[k]==PINS[k] for k in ('codec','base','program')) and r['complete'] and r['same_trajectory']
            and r['same_selected'] and r['removed'] and r['phase']==7,'trial')
    sizes=r['trial']['lengths']
    pieces=x['parse'](sizes)
    require([i.raw for i in pieces]==[4096]*24+[2048] and all(0<i.saving<i.miss for i in pieces),'geometry')
    a,bv=r['versions']
    for v in (a,bv):
        encoded=compact(v['manifest'])
        require(sha(encoded)==v['pin'] and len(encoded)==v['bytes'] and len(v['manifest']['chunks'])==25,'manifest')
    require(bv['manifest']['previous']==a['pin'] and len(set(a['manifest']['chunks']+bv['manifest']['chunks']))==50,'identity')
    side=bytes.fromhex(r['trial']['side_hex'])
    require(len(side)==943 and side[:4]==b'D497' and side[4:36].hex()==a['manifest']['tensor_sha'] and
            side[36:68].hex()==bv['manifest']['tensor_sha'],'D497')
    listing=list(struct.iter_unpack('>BH32s',side[68:]))
    require([(k,n) for k,n,h in listing]==[(p.d_id,p.d) for p in pieces],'winner')
    require([t['version'] for t in r['reads']]==[1,2,1] and [t['loaded'] for t in r['reads']]==
            [a['manifest']['tensor_sha'],bv['manifest']['tensor_sha'],a['manifest']['tensor_sha']],'owner')
    sockets=r['stores']
    require(len(sockets)==3 and [s['role'] for s in sockets]==[0,1,2],'roles')
    raw=sum(i.raw for i in pieces);delta=sum(i.d for i in pieces);clear=sum(i.c for i in pieces)
    for j,s in enumerate(sockets):
        pos=[i for i in range(25) if j in (i%3,(i+1)%3)]
        inventory=[bytes.fromhex(a['manifest']['chunks'][i]) for i in pos]+[listing[i][2] for i in pos]
        require(s['inventory']==sha(b''.join(inventory)) and s['status']==0,'stored identity')
        gets=[]
        for k,row in enumerate(r['reads']):
            path=[next(port for port in (i%3,(i+1)%3) if k==0 or port!=0) for i in range(25)]
            require(row['route']==path,'route')
            gets.extend((p.d if k==1 else p.raw) for i,p in enumerate(pieces) if path[i]==j)
        require(s['put']==2*len(pos) and s['get']==len(gets) and s['fetched_B']==sum(gets) and
                s['stored_B']==sum(pieces[i].raw+pieces[i].d for i in pos),'application payloads')
        require(s['sent_to_store_B']==s['stored_B']+37*s['put']+5*s['get']+5 and
                s['reply_B']==s['fetched_B']+37*(s['put']+s['get'])+45,'actual controls')
    total=sum(s['sent_to_store_B']+s['reply_B'] for s in sockets)
    require(total==4*raw+3*delta+10700,'A-B-A')
    return pieces,dict(pins=PINS,codec_sums=[sum(column) for column in zip(*sizes)],per_position_lengths_sha=sha(compact(sizes)),
      observed_store_flow=total,observed_control=10700,observed_b_pub=2*(delta+25*74),observed_b_get=delta+25*42,
      observed_descriptors_out_of_band=len(side),raw=raw,standalone=clear,delta=delta,savings=clear-delta,
      standalone_codec_counts=dict(Counter(p.c_id for p in pieces)),delta_codec_counts=dict(Counter(p.d_id for p in pieces)),
      manifests=[a['bytes'],bv['bytes']],shared_layout_configuration=r['layout_B']+r['configuration_B'])

def probability(p):
    return sum(math.comb(24,k)*p**(24-k)*(1-p)**k for k in range(5))

def dependence(p):
    """Sharp probability interval for retaining at least 20 of 24 full pieces.
    Only the expected number of hits is needed for the inequalities. Equal
    marginals suffice to attain both endpoints via a uniform conditional subset.
    """
    missing=24*(1-Q(p))
    return max(Q(0),1-missing/5),min(Q(1),(24-missing)/20)

def cases(data):
    hi=sorted(range(25),key=lambda i:(-data[i].saving,i))
    low=sorted(range(24),key=lambda i:(data[i].saving,i))
    result={}
    for label,ids in [('none',[]),('high_eight',hi[:8]),('low_eight_full',low[:8]),
                      ('twenty_full',range(20)),('nineteen_full_and_tail',list(range(19))+[24]),('all',range(25))]:
        ps=[int(i in ids) for i in range(25)]
        read=choose(data,ps); end=choose(data,ps,1)
        require('X' not in read['plan']+end['plan'],'no duplicate choice with known hits')
        require(choose(data,ps,1,allow_refill=False)==read,'no-parent fallback')
        result[label]=dict(held=list(ids),held_bytes=sum(t.raw*p for t,p in zip(data,ps)),
               only_delta=account(data,ps,'D'*25)['reader'],min_reader=read,
               min_pub_plus_one=end,min_total=end['publish']+end['reader'])
    return result

def minimum_cache(data):
    rows=[]
    for k in range(26):
        candidates=[]
        for tail in [0,1]:
            if 0<=k-tail<=24:
                held=(k-tail)*4096+tail*2048
                refill=100352-held+42*(25-k)
                candidates.append([held,refill])
        rows.append(candidates)
    s=sum(t.saving for t in data)
    C=sum(t.c for t in data)
    extra=2105
    warm=account(data,[1]*25,'D'*25)['reader']
    ref=account(data,[0]*25,'C'*25)['reader']
    raw=sum(t.miss for t in data)
    cold=warm+raw
    require(ref-warm==s and ref==C+25*42+943,'same metadata')
    prior=1-Q(s,raw)
    def cut(saving):
        return dict(min_pieces_possible=next(i for i,r in enumerate(rows) if min(x[1] for x in r)<saving),
                   min_pieces_guaranteed=next(i for i,r in enumerate(rows) if max(x[1] for x in r)<saving),
                   min_bytes_possible=min(k for row in rows for k,c in row if c<saving))
    require(all(((n<5)==(n*4138+t*2090<s)) for n in range(25) for t in (0,1)),'full-piece threshold')
    lo,high=0,1000000
    while high-lo>1:
        mid=(lo+high)//2
        if probability(Q(mid,1000000))>=Q(95,100):high=mid
        else:lo=mid
    return dict(d_only_warm=warm,d_only_cold=cold,c_only=ref,unencoded_b_without_descriptor=raw,
       reader_D_vs_C=cut(s),D_vs_C_if_old_manifest_extra=cut(s-extra),D_vs_unencoded=cut(raw-warm),
       equal_marginal_break_even=prior,equal_marginal_break_even_extra_old_manifest=1-Q(s-extra,raw),
       equal_marginal_pub_plus_one_break_even=1-Q(3*s,raw),
       equal_marginal_reader_ppm_floor=int(prior*1000000),
       independent_only_prob_win_at_mean_tie_ppm_floor=int(probability(prior)*1000000),
       any_dependence_prob_win_at_mean_tie=dependence(prior),any_dependence_p_for_95pct_win=Q(95,96),
       independent_only_p_for_95pct_win_ppm_ceil=high,
       if_full_version_hits_only_with_missing_manifest=1-Q(s,raw+extra),
       fixed_b_savings_at_4_full_misses_and_tail=s-4*4138-2090,
       fixed_b_savings_at_5_full_misses=s-5*4138)

def profile(data):
    rules=[]
    for i,part in enumerate(data):
        t=x['warm_thresholds'](part)
        fixed=x['warm_thresholds'](part,1)
        rules.append([i,part.c_id,part.d_id,part.c,part.d,part.saving,t['d_after_c'],
                      fixed['d_after_c'],t['x_after_c'],t['x_before_d']])
    half=[Q(1,2)]*25
    switches=x['population_switches'](data,half)
    front=x['deterministic_pareto'](data,[0]*25)
    def slim(rows):
        return [[r.get('from_r'),r['publish'],r['reader'],r['plan']] for r in rows]
    samples=[]
    for n in (1,6,7,8,9,10,32,109,110):
        a=choose(data,half,n,True); b=choose(data,half,n,False)
        improvement=b['publish']+n*b['reader']-a['publish']-n*a['reader']
        require(improvement>=0,'single encoding controls')
        samples.append(dict(readers=n,saving_vs_one_encoding=improvement,choice=a))
    first=next(r for r in switches if 'X' in r['plan'])
    switchall=next(r for r in switches if r['plan']=='X'*25)
    return dict(columns=['index','C_id','D_id','C','D','saved','p_D_vs_C_read','p_D_vs_C_pub_plus_one',
                         'p_X_vs_C_read','p_X_vs_D_read'],per_piece=rules,
           cold_nondominated_points=len(front),cold_nondominated=slim(front),
           cold_supported=slim(x['population_switches'](data,[0]*25)),
           half_supported_points=len(switches),half_supported=slim(switches),
           half_first_extra_at=first['from_r'],half_first_integer_strict_extra=int(first['from_r'])+1,
           half_all_extra_at=switchall['from_r'],half_examples=samples)

def main():
    data,observed=evidence()
    return dict(reconciled=observed,thresholds=minimum_cache(data),known=cases(data),
                modeled=profile(data))
if __name__=='__main__':print(json.dumps(main(),default=rat,sort_keys=True,indent=2))
