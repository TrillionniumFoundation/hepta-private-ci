from task import advance,apply,draw,length,reactive,snapshot,time

def solve_wide(g,q0,mode,param,gate,runkey):
    started=time.perf_counter_ns();s=g.state();q=q0;cost=[0]*6
    events=[];last=True
    for epoch in range(4):
        start=s[193];remaining=4096
        go=epoch>0 and mode!='fixed' and (gate==1 or (gate==2 and not last) or (gate==3 and last))
        if go:
            old=q
            y=apply(param,q,draw(*runkey,'offer',epoch)) if mode=='editor' else reactive(q,param,last,epoch)
            c1,c2=snapshot(s),snapshot(s)
            key=[*runkey,'paired',epoch]
            advance(g,c1,q,key,1024,cost);advance(g,c2,y,key,1024,cost)
            take=c2[193]<c1[193]
            s=c2 if take else c1;q=y if take else q
            events.append([epoch,old,y,int(take),c1[193],c2[193]])
            remaining-=2048
        advance(g,s,q,[*runkey,'epoch',epoch],remaining,cost)
        last=s[193]<start
    tour=list(s[96:96+g.n])
    assert sorted(tour)==list(range(g.n)) and length(g.tab,tour)==s[193]<=g.l0 and cost[0]==16384
    return dict(L=s[193],tour=tour,cost=cost,events=events,elapsed_ns=time.perf_counter_ns()-started)
