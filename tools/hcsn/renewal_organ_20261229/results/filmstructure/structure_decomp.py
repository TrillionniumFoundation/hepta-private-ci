"""Offline plain-integer mirror. No predictor implementation is imported or
executed. The old lexical table is read as a literal from its pinned source.
All retained training counts and supplied route weights are determined before
any heldout item is consumed. No per-item values leave this process."""
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import sys,re,os,ast,json,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from structure_training import need,sha,checked,verify,unpack,relation,train
PIN='b6decd3ce96cdcc7aaccfb93dabfda82165c9a42673a4f1ef3af57b9256fc57f'
LEX='fe33f21e8459e615669a5d93b26521025bebbdc08357e56cf91f73c87a830eee'
PAIR='1eaa757b1606030b1d9fb5e5f6ae642292c3e75fff83a5a397373b0c292bfee1'
ORDER='157adf0fcfc19151edcb55cf4adb989a9b560569ef529d595c214f0bb15a131c'
TEST=(9947,14872,14274)
CUTS=(41160,82320,164641,329282)
ROUTES={'starred_actors':'A','directed_by':'D','written_by':'W','has_genre':'G',
        'release_year':'Y','in_language':'L','has_tags':'T','has_imdb_rating':'R','has_imdb_votes':'V'}
def load_dictionary(path):
    tree=ast.parse(checked(path,LEX).decode('utf8'))
    values=[ast.literal_eval(q.value)for q in tree.body if isinstance(q,ast.Assign)
            and len(q.targets)==1 and getattr(q.targets[0],'id','')=='LEX']
    need(len(values)==1)
    return {token:tag for tag,terms in values[0].items()for token in terms.split()}

class Parser:
    def __init__(self,syn,manual):
        self.lex=syn;self.table=manual
        self.proto=[(self.features(form),code)for form,code in self.table.items()]
    @lru_cache(8192)
    def features(self,t):
        w=tuple(re.findall(r'\[\]|[a-z0-9]+',t.lower()))
        seq=tuple(self.lex.get(x,x)for x in w)
        typed=tuple(self.lex[x]for x in w if x in self.lex)
        role=tuple(z for z in typed if z not in ('F','K','Q'))
        pairs=lambda z:frozenset(zip(('^',)+z,z+('$',)))
        bags=[frozenset(seq),pairs(seq),frozenset(enumerate(role)),pairs(typed)]
        return (w,seq,typed,role,bags)
    @lru_cache(8192)
    def keys(self,t):
        w,v,_,r,_=self.features(t)
        return ((0,w),(1,v),(2,r))
    @lru_cache(8192)
    def fold(self,t):
        body=json.dumps(self.features(t)[0],ensure_ascii=False,separators=(',',':')).encode()
        return int(sha(b'hepta-movie-fold-v1\0'+body)[:16],16)%5
    @lru_cache(8192)
    def rank(self,form):
        w,_,kind,role,parts=self.features(form)
        best=defaultdict(lambda:-1)
        for (a,_,b,c,features),route in self.proto:
            # Each 5-bit Dice field has bit costs 1,2,4,8,16 and the
            # equality bonus sets bit 7, whose fixed contribution is 4.
            value=4*((a==w)+(b==kind)+(c==role))
            for x,y in zip(parts,features,strict=True):
                n=len(x)+len(y)
                if n:value+=62*len(x&y)//n
            if value>best[route]:best[route]=value
        return tuple(sorted(best,key=lambda r:(-best[r],r)))
    def primary(self,t,allowed):
        return next((r for r in self.rank(t)if r[0]in allowed),'')
    def secondary(self,t,allowed,base,bank,limit=3):
        if not allowed or t in self.table:return base,'prior'
        for i,key in self.keys(t)[:limit]:
            if i==2 and not set(key).intersection(ROUTES.values()):continue
            path=bank.get((i,key))
            if path:
                if path[0]in allowed:return path,('raw','synonym','role')[i]
                return base,'domain_reject'
        return base,'fallback'

def chunks(pairs):
    raw=checked(pairs,PAIR)
    blocks=[];current=Counter()
    for j,b in enumerate(raw.splitlines(),1):
        a,d=json.loads(b);current[a,d]+=1
        if j in CUTS:blocks.append(current);current=Counter()
    need(j==CUTS[-1]and len(blocks)==4 and not current)
    return blocks
