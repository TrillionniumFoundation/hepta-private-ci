

# Next original source module: saved/cpr_words.py
"""Independent reader primitives. No producer import, sqrt, solver or DP replay."""
from fractions import Fraction as Q
from pathlib import Path
import argparse
import hashlib
import json
import os
import stat
import sys
import time
import zlib

CPR_SOURCE_PIN = {'bytes': 30182, 'sha256': 'f445b7d89d7c16e5eaf106615505e6fcfa3303aa4a91abff6412069d1f360b3e'}
CPR_START = time.monotonic_ns()
CPR_CHECKS = 0
CPR_PARSED_NODES = 0
CPR_USED_G = set()
CPR_COUNTS = {'joint_scenarios':0,'dynamic_nodes':0,'one_step_options':0}

def cpr_need(ok,message):
    global CPR_CHECKS
    CPR_CHECKS += 1
    if CPR_CHECKS>8000000 or (CPR_CHECKS%64==0 and time.monotonic_ns()-CPR_START>=240*10**9):
        raise TimeoutError('Bounded independent saved-relation reader')
    if not ok:
        raise ValueError(message)

def cpr_pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def cpr_file(path,cap,expected=None):
    path=Path(path)
    cpr_need(path.is_absolute() and '..' not in path.parts,'Absolute declared input path')
    for part in (path,*path.parents):
        cpr_need(not part.is_symlink(),'No input symlink component')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        before=os.fstat(stream.fileno())
        cpr_need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
                 'Bounded original single-link file')
        chunks=[]; size=0
        while True:
            block=stream.read(min(65536,cap+1-size))
            if not block: break
            chunks.append(block); size+=len(block)
            cpr_need(size<=cap,'Complete input byte cap')
        after=os.fstat(stream.fileno())
    named=path.lstat(); raw=b''.join(chunks)
    keys=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
    cpr_need(len(raw)==before.st_size and all(getattr(before,k)==getattr(after,k)==getattr(named,k)
             for k in keys),'Stable entire input token/EOF')
    if expected is not None: cpr_need(cpr_pin(raw)==expected,'Exact complete input pin')
    return raw,{'path':str(path),'pin':cpr_pin(raw),'token':{k:getattr(before,k) for k in keys}}

def cpr_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out: raise ValueError('Duplicate JSON member')
            out[k]=v
        return out
    def bad(_): raise ValueError('Scientific JSON has no float/nonfinite values')
    def integer(s):
        if len(s)>24: raise ValueError('Bounded metadata integer')
        return int(s)
    return json.loads(raw,object_pairs_hook=pairs,parse_float=bad,parse_constant=bad,parse_int=integer)

def cpr_decode(x,depth=0):
    global CPR_PARSED_NODES
    CPR_PARSED_NODES+=1
    cpr_need(CPR_PARSED_NODES<=2000000 and depth<=48,'Bounded complete rational JSON tree')
    if type(x) is dict and set(x)=={'n','d'}:
        n,d=x['n'],x['d']
        cpr_need(type(n) is str and type(d) is str and len(n)<=2500 and len(d)<=2500
                 and n.lstrip('-').isascii() and n.lstrip('-').isdigit()
                 and d.isascii() and d.isdigit(),'Exact decimal rational words')
        a,b=int(n),int(d)
        cpr_need(b>0 and max(abs(a).bit_length(),b.bit_length())<=8192
                 and str(a)==n and str(b)==d,'Canonical bounded rational integers')
        q=Q(a,b)
        cpr_need(q.numerator==a and q.denominator==b,'Saved rational already reduced')
        return q
    if type(x) is dict:
        cpr_need(all(type(k) is str and len(k)<=256 for k in x),'Bounded JSON keys')
        for k in x: x[k]=cpr_decode(x[k],depth+1)
        return x
    if type(x) is list:
        for i in range(len(x)): x[i]=cpr_decode(x[i],depth+1)
        return x
    cpr_need(x is None or type(x) in (str,int,bool),'Only declared metadata scalars')
    if type(x) is str: cpr_need(len(x)<=4096,'Bounded metadata string')
    return x

def cpr_pair(x):
    cpr_need(type(x) is list and len(x)==2 and all(type(v) is Q for v in x) and x[0]<=x[1],
             'Ordered exact rational interval')
    return x

def cpr_keys(x,keys,label):
    cpr_need(type(x) is dict and set(x)==set(keys),label+' exact field set')

def cpr_same(actual,expected):
    if type(actual) is not type(expected): return False
    if type(expected) is dict:
        return set(actual)==set(expected) and all(cpr_same(actual[k],v) for k,v in expected.items())
    if type(expected) is list:
        return len(actual)==len(expected) and all(cpr_same(a,b) for a,b in zip(actual,expected))
    return actual==expected

