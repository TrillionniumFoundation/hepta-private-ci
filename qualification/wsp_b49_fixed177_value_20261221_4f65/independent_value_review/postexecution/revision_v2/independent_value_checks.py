"""Independent stored-value equalities; never reconstruct a value function."""
from fractions import Fraction as F
import math,struct

def need(v,m):
    if not v:raise ValueError(m)

def exact_number(x,c):
    need(type(x) in (int,float) and math.isfinite(x),'finite original law number')
    v=float(x);need(type(x) is not int or int(v)==x,'exact integer conversion')
    w=struct.unpack('<Q',struct.pack('<d',v))[0];e=(w>>52)&2047;fraction=w&((1<<52)-1)
    need(e!=2047,'finite encoded law word');c['law_scalar_decodes']+=1
    m=fraction if e==0 else fraction+(1<<52);s=-1074 if e==0 else e-1075
    m=-m if w>>63 else m
    return F(m<<s) if s>=0 else F(m,1<<-s)

def check_law(raw,states,masks,c):
    need(set(raw)=={'posterior','terminal_rewards','edges','probability_sum_error_max'},'original complete law')
    n=len(states);need(all(len(raw[k])==n for k in ['posterior','terminal_rewards','edges']),'law axes')
    exact_number(raw['probability_sum_error_max'],c);rewards=[];rows=[]
    for i in range(n):
        need(type(states[i]['tick']) is int and 0<=states[i]['tick']<=6,'original clock')
        need(0<=exact_number(raw['posterior'][i],c)<=1,'law posterior')
        need(len(raw['terminal_rewards'][i])==6 and len(raw['edges'][i])==3,'action axes')
        rewards.append([exact_number(v,c) for v in raw['terminal_rewards'][i]])
        current={}
        for action in (1,2,3):
            edges=raw['edges'][i][action-1]
            if not masks[i][action]:need(edges==[],'illegal continuation empty');continue
            need(0<len(edges)<=64,'finite legal continuation support');terms=[];mass=F(0)
            for prob,j,fee in edges:
                need(type(j) is int and i<j<n and states[j]['tick']==states[i]['tick']+1,'strict original DAG')
                prob,fee=exact_number(prob,c),exact_number(fee,c);need(prob>=0 and fee>=0,'nonnegative weights/costs')
                terms.append((prob,j,fee));mass+=prob;c['all_action_edges_checked']+=1
            need(mass>0,'positive row mass');current[action]=(terms,mass)
        rows.append(current)
    c['law_graphs_checked']+=1
    return rewards,rows

def residual(values,actions,rewards,rows,c):
    need(len(values)==len(actions)==len(rows),'stored policy/value complete axes')
    # Ascending order; every successor value is read from the saved array.
    for i,(value,action) in enumerate(zip(values,actions)):
        if action in (0,4,5):rhs=rewards[i][action];c['terminal_value_equalities']+=1
        else:
            terms,mass=rows[i][action];numerator=F(0)
            for prob,j,fee in terms:
                numerator+=prob*(values[j]-fee);c['weighted_saved_value_terms']+=1
            rhs=numerator/mass;c['continuation_value_equalities']+=1
        need(value==rhs,'every stored Bellman row equality');c['value_rows_verified']+=1

def pair_values(first,second,root,c):
    changes=[x-y for x,y in zip(first,second)];c['paired_fraction_differences']+=len(changes)
    signs={'positive':sum(x>0 for x in changes),'zero':sum(x==0 for x in changes),'negative':sum(x<0 for x in changes)}
    wi=min(range(len(changes)),key=changes.__getitem__);bi=max(range(len(changes)),key=changes.__getitem__)
    return {'states':len(changes),'sign_counts':signs,'root_delta':str(changes[root]),
        'worst_delta':str(changes[wi]),'worst_state_index':wi,'best_delta':str(changes[bi]),'best_state_index':bi}

def matrix(first,second):
    out=[[0]*6 for _ in range(6)]
    for x,y in zip(first,second):out[y][x]+=1
    return {'rows':'subtracted arm action','columns':'first arm action','matrix':out,
        'changed':sum(out[i][j] for i in range(6) for j in range(6) if i!=j)}