def banks(model,blocks):
    accum={f:defaultdict(Counter)for f in range(-1,5)}
    out={}
    for stage,block in enumerate(blocks,1):
        for (src,t),amount in block.items():
            code=model.table[src]
            held=model.fold(t)
            for f,b in accum.items():
                if f!=held:
                    for k in model.keys(t):b[k][code]+=amount
        for f,b in accum.items():
            ready={}
            for k,c in b.items():
                if len(c)==1:
                    state,count=next(iter(c.items()))
                    if count>=2:ready[k]=state
            out[f,stage]=ready
    return out
def predict(model,weights,t,allowed):
    base=model.primary(t,allowed)
    result={'pulse':(base,'parent'),'exact':(model.table.get(t,''),'manual')}
    f=model.fold(t)
    for j in range(1,5):
        result[f'g{j}']=model.secondary(t,allowed,base,weights[-1,j])
        result[f'fold{j}']=model.secondary(t,allowed,base,weights[f,j])
    result['fine']=model.secondary(t,allowed,base,weights[-1,4],1)
    result['foldfine']=model.secondary(t,allowed,base,weights[f,4],1)
    return result
def readers(source,pins):
    for h,n in enumerate(TEST,1):
        kinds=verify(source,pins,f'{h}-hop/qa_test_qtype.txt').decode().splitlines()
        need(len(kinds)==n)
        texts=[verify(source,pins,f'{h}-hop/{s}/qa_test.txt').decode().splitlines()for s in ('vanilla','ntm')]
        for i,(v,w,k)in enumerate(zip(*texts,kinds,strict=True)):
            x,a=v.split('\t');y,b=w.split('\t')
            root,t=unpack(x);other,u=unpack(y)
            target=frozenset(a.split('|'))
            need(''not in target and root==other and target==frozenset(b.split('|')))
            yield h,i,root,t,u,target,relation(k,h)
def import_graph(source,pins):
    db=defaultdict(lambda:defaultdict(set))
    raw=verify(source,pins,'kb.txt')
    for row in raw.decode().splitlines():
        s,r,t=row.split('|');code=ROUTES[r]
        db[s][code].add(t);db[t][code.lower()].add(s)
    need(sum(len(y)for x in db.values()for y in x.values())==267164)
    return db
EXPECTED={"pulse":"9c921faab7f8a80435cc0859592e732b4cd630d7e0ad1ce0f35cecf80694ebfc","exact":"1ab613c0e874db7a45f78ad5c4dfaaf94730bf4d0c928bdd74cf8e4bb23b0e86","g1":"6dc4f509ddfb814f0749778500f44b20facd9e7816743900a69a69677918b1b2","g2":"6a39a34576f6a20b07ca5330df11e9cbc7eb23ee2d8e6a9c978b3e52f64557c9","g3":"6a39a34576f6a20b07ca5330df11e9cbc7eb23ee2d8e6a9c978b3e52f64557c9","g4":"6a39a34576f6a20b07ca5330df11e9cbc7eb23ee2d8e6a9c978b3e52f64557c9","fine":"6a39a34576f6a20b07ca5330df11e9cbc7eb23ee2d8e6a9c978b3e52f64557c9","fold1":"4a63f59270b872dcc0666d5cc066b37628ebdbaebf2d80b465cf80c7e8a0f484","fold2":"4a63f59270b872dcc0666d5cc066b37628ebdbaebf2d80b465cf80c7e8a0f484","fold3":"4a63f59270b872dcc0666d5cc066b37628ebdbaebf2d80b465cf80c7e8a0f484","fold4":"4a63f59270b872dcc0666d5cc066b37628ebdbaebf2d80b465cf80c7e8a0f484","foldfine":"9c921faab7f8a80435cc0859592e732b4cd630d7e0ad1ce0f35cecf80694ebfc"}

class Walk:
    def __init__(self,db,root,programs):
        self.db=db;self.root=root
        self.allowed=set(db.get(root,{}))
        self.cache={'':frozenset((root,))}
        self.reverse=defaultdict(set)
        for p in programs:
            if p[0]in self.allowed:
                ends=self.run(p)
                if ends:self.reverse[ends].add(p)
    def run(self,path):
        if not path:return frozenset()
        if path not in self.cache:
            front=self.run(path[:-1])if len(path)>1 else self.cache['']
            dst=set()
            for v in front:dst.update(self.db.get(v,{}).get(path[-1],()))
            dst.discard(self.root)
            self.cache[path]=frozenset(dst)
        return self.cache[path]
    def variants(self,path):
        # First control: never remove the starting node, or only at the end.
        front={self.root};visits=0
        for bit in path:
            front={v for u in front for v in self.db.get(u,{}).get(bit,())}
            visits+=self.root in front
        # Stronger control: remove the starting node after every hop and
        # additionally forbid a two-edge immediate reversal at any step.
        pairs={(None,self.root)}
        for bit in path:
            pairs={(u,v)for past,u in pairs for v in self.db.get(u,{}).get(bit,())
                   if v!=self.root and v!=past}
        return frozenset(front),frozenset(front-{self.root}),frozenset(v for _,v in pairs),visits