def cpr_inside(outer,inner,label):
    cpr_pair(outer); cpr_pair(inner)
    cpr_need(outer[0]<=inner[0]<=inner[1]<=outer[1],label)

def cpr_gzip(raw):
    dec=zlib.decompressobj(31); chunks=[]; size=0
    for off in range(0,len(raw),65536):
        block=dec.decompress(raw[off:off+65536],(48<<20)+1-size)
        chunks.append(block); size+=len(block)
        cpr_need(size<=48<<20 and not dec.unconsumed_tail,'Bounded entire gzip expansion')
    tail=dec.flush((48<<20)+1-size);chunks.append(tail);size+=len(tail)
    cpr_need(size<=48<<20 and dec.eof and not dec.unused_data and not dec.unconsumed_tail,
             'Exactly one complete gzip member and EOF')
    return b''.join(chunks)

def cpr_safe(x):
    if type(x) is Q:return {'n':str(x.numerator),'d':str(x.denominator)}
    if type(x) is dict:return {k:cpr_safe(v) for k,v in x.items()}
    if type(x) in (list,tuple):return [cpr_safe(v) for v in x]
    return x


# Next original source module: saved/cpr_relations.py
"""Independent algebra of saved joint events and scalar interval outputs."""
CR_H,CR_ALPHA,CR_FEE,CR_BETA=Q(1,4),Q(5,4),Q(1,80),Q(1,2)
CR_EPS=Q(1,1<<72)
CR_ROOTS=(('main',(2,1,3,0,0)),('reset_affordable',(1,1,2,0,0)),
          ('reset_rank_zero',(1,0,2,0,0)),('reset_cash_insufficient',(1,1,1,0,0)),
          ('terminal_reset_forbidden',(0,1,2,0,0)))
CR_VARIANTS=(('full_shared','shared',CR_BETA,tuple(range(9))),
             ('equal_shared','shared',CR_BETA,(4,)),('pure0_shared','shared',CR_BETA,(0,)),
             ('pure1_shared','shared',CR_BETA,(8,)),('vertices_shared','shared',CR_BETA,(0,8)),
             ('wrong_independent','independent',CR_BETA,tuple(range(9))),
             ('no_risk_shared','shared',Q(0),tuple(range(9))))

def cr_state(s):
    cpr_need(type(s) is list and len(s)==5 and all(type(x) is int for x in s),'Exact saved state ABI')
    t,k,b,z,q=s
    cpr_need(0<=t<=2 and 0<=k<=1 and 0<=b<=3 and z in (0,1) and -320<=q<=320,'Finite saved state domain')
    return tuple(s)

def cr_key(s):
    return '/'.join(str(x) for x in s)

def cr_scenarios(rows,state,j,law,means):
    expected=[(-1,-1),(1,1)] if law=='shared' else [(-1,-1),(-1,1),(1,-1),(1,1)]
    cpr_need(type(rows) is list and len(rows)==len(expected),'Full ordered joint-noise support')
    p=Q(1,len(expected)); next_states=[]
    for row,(e1,e2) in zip(rows,expected):
        cpr_keys(row,('event','probability','component_outputs','shares','combined_gross_increment',
                     'parent_state','next_state','flow_fee','both_outputs_evaluated'),'joint event')
        x1=means[0]/4+Q(e1,2); x2=means[1]/4-Q(e2,2)
        gross=Q(j,8)*x1+Q(8-j,8)*x2
        ticks=gross*160
        cpr_need(ticks.denominator==1,'Independent exact output-grid relation')
        nxt=(state[0]-1,state[1],state[2]-1,state[3],state[4]+ticks.numerator)
        cpr_need(row['event']==[e1,e2] and all(type(x) is int for x in row['event'])
                 and type(row['probability']) is Q and row['probability']==p
                 and row['component_outputs']==[x1,x2] and all(type(x) is Q for x in row['component_outputs'])
                 and cpr_same(row['shares'],[Q(j,8),Q(8-j,8)])
                 and type(row['combined_gross_increment']) is Q and row['combined_gross_increment']==gross
                 and cr_state(row['parent_state'])==state and cr_state(row['next_state'])==nxt
                 and type(row['flow_fee']) is Q and row['flow_fee']==CR_FEE
                 and row['both_outputs_evaluated'] is True,
                 'Both same-event raw outputs, actual shares, current parent and cash successor')
        next_states.append(nxt); CPR_COUNTS['joint_scenarios']+=1
    cpr_need(sum(Q(e1*e2,len(expected)) for e1,e2 in expected)==(1 if law=='shared' else 0),
             'Common versus independent noise covariance is explicit')
    return next_states,[p]*len(expected)

