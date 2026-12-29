"""Exhaustive finite projection on two accepted, ordered development histories."""
from itertools import combinations,product
from collections import Counter
from math import comb
import json
A,B=7,8
MODES=tuple(product((False,True),repeat=2))
def need(cond,why):
    if not cond:raise ValueError(why)
def routes(m=A,n=B):
    need(m>0 and n>0,'two nonempty histories')
    return ['A'*i+'B'*n+'A'*(m-i)for i in range(m+1)]+['B'*j+'A'*m+'B'*(n-j)for j in range(1,n)]
def grid(m=A,n=B):
    return {(i,j,k)for i in range(m+1)for j in range(n+1)
            for k in 'AB' if (k=='A' and i<m)or(k=='B'and j<n)}
def path(route,m=A,n=B):
    need(len(route)==m+n and route.count('A')==m and route.count('B')==n,'ordered prefix counts')
    i=j=0
    for direction in route:
        source=i,j,direction
        if direction=='A':i+=1
        else:j+=1
        yield source,(i,j)
    need((i,j)==(m,n),'endpoint')
def central_cut(m=A,n=B):
    rank=min(m,n)
    return {e for e in grid(m,n) if sum(e[:2])==rank}
def axis_cut(m=A,n=B):
    def inside(i,j):return i<m and j<n and (i==0 or j==0)
    return {(i,j,k)for (i,j,k)in grid(m,n) if inside(i,j) and not inside(i+int(k=='A'),j+int(k=='B'))}
def minimal(m=A,n=B):
    support=routes(m,n)
    cuts=central_cut(m,n);all_edges=grid(m,n)
    visits=Counter(e for s in support for e,_ in path(s,m,n))
    need(set(visits)==all_edges and len(visits)==m*(n+1)+(m+1)*n,'full edge projection')
    need(len(cuts)==2*min(m,n)+(m!=n) and all(sum(e in cuts for e,_ in path(s,m,n))==1 for s in support),'cut coverage')
    lower=axis_cut(m,n)
    need(all(sum(e in lower for e,_ in path(s,m,n))==1 for s in support),'axis barrier')
    need(len(support)==m+n==len(lower),'minimum by axis cut')
    return dict(states=(m+1)*(n+1),edges=len(all_edges),support=len(support),cut_rank=min(m,n),
            cut_edges=len(cuts),axis_cut_edges=len(lower),multiplicities=dict(sorted(Counter(visits.values()).items())))
def credit(parameters,sem):
    need(parameters['retarget_interval']==16 and parameters['confirmation_depth']==6 and
       parameters['confirmation_work_multiplier']==6 and sem['confirmation_requires_both_thresholds']and
       not sem['equal_work_replaces_current_tip']and sem['execution_authority']is False and sem['finalized']is False,'development policy')
    step=(1<<256)//(int(parameters['initial_target_hex'],16)+1)
    need(11<parameters['retarget_interval']and step==2,'fixed pre-retarget credit')
    return step
def projection(route,step=2):
    active='G';generation=0
    trace=[];visits=[]
    for e,(i,j) in path(route):
        if active=='G'and (i==A or j==B):
            active=e[2];generation+=1
        trace.append((active,generation));visits.append((e,active,generation))
    first=active
    need(first==('A'if route[-1]=='B'else'B')and generation==1,'first completed history')
    heights={'A':8,'B':9};h=heights[first]
    def view():
        delta=h-{'A':2,'B':4}[active];work=delta*step
        return active,h,generation,delta,work,(delta>=6 and work>=6*step)
    def choose(branch):
        nonlocal active,generation,h
        if step*heights[branch]>step*h:
            active,h=branch,heights[branch];generation+=1
    def recover():
        need(heights['A']!=heights['B'],'unique maximum')
        choose(max(heights,key=heights.get))
    views=[view()];recover();views.append(view())
    heights['B']=10;choose('B');views.append(view())
    heights['A']=11;views.append(view())
    recover();views.append(view());recover();views.append(view())
    return trace,tuple(views),visits
def all_orders():
    minimum=minimal();counts=Counter();counter=Counter();transition=Counter();preimages=Counter()
    native_set=set(routes());seen=set();edges=grid();closures=set();finals=set();summaries={}
    for pos in combinations(range(A+B),A):
        word=''.join('A'if i in pos else'B'for i in range(A+B))
        need(word not in seen,'unique word');seen.add(word)
        trace,views,visits=projection(word)
        first=trace[-1][0];counts[first]+=1
        need(views[2]==views[3]and views[4]==views[5],'read-only hold and reopen')
        suffix=tuple(x[:2]+x[3:]for x in views[1:])
        finals.add(suffix)
        credit=[x[2]for x in views]
        need(credit==([1,2,3,3,4,4]if first=='A'else[1,1,2,2,3,3]),'local generation')
        need(summaries.setdefault(first,views)==views,'first-branch dependence')
        preimages.update(e for e,_,_ in visits)
        for edge,side,generation in visits:
            transition[edge,side,generation]+=1
            if word in native_set:closures.add((edge,side,generation))
        counter[(first,word.rfind(first)+1)]+=1
    need(len(transition)==len(edges)and set(transition)==closures,'deterministic edge projection')
    need(len(finals)==1 and len(seen)==comb(A+B,A)and native_set<=seen,'one business suffix')
    need(counts==Counter({'A':comb(A+B-1,A),'B':comb(A+B-1,B)}),'closed-form endpoint multiplicity')
    for i,j,k in edges:
        remain_a=A-i-int(k=='A');remain_b=B-j-int(k=='B')
        ways=comb(i+j,i)*comb(remain_a+remain_b,remain_a)
        need(preimages[i,j,k]==ways,'prefix and suffix binomial counts')
    for side,width,other in [('A',A,B),('B',B,A)]:
        for j in range(other):
            need(counter[side,width+j]==comb(width+j-1,j),'first selection rank')
    return dict(coverage=minimum,ordered_words=len(seen),modes_per_word=len(MODES),conditional_histories=len(seen)*len(MODES),
      edge_visits=sum(transition.values()),first=dict(counts),first_selection_rank={s:{str(r):counter[s,r]for r in range(1,A+B)if counter[s,r]}for s in 'AB'},
      views_by_first=summaries,projected_business_suffixes=len(finals),native_word_count=len(native_set),unrun_word_count=len(seen-native_set),
      native_admission_confluence_proved=False,production_activation=False)
if __name__=='__main__':print(json.dumps(all_orders(),sort_keys=True,indent=1))
