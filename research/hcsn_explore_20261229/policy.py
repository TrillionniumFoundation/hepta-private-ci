"""Paid local probes. The decision loop never reads a later or alternative attempt."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
from bank import Q,EMPTY,choice,column,label,SUCCESS,FAIL,MISSING,table
from sequential import Task,aggregate,contrast,project,submit
from ledger import canonical
from workers import COSTS

POLICIES = ('fixed','update','fixed_probe','update_probe','cautious_probe')
MAIN = 'update_probe'


def digest(x):
    return sha256(x).hexdigest()


def cohorts(workers,streams):
    masks = [x.tobytes() for x in workers.field.encode(streams).astype('uint8')]
    groups = [[],[],[]]
    for i,m in enumerate(masks):
        assert len(m)==73
        v = sha256(b'reopen-v1/group\0'+m).digest()[0]
        groups[0 if v<64 else 1 if v<192 else 2].append(i)
    for content in (masks,streams):
        sets = [{content[i] for i in g} for g in groups]
        assert all(not a&b for a,b in combinations(sets,2))
    assert sum(map(len,groups))==3080 and all(groups)
    stats = dict(counts=[len(g) for g in groups],masks=[len({masks[i] for i in g}) for g in groups],
                 assignment=digest(canonical(groups)),mask_overlap=0,normalized_overlap=0)
    return groups,stats


class Policy:
    def __init__(self,name,phase,scope,start,cap):
        self.name,self.phase = name,phase
        self.start = self.receipts = self.exposure = start
        self.chain = sha256(canonical([scope,name,phase,cap])+start).digest()
        self.learn = phase=='adapt' and name in ('update',MAIN,'cautious_probe')
        self.probe = phase=='adapt' and name.endswith('_probe')
        self.cap = cap if self.probe else 0
        self.used = 0
        self.refused = Counter()
        self.rows = []
        self.stats = Counter()
        self.cells = [Counter() for _ in range(12)]
        self.opened = set()

    def decision_bank(self):
        if not self.learn:
            return self.start
        return self.exposure if self.name=='cautious_probe' else self.receipts

    def seal(self,*parts):
        self.chain = sha256(self.chain+canonical(parts)).digest()

    def run(self,inc,h,quota,w,catalog,streams,judge,items):
        for i in items:
            seq = streams[i]
            few = int(w.field.encode([seq])[0].sum()<2)
            task = Task()
            before = self.decision_bank()
            forced = 0
            for stage in range(4):
                mode = 'first'
                counts = (0,)*4
                offer = 1
                if stage:
                    assert len(task.actions)==stage and not task.done()
                    key = 4*(stage-1)+few*2+uncertain
                    code,col = inc.query(before,key)
                    counts = col[:4]
                    if counts[0]:
                        tail = (task.expense(),COSTS[stage],13,1,1,1,1,1,1)
                        compare = h.ordered([counts+tail])[0]
                        assert compare[0]==code and compare[2:]==col[4:]
                    offer = int(code==1)
                    cell = self.cells[key]
                    cell['reached']+=1
                    if offer:
                        mode = 'ordinary'
                        cell['ordinary']+=1
                        if key in self.opened:
                            cell['ordinary_after_open']+=1
                    else:
                        mode = 'held'
                        self.refused[key]+=1
                        n = self.refused[key]
                        if self.probe and n%4==1:
                            cell['probe_due']+=1
                        grant,total,charge = quota.apply(n,COSTS[stage],task.expense(),self.cap,
                                                        self.used,forced,int(self.probe))
                        if grant:
                            assert not forced and total==self.used+COSTS[stage]
                            assert charge==task.expense()+COSTS[stage]
                            forced = 1
                            self.used = total
                            offer = 1
                            mode = 'probe'
                            cell['probe']+=1
                            cell['probe_ticks']+=COSTS[stage]
                        else:
                            cell['held']+=1
                    task.queries[key]=(code,mode)
                    self.seal('selection',key,col,mode,self.used)
                selected = project(h,stage,offer,counts)
                if selected==0:
                    task.operations.append((key,MISSING))
                    break
                assert selected==stage+1
                p,uncertain = submit(w,seq,catalog,stage,[k for k,_ in task.actions])
                proof = sha256(canonical([[i],[p]])).digest()
                self.seal('submit',i,stage,mode,proof.hex())
                y = judge.check([i],[p],proof)[0]
                self.seal('feedback',i,stage,y)
                task.actions.append((p,y))
                if stage:
                    task.operations.append((key,SUCCESS if y else FAIL))
                    cell[mode+'_success']+=y
                    if mode=='ordinary' and key in self.opened:
                        cell['ordinary_after_open_success']+=y
                if y:
                    break
            assert task.expense()+1<=13 and self.used<=self.cap
            assert sum(mode=='probe' for _,mode in task.queries.values())==forced
            if self.learn:
                observed = [(k,op) for k,op in task.operations if op!=MISSING]
                next_receipts = inc.commit(self.receipts,observed)
                next_exposure = inc.commit(self.exposure,task.operations)
                self.receipts,self.exposure = next_receipts,next_exposure
                current = self.decision_bank()
                for k,op in task.operations:
                    had = choice(column(before,k))==1
                    now = choice(column(current,k))==1
                    if not had and now:
                        assert task.queries[k][1]=='probe' and op==SUCCESS
                        self.cells[k]['opening']+=1
                        self.opened.add(k)
                    if had and not now:
                        assert op==FAIL
                        self.cells[k]['closing']+=1
                        self.opened.discard(k)
                self.stats['receipt_writes']+=len(observed)
                self.stats['opportunity_writes']+=len(task.operations)
            self.seal('commit',task.operations,task.expense(),digest(self.decision_bank()))
            self.rows.append(task)
        if not self.learn:
            assert self.receipts==self.exposure==self.start
        assert self.used==sum(x['probe_ticks'] for x in self.cells)
        return self

    def describe(self):
        return dict(**aggregate(self.rows),chain=self.chain.hex(),initial=digest(self.start),
                    end=digest(self.decision_bank()),ledger=dict(self.stats),
                    probe_cap=self.cap,probe_ticks=self.used,activity=dict(sum(self.cells,Counter())),
                    cells={label(k):dict(v) for k,v in enumerate(self.cells)})


def diagnostic(policy,full):
    # No updates or decision calls. Split each opportunity by actual observability.
    bins = [Counter() for _ in range(12)]
    for task,entire in zip(policy.rows,full.rows,strict=True):
        assert task.actions==entire.actions[:len(task.actions)]
        for k,op in entire.operations:
            assert op in (SUCCESS,FAIL)
            kind = task.queries[k][1] if k in task.queries else 'upstream'
            bins[k][kind]+=1
            bins[k][kind+'_success']+=int(op==SUCCESS)
            if kind in ('ordinary','probe'):
                assert dict(task.operations)[k]==op
    def pairs(c):
        return {key:[c[key+'_success'],c[key]] for key in ('ordinary','probe','held','upstream')}
    return dict(by_stage={s:pairs(sum(bins[k*4:k*4+4],Counter())) for k,s in enumerate('BCD')},
                cells={label(k):pairs(c) for k,c in enumerate(bins)})


def shift(inc,quota):
    # Abstract C service with all other conditions fixed. No BANKING observations.
    key = 4
    prior = inc.commit(EMPTY,[(key,FAIL)])
    code,col0 = inc.query(prior,key)
    assert code==0
    assert quota.apply(1,3,3,3,0,0,1)==(1,3,6)
    trained = inc.commit(prior,[(key,SUCCESS)])
    decision,col1 = inc.query(trained,key)
    assert decision==1
    positive,negative = 16-3,-3
    assert positive>0>negative
    return dict(early_failure=col0,after_measured_success=col1,prior_code=code,later_code=decision,
                probe_cost=3,unseen_payoff_ticks=[positive,negative],abstain_ticks=0,
                minimax_randomized_regret_in_reward_units='39/256')