def cr_scalar_records(rows):
    cpr_need(type(rows) is list and len(rows)<=6000,'Finite complete G record list')
    index={}
    for sequence,row in enumerate(rows,1):
        cpr_keys(row,('id','label','p','values','h','beta','status','mean','variance','span',
                     'radicand','positive_q_lower','sqrt_interval','interval'),'G point')
        p,v,beta=row['p'],row['values'],row['beta']
        cpr_need(type(row['id']) is int and row['id']==sequence and row['status']=='complete'
                 and type(row['label']) is str and len(p) in (2,4) and len(v)==len(p)
                 and all(type(x) is Q and x>0 for x in p) and sum(p,Q(0))==1
                 and all(type(x) is Q for x in v) and type(beta) is Q and beta in (0,CR_BETA)
                 and type(row['h']) is Q and row['h']==CR_H,'Complete scalar typed arguments and sequence')
        mean=sum((p[i]*v[i] for i in range(len(p))),Q(0))
        variance=sum((p[i]*p[j]*(v[i]-v[j])**2 for i in range(len(p)) for j in range(i+1,len(p))),Q(0))
        span=max(v)-min(v); rad=1+4*variance
        cpr_need(all(type(row[k]) is Q for k in ('mean','variance','span','radicand','positive_q_lower'))
                 and row['mean']==mean and row['variance']==variance and row['span']==span
                 and row['radicand']==rad and beta*span<1
                 and row['positive_q_lower']==min(p)*(1-beta*span)>0,
                 'Independent pairwise variance and exact complete-support proof')
        actual=cpr_pair(row['interval'])
        if beta==0:
            cpr_need(row['sqrt_interval'] is None and actual==[mean,mean],'Risk-zero exact expectation')
        else:
            sl,su=cpr_pair(row['sqrt_interval'])
            cpr_need(0<sl<=su and sl*sl<=rad<=su*su and su-sl<=CR_EPS,
                     'Saved outward sqrt by squared inequalities; no root algorithm replay')
            ends=[mean+CR_H*beta*(1-su),mean+CR_H*beta*(1-sl)]
            cpr_inside(actual,ends,'Complete original G+ value enclosure')
            cpr_need(0<=ends[0]-actual[0]<CR_EPS and 0<=actual[1]-ends[1]<CR_EPS,
                     'Declared final outward grid error')
        index[sequence]=row
    return index

def cr_backup(row,p,boxes,beta,fee,label,gindex):
    cpr_keys(row,('g_ids','child_intervals','fee','alpha','interval'),'flow backup')
    cpr_need(cpr_same(row['child_intervals'],boxes) and type(row['fee']) is Q and row['fee']==fee
             and type(row['alpha']) is Q and row['alpha']==CR_ALPHA
             and type(row['g_ids']) is list and len(row['g_ids'])==2,'Complete flow backup inputs')
    gs=[]
    for side,gid in enumerate(row['g_ids']):
        cpr_need(type(gid) is int and gid in gindex and gid not in CPR_USED_G,'One-use full scalar record ownership')
        CPR_USED_G.add(gid); g=gindex[gid]; gs.append(g)
        expected_values=[box[side] for box in boxes]
        cpr_need(g['label']==label+(':lower' if side==0 else ':upper') and g['p']==p
                 and g['values']==expected_values and g['beta']==beta,'Exact scalar graph-to-return relation')
    ends=[(gs[0]['interval'][0]-fee)/CR_ALPHA,(gs[1]['interval'][1]-fee)/CR_ALPHA]
    cpr_inside(row['interval'],ends,'Original full fee and implicit scale')
    cpr_need(0<=ends[0]-row['interval'][0]<CR_EPS and 0<=row['interval'][1]-ends[1]<CR_EPS,
             'Backup outward grid error')
    return row['interval']

def cr_inputs(x):
    expected={'schema':'ndu.coupled-output.inputs.v1','h':CR_H,'sqrt_h':Q(1,2),'beta':CR_BETA,
              'rho':Q(1),'lambda':Q(0),'alpha':CR_ALPHA,'quality_tick':Q(1,160),
              'flow_fee':CR_FEE,'reset_fee':CR_FEE,'cash_unit':CR_FEE,
              'flow_cash_units':1,'reset_cash_units':1,'actions':list(range(9)),
              'shares':[Q(j,8) for j in range(9)],
              'root_states':[{'name':name,'state':list(s)} for name,s in CR_ROOTS],
              'terminal_reset_enabled':False,'reset_destination_regime':1,
              'gross_means':[[Q(-1,20),Q(-1,20)],[Q(13,20),Q(1,20)]],
              'sigma':[Q(1),Q(1)],'stop':'current gross quality q/160',
              'scope':'Finite exact two-output simulator; no learned encoder, codec, native, or large-model training'}
    cpr_need(cpr_same(x,expected),'Independent fixed model, budget, terminal convention and all input words')