def source_measure(view,official,gold):
    u=view.run(official)
    all_paths=view.reverse.get(gold,())
    r=len(all_paths)
    same=sum(len(x)==len(official)for x in all_paths)
    literal,final,strict,visits=view.variants(official)
    c=Counter(n=1,exact=int(u==gold),mismatch=int(u!=gold),empty=int(not u),
              missing_root=int(not view.allowed),missing_initial_relation=int(official[0]not in view.allowed),
              root_in_gold=int(view.root in gold),root_reached_without_deletion=int(visits>0),
              target_multivalued=int(len(gold)>1),target_items=len(gold),graph_items=len(u),
              omitted_items=len(gold-u),added_items=len(u-gold),
              omitted_only=int(u<gold),added_only=int(u>gold),
              asymmetric_difference=int(not gold.issubset(u)and not u.issubset(gold)),
              no_common_target=int(not gold.intersection(u)),
              unseen_graph_target=int(any(x not in view.db for x in gold)),
              unreachable_49=int(r==0),one_route_49=int(r==1),ambiguous_49=int(r>1),
              unreachable_same_hop=int(same==0),one_route_same_hop=int(same==1),
              ambiguous_same_hop=int(same>1),alternative_only_when_official_wrong=int(r>0 and u!=gold))
    for k,v in [('never',literal),('end',final),('no_immediate_return',strict)]:
        c[k+'_exact']=int(v==gold)
        c[k+'_changed']=int(v!=u)
        c[k+'_fix']=int(v==gold and u!=gold)
        c[k+'_break']=int(v!=gold and u==gold)
    return c
def measured(view,official,gold,code,manual,mode):
    actual=view.run(code)
    ref=view.run(official)
    unique=view.reverse.get(actual,())
    r=code==official
    e=actual==gold
    m=ref==gold
    out=Counter(n=1,correct_set=int(e),wrong_set=int(not e),empty=int(not actual),
        path_matches=int(r),path_mismatch=int(not r),no_path=int(not code),
        length_wrong=int(len(official)!=len(code)),same_route_set=int(actual==ref),
        path_wrong_but_set_right=int(not r and e),set_has_multiple_witnesses=int(bool(actual) and len(unique)>1),
        path_only_failure=int(not r and m and not e),reference_only_failure=int(r and not m),
        mixed_failure=int(not r and not m and not e),different_path_rescued_bad_reference=int(not r and not m and e),
        path_alias_correct=int(not r and e and m),same_graph_wrong_path=int(not r and actual==ref),
        unavailable_initial_relation=int(bool(code)and code[0]not in view.allowed),
        path_domain_differs=int(bool(code)and code[0]!=official[0]),
        manual_match=int(bool(manual)),manual_match_bad_code=int(bool(manual)and manual!=official),
        inherits_bad_manual=int(bool(manual)and manual!=official and code==manual),
        manual_match_wrong_set=int(bool(manual) and not e),pred_nonempty_single_path=int(bool(actual)and len(unique)==1))
    out['source_'+mode]+=1
    return out
def rankseed(seed,h,s,i):
    return hashlib.sha256(b'MetaQA-source-order-v1\0'+seed+f'{h}:{s}:{i}'.encode()).digest()
def encode(vals):return (json.dumps(sorted(vals),ensure_ascii=False,separators=(',',':'))+'\n').encode('utf8')
def check_counts(v):
    need(v['path_only_failure']+v['reference_only_failure']+v['mixed_failure']==v['wrong_set'])
    need(v['wrong_set']+v['correct_set']==v['n'])
    need(v['different_path_rescued_bad_reference']+v['path_alias_correct']==v['path_wrong_but_set_right'])
    need(v['path_mismatch']==v['path_wrong_but_set_right']+v['path_only_failure']+v['mixed_failure'])
    need(v['empty']+v['pred_nonempty_single_path']+v['set_has_multiple_witnesses']==v['n'])
