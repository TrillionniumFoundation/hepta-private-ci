"""Matched interventions on projected inputs. Backoff never depends on execution."""
from sheet_split import check,canonical,sha
from r3q_spider_infer import Select
from r3q_spider_scope import Scope
from r4q_lex import Input,Graph
from r4q_solve import Solver,collapse
from r4q_ir import validate,plan,clause,expr,Outside
from functools import lru_cache
MODES=('erase','back','ewma','expiry')
ARMS=('main','free','parent','rollback','raw','one_table','unweighted','shortest','no_history')+MODES
def expand(p,db):
    if not p:return None
    t,c,a,w=p
    try:return validate(plan([t],[],[expr(a,c)],[clause(j,op+2,x)for j,op,x in w]),db.info)
    except Outside:return None
def guard(x,p,old):
    if p is None:return old
    if not old:return p
    if len(p['t'])>1 or len(p['s'])>1 or any(p[k]for k in ('d','g','h','o','l')):return p
    # Preserve the mature unary branch if filler words are the only evidence.
    if p['t']!=old['t']and not x.explicit:return old
    if old['s'][0][0]==3 and p['s'][0][0]!=3 and x.count:return old
    if old['w']and not p['w']and x.ground:return old
    return p
class Neutral:
    def ask(self,channel,features):return 0
class Adapter:
    def __init__(self,db,head,child,switch,field):
        self.db=db;self.graph=Graph(db);self.field=field
        self.head=head
        self.parent=Select(db,head,child,switch)
        self.scope=Scope(child.vm)
    def inherited(self,text):
        try:
            p=self.parent.answer(self.db.k,text)['typed']
            return expand(self.scope.revise(self.db,self.db.k,text,p)[0],self.db)
        except ValueError as exc:
            if str(exc)not in ('schema','data','text'):raise
            return None
    def infer(self,text,veto):
        x=Input(self.graph,text)
        old=self.inherited(text)
        solver=Solver(x,self.field,self.head)
        p=solver.construct()
        short=Solver(x,self.field,self.head).construct(False)
        neutral=Solver(x,Neutral(),self.head).construct(False)
        models={mode:Solver(x,self.field,self.head,mode).construct()for mode in MODES}
        principal=guard(x,p,old)
        # Clock-only ablations use the same guarded fallback as the main residual.
        out={mode:guard(x,q,old)for mode,q in models.items()}
        out.update(main=principal,parent=old,rollback=self.inherited(text),raw=p,shortest=guard(x,short,old),
            one_table=guard(x,collapse(p,x,solver),old),unweighted=guard(x,neutral,old),no_history=models['erase'])
        check(canonical(out['parent'])==canonical(out['rollback']),'parent replay')
        out['free']=principal
        for name in ('main','one_table','unweighted','shortest')+MODES:
            out[name]=veto.apply(old,out[name])
        check(set(out)==set(ARMS),'arms')
        for v in out.values():
            if v:validate(v,self.db.info)
        return out
    def release(self):
        self.parent.read.cache_clear();self.parent.lex.cache_clear();self.parent.memo.cache_clear()