# Next original source module: saved/cpr_graph.py
"""Independent complete finite-graph checks, using only saved child values."""
def cr_graph(run,registered,gindex):
    name,law,beta,shares=registered
    cpr_keys(run,('name','law','beta','allowed_shares','nodes','completion_order','roots',
                  'same_original_objective'),'dynamic run')
    cpr_need(run['name']==name and run['law']==law and type(run['beta']) is Q and run['beta']==beta
             and cpr_same(run['allowed_shares'],list(shares))
             and run['same_original_objective'] is (law=='shared' and beta==CR_BETA),
             'Registered comparison law and actual share set')
    nodes=run['nodes']; order=run['completion_order']
    cpr_need(type(nodes) is list and 1<=len(nodes)<=515 and type(order) is list,
             'Complete finite state list and completion order')
    indexed={}
    for row in nodes:
        cpr_keys(row,('id','state','status','options','optimal_interval','deployed_interval',
                     'selected_action','policy_loss_interval','own_children_used'),'state record')
        state=cr_state(row['state']); key=cr_key(state)
        cpr_need(row['id']==key and key not in indexed and row['status']=='complete'
                 and row['own_children_used'] is True,'Unique complete current-parent state')
        indexed[key]=row
    cpr_need(all(type(x) is str for x in order) and len(order)==len(nodes)
             and len(set(order))==len(order) and set(order)==set(indexed),
             'Every saved state completes exactly once')
    position={key:i for i,key in enumerate(order)}
    edges={}
    for key in order:
        row=indexed[key]; state=tuple(row['state']); t,k,b,z,q=state
        legal=['stop']
        if t>0 and b>=1:
            legal+=list(shares)
            if k>0 and z==0: legal.append('reset')
        options=row['options']
        cpr_need(type(options) is list and len(options)==len(legal)
                 and cpr_same([o['action'] for o in options],legal),
                 'Every and only feasible option, Stop first and reset last')
        edges[key]=[]
        for action,option in zip(legal,options):
            common=('action','kind','optimal_interval','policy_interval','children')
            if action=='stop':
                cpr_keys(option,common,'Stop option')
                expected=[Q(q,160),Q(q,160)]
                cpr_need(option['kind']=='stop' and option['children']==[]
                         and cpr_pair(option['optimal_interval'])==expected
                         and cpr_pair(option['policy_interval'])==expected,'Exact current-quality Stop')
                continue
            children=option['children']
            cpr_need(type(children) is list and all(type(x) is str and x in indexed for x in children)
                     and all(position[x]<position[key] for x in children),
                     'Every original child completes strictly before its parent')
            edges[key]+=children
            if action=='reset':
                cpr_keys(option,(*common,'transition'),'reset option')
                nxt=(t,k-1,b-1,1,q)
                expected={'parent_state':list(state),'next_state':list(nxt),'fee':CR_FEE,
                          'elapsed_time_steps':0,'rank_decrease':1,'cash_units_spent':1,
                          'quality_preserved':True}
                cpr_need(option['kind']=='reset' and cpr_same(option['transition'],expected)
                         and children==[cr_key(nxt)],'Actual immediate reset, rank/cash and unchanged quality')
                child=indexed[children[0]]
                cpr_need(cpr_pair(option['optimal_interval'])==[x-CR_FEE for x in child['optimal_interval']]
                         and cpr_pair(option['policy_interval'])==[x-CR_FEE for x in child['deployed_interval']],
                         'Reset uses the correct lower-rank optimal or own deployed child and one fee')
            else:
                cpr_keys(option,(*common,'scenarios','optimal_backup','policy_backup'),'flow option')
                means=(Q(-1,20),Q(-1,20)) if z==0 else (Q(13,20),Q(1,20))
                states,p=cr_scenarios(option['scenarios'],state,action,law,means)
                cpr_need(option['kind']=='flow' and children==[cr_key(s) for s in states],
                         'Full joint-output successor identities in original event order')
                for field,child_field,suffix,value_field in (
                        ('optimal_backup','optimal_interval','optimal','optimal_interval'),
                        ('policy_backup','deployed_interval','deployed','policy_interval')):
                    boxes=[indexed[x][child_field] for x in children]
                    value=cr_backup(option[field],p,boxes,beta,CR_FEE,
                                    name+':'+key+':'+str(action)+':'+suffix,gindex)
                    cpr_need(cpr_pair(option[value_field])==value,'Saved option exactly equals its saved backup')
        lows=[cpr_pair(o['optimal_interval'])[0] for o in options]
        highs=[cpr_pair(o['optimal_interval'])[1] for o in options]
        best_low=max(lows); selected=next(i for i,x in enumerate(lows) if x==best_low)
        optimal=[best_low,max(highs)]
        deployed=cpr_pair(options[selected]['policy_interval'])
        cpr_need(cpr_pair(row['optimal_interval'])==optimal
                 and cpr_same(row['selected_action'],legal[selected])
                 and cpr_pair(row['deployed_interval'])==deployed,
                 'Complete max enclosure, first-tie lower selection, and its own policy return')
        loss=[max(Q(0),optimal[0]-deployed[1]),max(Q(0),optimal[1]-deployed[0])]
        cpr_need(cpr_pair(row['policy_loss_interval'])==loss and
                 Q(-2)<=min(optimal[0],deployed[0])<=max(optimal[1],deployed[1])<=Q(2),
                 'Saved finite-policy loss and common closed value box')
    roots=run['roots']
    cpr_need(type(roots) is list and len(roots)==5,'All five registered starting conditions')
    root_map={}
    for root,(label,state) in zip(roots,CR_ROOTS):
        key=cr_key(state)
        cpr_keys(root,('name','node','optimal_interval','deployed_interval','selected_action',
                      'policy_loss_interval'),'root view')
        cpr_need(root['name']==label and root['node']==key and key in indexed,'Exact root state')
        node=indexed[key]
        for field in ('optimal_interval','deployed_interval','selected_action','policy_loss_interval'):
            cpr_need(cpr_same(root[field],node[field]),'Root is a projection of the saved state return')
        root_map[label]=root
    visited=set(); pending=[r['node'] for r in roots]
    while pending:
        key=pending.pop()
        if key in visited: continue
        visited.add(key);pending.extend(edges[key])
    cpr_need(visited==set(indexed),'Complete all-options reachable graph, no orphan state')
    CPR_COUNTS['dynamic_nodes']+=len(nodes)
    return root_map