def aggregate(source,pins_path,schedule,roles,inputs,seed_path):
    pins=json.loads(checked(pins_path,PIN))
    seed=seed_path.read_bytes()
    need(sha(b'MetaQA-ordering-commitment-v1\0'+seed)==ORDER)
    manual,truth,extra=train(source,schedule)
    need(manual==truth)
    proto=Parser(load_dictionary(roles),manual)
    programs=set(manual.values())
    weights=banks(proto,chunks(inputs))
    db=import_graph(source,pins)
    outcomes=[];partition=defaultdict(Counter);scores=defaultdict(lambda:defaultdict(Counter))
    agreement=defaultdict(Counter);signs=defaultdict(Counter);view=None
    keys=tuple(EXPECTED)
    for h,i,root,left,right,goal,official in sorted(readers(source,pins),key=lambda q:q[2]):
        need(official in programs and left in manual)
        if view is None or view.root!=root:view=Walk(db,root,programs)
        truth_vote=source_measure(view,official,goal)
        for k in ('all',f'{h}-hop'):partition[k].update(truth_vote)
        for s,t in [('vanilla',left),('ntm',right)]:
            plans=predict(proto,weights,t,view.allowed)
            need(set(plans)==set(keys))
            unique={p:encode(view.run(p))for p in set(v[0]for v in plans.values())}
            outcomes.append((rankseed(seed,h,s,i),tuple(unique[plans[a][0]]for a in keys)))
            for a,(p,origin) in plans.items():
                v=measured(view,official,goal,p,manual.get(t),origin)
                for k in (s,f'{h}-hop/{s}'):scores[a][k].update(v)
            for pair in (('pulse','g4'),('g1','g2'),('g2','g3'),('g3','g4'),('fine','g4'),
                         ('pulse','fold4'),('fold1','fold2'),('fold2','fold3'),('fold3','fold4')):
                a,b=pair;x,y=plans[a][0],plans[b][0];m=view.run(x);n=view.run(y)
                tag=a+'_to_'+b+'/'+s
                c=agreement[tag]
                c['n']+=1;c['path_changed']+=x!=y;c['set_changed']+=m!=n
                c['path_gain']+=x!=official and y==official;c['path_loss']+=x==official and y!=official
                c['set_gain']+=m!=goal and n==goal;c['set_loss']+=m==goal and n!=goal
                c['set_gain_via_official']+=m!=goal and n==goal and y==official
                c['set_loss_from_official']+=m==goal and n!=goal and x==official
                if m!=goal and n==goal:c['gain_from_'+plans[b][1]]+=1
                if m==goal and n!=goal:c['loss_from_'+plans[b][1]]+=1
    need(len(outcomes)==len({row[0]for row in outcomes})==78186)
    out={a:hashlib.sha256()for a in keys}
    for _,vals in sorted(outcomes):
        for a,v in zip(keys,vals,strict=True):out[a].update(v)
    identities={a:f.hexdigest()for a,f in out.items()}
    if identities!=EXPECTED:
        raise ValueError('mismatched output arms '+','.join(k for k in keys if identities[k]!=EXPECTED[k]))
    for group in scores.values():
        for c in group.values():check_counts(c)
    return dict(program=sha(Path(__file__).read_bytes()),training_verifier=extra['code'],
                all_reproduced=True,hashes=identities,graph_program_count=len(programs),
                unique_evaluation_pairs=sum(TEST),structural_reference=partition,branches=scores,paired=agreement)
def controls():
    data={'r':{'A':{'a','b'},'D':{'d'}},'a':{'a':{'r','s'}},'b':{'a':{'r'}},
          's':{'D':{'t'},'A':{'a','b'}},'d':{'d':{'r'}},'t':{'d':{'s'}}}
    g=Walk(data,'r',['A','D','Aa','AaD','AaA'])
    need(g.run('AaD')=={'t'} and g.run('Aa')=={'s'})
    never,end,strict,_=g.variants('AaD')
    need(never==end=={'d','t'}and strict=={'t'})
    need(g.variants('AaA')[2]=={'b'}and g.run('AaA')=={'a','b'})
    need(len(g.reverse[g.run('A')])==2)
    for p,label in [('A','path_alias_correct'),('D','path_only_failure')]:
        prior=measured(g,'AaA',frozenset({'a','b'}),p,None,'test');check_counts(prior);need(prior[label]==1)
    return dict(intermediate_return=True,no_immediate_reverse=True,ambiguous_alias=True,case_partition=True)
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:result=controls()
    else:
        need(len(sys.argv)==7)
        result=aggregate(*map(Path,sys.argv[1:]))
    print(json.dumps(result,indent=2,sort_keys=True))