def cr_dynamic(runs,gindex):
    cpr_need(type(runs) is list and len(runs)==7,'All seven original registered dynamic comparisons')
    return {registered[0]:cr_graph(run,registered,gindex)
            for run,registered in zip(runs,CR_VARIANTS)}


# Next original source module: saved/cpr_qualify.py
"""Saved comparison/Stop gates and invalid-control witnesses; no producer call."""
def cr_one_step(cases,gindex):
    prescribed=(('hedge_hold',(Q(1,20),Q(1,20)),4),
                ('fee_crossover',(Q(1,4),Q(1,4)),4),
                ('asymmetric_interior',(Q(13,20),Q(1,20)),7))
    models=(('shared_paid','shared',CR_BETA,CR_FEE),
            ('independent_paid','independent',CR_BETA,CR_FEE),
            ('no_risk_shared','shared',Q(0),CR_FEE),
            ('unpaid_shared','shared',CR_BETA,Q(0)))
    cpr_need(type(cases) is list and len(cases)==3,'All three cases, including paid HOLD')
    summaries=[]
    for row,(name,means,best_index) in zip(cases,prescribed):
        cpr_keys(row,('name','gross_means','expected_share_for_qualification','Stop','models',
                     'qualification'),'one-step case')
        cpr_need(row['name']==name and cpr_same(row['gross_means'],list(means))
                 and type(row['expected_share_for_qualification']) is int
                 and row['expected_share_for_qualification']==best_index
                 and type(row['Stop']) is Q and row['Stop']==0
                 and type(row['models']) is list and len(row['models'])==4,
                 'Registered case parameters and unchanged Stop')
        model_values={}
        for model,(mname,law,beta,fee) in zip(row['models'],models):
            cpr_keys(model,('name','law','beta','fee','options','same_original_objective'),'one-step model')
            cpr_need(model['name']==mname and model['law']==law and type(model['beta']) is Q
                     and model['beta']==beta and type(model['fee']) is Q and model['fee']==fee
                     and model['same_original_objective'] is (mname=='shared_paid')
                     and type(model['options']) is list and len(model['options'])==9,
                     'Retained shared/independent/risk-free/unpaid comparison')
            intervals=[]
            for j,option in enumerate(model['options']):
                cpr_keys(option,('share_index','scenarios','backup','interval'),'one-step option')
                cpr_need(type(option['share_index']) is int and option['share_index']==j,'Whole fixed action grid')
                states,p=cr_scenarios(option['scenarios'],(1,0,1,0,0),j,law,means)
                boxes=[[Q(s[4],160),Q(s[4],160)] for s in states]
                value=cr_backup(option['backup'],p,boxes,beta,fee,
                                'one:'+name+':'+mname+':'+str(j),gindex)
                cpr_need(cpr_pair(option['interval'])==value,'Original one-step full paid value')
                intervals.append(value);CPR_COUNTS['one_step_options']+=1
            model_values[mname]=intervals
        shared=model_values['shared_paid'];best=shared[best_index]
        strict_grid=all(best[0]>other[1] for j,other in enumerate(shared) if j!=best_index)
        strict_stop=best[0]>0
        independent=model_values['independent_paid'][4]
        riskless=model_values['no_risk_shared'][0]
        cpr_need(strict_grid and independent[1]<shared[4][0] and shared[0][1]<riskless[0],
                 'Strict interior among flows and preserved wrong-noise/risk controls')
        if name=='hedge_hold':
            cpr_need(best==[Q(0),Q(0)] and not strict_stop,'Interior beats vertices but only ties Stop')
        elif name=='fee_crossover':
            unpaid=model_values['unpaid_shared']
            cpr_need(strict_stop and all(shared[j][1]<0<unpaid[j][0] for j in (0,8)),
                     'Same paid endpoints fail Stop although removing the fee makes them positive')
        else:
            cpr_need(best_index==7 and strict_stop and best==[Q(2,25),Q(2,25)],
                     'Asymmetric fixed 7/8 share exact value')
        expected={'strict_grid_flow_interior':strict_grid,'strictly_beats_Stop':strict_stop,
                  'decision':'ACCEPT_LOCAL_FINITE_PROFILE' if strict_stop else 'HOLD',
                  'equal_share_index':4,'pure_share_indices':[0,8],
                  'independent_noise_detected':True,'risk_omission_detected':True,
                  'not_a_random_kernel_mixture':True}
        cpr_need(cpr_same(row['qualification'],expected),'All saved gates independently derived from saved intervals')
        summaries.append({'name':name,'best_share':Q(best_index,8),'paid_interval':best,
                          'Stop':Q(0),'decision':expected['decision']})
    return summaries

def cr_rejections(rows,final_counts):
    fixed=(('terminal_reset',[0,1,2,0,0],'reset','Terminal state permits Stop only'),
           ('zero_rank_reset',[1,0,2,0,0],'reset','Reset decreases a positive rank from adverse regime'),
           ('zero_cash_reset',[1,1,0,0,0],'reset','Complete cash feasibility before paid transition'),
           ('zero_cash_flow',[1,0,0,0,0],4,'Complete cash feasibility before paid transition'),
           ('outside_share_grid',[1,0,1,0,0],9,'Fixed real-share action grid'))
    cpr_need(type(rows) is list and len(rows)==5,'Every declared rejection retained')
    for i,(row,(label,state,action,message)) in enumerate(zip(rows,fixed)):
        cpr_keys(row,('request','rejected','error_class','message','before','after'),'rejection witness')
        expected={'label':label,'state':state,'action':action}
        counts=dict(final_counts);counts['rejection_controls']=i
        cpr_need(cpr_same(row['request'],expected) and row['rejected'] is True
                 and row['error_class']=='ValueError' and row['message']==message
                 and cpr_same(row['before'],counts) and cpr_same(row['after'],counts),
                 'Exact invalid request and error with no forward/scalar count change')

def cr_comparisons(relations,roots):
    cpr_keys(relations,('same_objective_comparisons','different_objective_controls','all_controls_retained',
                       'continuous_terminal_limit_claimed',
                       'terminal_reset_disabled_does_not_imply_uniform_terminal_continuity'),'dynamic comparisons')
    full=roots['full_shared']
    affordable=full['reset_affordable']
    cpr_need(affordable['selected_action']=='reset' and affordable['deployed_interval'][0]>0,
             'Affordable reset and complete continuation really beat Stop')
    for label in ('reset_rank_zero','reset_cash_insufficient','terminal_reset_forbidden'):
        cpr_need(full[label]['selected_action']=='stop' and full[label]['optimal_interval']==[Q(0),Q(0)],
                 'Rank/cash/terminal restriction preserves the Stop alternative')
    expected=[]
    for baseline in ('equal_shared','pure0_shared','pure1_shared','vertices_shared'):
        for label,_ in CR_ROOTS:
            value=full[label]['optimal_interval'];other=roots[baseline][label]['optimal_interval']
            cpr_need(value[1]>=other[0],'Saved boxes do not contradict control-set containment')
            expected.append({'baseline':baseline,'root':label,
                             'difference_interval':[value[0]-other[1],value[1]-other[0]],
                             'common_original_objective':True})
    cpr_need(cpr_same(relations['same_objective_comparisons'],expected)
             and relations['different_objective_controls']==['wrong_independent','no_risk_shared']
             and relations['all_controls_retained'] is True
             and relations['continuous_terminal_limit_claimed'] is False
             and relations['terminal_reset_disabled_does_not_imply_uniform_terminal_continuity'] is True,
             'Preserved objective boundaries and no unproved continuous terminal-limit claim')


# Next original source module: saved/cpr_main.py
"""Read-only full saved admission. Does not import or execute the producer."""
def cr_counts(data,gindex):
    expected={'one_step_options':108,'dynamic_root_requests':35,
              'dynamic_nodes':CPR_COUNTS['dynamic_nodes'],'g_point_calls':len(gindex),
              'joint_scenarios':CPR_COUNTS['joint_scenarios'],
              'output_component_values':2*CPR_COUNTS['joint_scenarios'],'rejection_controls':5}
    cpr_need(CPR_COUNTS['one_step_options']==108 and expected['dynamic_nodes']<=3605
             and cpr_same(data['counts'],expected),'Independent full option/node/scenario/scalar accounting')
    square_roots=sum(1 for row in gindex.values() if row['beta']!=0)
    arithmetic={'value_solves':0,'flow_evaluations':0,'sweeps':0,
                'square_root_enclosures':square_roots,'linear_solves':0,'law_tables':0}
    cpr_need(cpr_same(data['arithmetic_counters'],arithmetic),
             'Only retained root enclosures used from original helper; no hidden solve/gradient')
    cpr_need(CPR_USED_G==set(gindex),'Every complete scalar return belongs to exactly one saved backup')
    return expected

def cr_progress(raw,counts):
    lines=raw.splitlines()
    stages=['INPUTS','ONE_STEP']+['DYNAMIC:'+row[0] for row in CR_VARIANTS]+['REJECTIONS','COMPLETE']
    cpr_need(raw.endswith(b'\n') and len(lines)==len(stages),'Complete newline-terminated progress stream')
    previous={k:0 for k in counts}
    for seq,(line,stage) in enumerate(zip(lines,stages),1):
        row=cpr_json(line)
        cpr_keys(row,('seq','stage','counts'),'progress row')
        cpr_need(type(row['seq']) is int and row['seq']==seq and row['stage']==stage
                 and type(row['counts']) is dict and set(row['counts'])==set(counts)
                 and all(type(x) is int and 0<=previous[k]<=x<=counts[k] for k,x in row['counts'].items()),
                 'Original progress ordering and monotone bounded full counts')
        previous=row['counts']
    cpr_need(previous==counts,'Final complete progress matches all original returns')

def cr_read(args):
    source,source_meta=cpr_file(args.source,256<<10,CPR_SOURCE_PIN)
    process_raw,process_meta=cpr_file(args.process,64<<10)
    process=cpr_json(process_raw)
    cpr_keys(process,('schema','passed','error','preservation_errors','artifact','logical_result','progress',
                      'source_before','source_after','elapsed_total_ns','counts','model_codec_native_calls',
                      'training_or_gradient_calls'),'producer process')
    cpr_need(process['schema']=='ndu.coupled-output.process.v1' and process['passed'] is True
             and process['error'] is None and process['preservation_errors']==[]
             and cpr_same(process['source_before'],source_meta)
             and cpr_same(process['source_after'],source_meta)
             and type(process['elapsed_total_ns']) is int and process['elapsed_total_ns']>=0
             and type(process['model_codec_native_calls']) is int and process['model_codec_native_calls']==0
             and type(process['training_or_gradient_calls']) is int and process['training_or_gradient_calls']==0,
             'Complete process success and exact source ownership; no prior failed prefix accepted')
    for field,name in (('artifact','COUPLED_ACTUAL.json.gz'),('progress','CP_PROGRESS.jsonl')):
        cpr_keys(process[field],('path','bytes','sha256'),field+' descriptor')
        cpr_need(process[field]['path']==name and type(process[field]['bytes']) is int
                 and type(process[field]['sha256']) is str and len(process[field]['sha256'])==64,
                 'Fixed original output identity')
    cpr_need(Path(args.result).name=='COUPLED_ACTUAL.json.gz' and Path(args.process).name=='CP_PROCESS.json'
             and Path(args.progress).name=='CP_PROGRESS.jsonl'
             and Path(args.result).parent==Path(args.process).parent==Path(args.progress).parent,
             'Whole outputs from one original producer directory')
    gzip_pin={k:process['artifact'][k] for k in ('bytes','sha256')}
    compressed,gzip_meta=cpr_file(args.result,12<<20,gzip_pin)
    logical=cpr_gzip(compressed)
    cpr_keys(process['logical_result'],('bytes','sha256'),'complete logical JSON pin')
    cpr_need(cpr_same(process['logical_result'],cpr_pin(logical)),'Whole expanded original record bytes')
    decoded=cpr_json(logical)
    del compressed,logical
    data=cpr_decode(decoded)
    cpr_keys(data,('schema','passed','inputs','one_step','dynamic','dynamic_relations','rejections','g_records',
                  'counts','arithmetic_counters','elapsed_work_ns','scope','limits'),'complete original result')
    cpr_need(data['schema']=='ndu.coupled-output.finite.v1' and data['passed'] is True
             and type(data['elapsed_work_ns']) is int and 0<=data['elapsed_work_ns']<240*10**9,
             'Successful bounded original scientific result')
    cr_inputs(data['inputs'])
    expected_scope={'same_event_two_simultaneous_outputs':True,'action_is_actual_output_share':True,
                    'random_kernel_selection':False,'finite_time':2,'max_resets':1,'max_cash_units':3,
                    'new_model_codec_native_calls':0,'training_or_gradient_calls':0,
                    'ordinary_paid_J_adoption':False,'real_encoder_admission':None,
                    'PDE_convergence_or_uniform_terminal_limit':False}
    expected_limits={'nodes':3605,'nodes_per_variant':515,'g_point_calls':6000,
                     'logical_bytes':48<<20,'gzip_bytes':12<<20,'work_ns':240*10**9,'bits':72}
    cpr_need(cpr_same(data['scope'],expected_scope) and cpr_same(data['limits'],expected_limits),
             'Exact new finite-model scope and finite resource contract')
    gindex=cr_scalar_records(data['g_records'])
    one=cr_one_step(data['one_step'],gindex)
    roots=cr_dynamic(data['dynamic'],gindex)
    cr_comparisons(data['dynamic_relations'],roots)
    counts=cr_counts(data,gindex)
    cr_rejections(data['rejections'],counts)
    cpr_need(cpr_same(process['counts'],counts),'Process counts equal the complete mathematical outputs')
    progress_pin={k:process['progress'][k] for k in ('bytes','sha256')}
    progress,progress_meta=cpr_file(args.progress,64<<10,progress_pin)
    cr_progress(progress,counts)
    inputs={'source':source_meta,'process':process_meta,'result':gzip_meta,'progress':progress_meta}
    for key,meta in inputs.items():
        cap={'source':256<<10,'process':64<<10,'result':12<<20,'progress':64<<10}[key]
        _raw,now=cpr_file(meta['path'],cap,meta['pin'])
        cpr_need(cpr_same(now,meta),'Every complete input before/after token remains identical')
    return {'inputs':inputs,'counts':counts,'one_step':one,'root_views':roots,
            'complete_saved_graph_checked':True,'all_scalar_records_one_use':True,
            'sqrt_squared_inequalities_checked':True,'own_policy_children_checked':True,
            'policy_iteration_replayed':False,'sqrt_algorithm_replayed':False,
            'all_registered_comparisons_retained':True}

def cpr_write(path,value):
    path=Path(path)
    cpr_need(path.is_absolute() and not path.is_symlink() and path.parent.is_dir(),
             'Absolute create-only reader output')
    raw=(json.dumps(cpr_safe(value),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    cpr_need(len(raw)<=64<<10,'Complete finite independent report')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    back,_meta=cpr_file(path,64<<10,cpr_pin(raw))
    cpr_need(back==raw,'Whole independent report bytes after durability barrier')
    return raw

def cpr_main():
    parser=argparse.ArgumentParser()
    for field in ('source','result','process','progress'):parser.add_argument('--'+field,required=True)
    parser.add_argument('--output',default=str(Path.cwd()/'CP_SAVED_READER_RESULT.json'))
    args=parser.parse_args();os.umask(0o077)
    error=None;admission=None
    try:
        admission=cr_read(args)
    except Exception as exc:
        error={'class':type(exc).__name__,'message':str(exc)[:4000]}
    report={'schema':'ndu.coupled-output.saved-reader.v1','passed':error is None,
            'error':error,'admission':admission,'source_sha256':CPR_SOURCE_PIN['sha256'],
            'checked_relations':CPR_CHECKS,'parsed_nodes':CPR_PARSED_NODES,
            'elapsed_ns':time.monotonic_ns()-CPR_START,
            'model_solver_training_FD_calls':0,'producer_imported_or_executed':False,
            'new_sqrt_or_native_calls':0,'scientific_success_if_failure_prefix':False}
    body=cpr_write(args.output,report)
    sys.stdout.write(body.decode());sys.stdout.flush()
    return 0 if report['passed'] else 1

if __name__=='__main__':
    raise SystemExit(cpr_main())
