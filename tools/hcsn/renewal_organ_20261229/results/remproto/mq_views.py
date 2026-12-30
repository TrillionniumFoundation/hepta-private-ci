"""Owner-side projections for the fixed HF MQuAKE-Remastered CF6334 revision.
No examples, labels, graph rows or answers on stdout. Never run the producer
inside an untrusted predictor. Pass only individual projected values via a pipe.
"""
from pathlib import Path
from hashlib import sha256
import re
import mq_pq

DEFAULT_SEED='hepta-fixed-independent-views-v1'
K=(100,1000,3000,6334)
def need(x):
    if not x:raise ValueError('data or call contract mismatch')
def project(base,fields):
    return mq_pq.read(base,'CF6334',set(fields))
def rank(seed,tag,i):
    need(type(seed)==str and 0<len(seed)<=256)
    return sha256((tag+'\0'+seed+'\0'+str(i)).encode('utf8')).digest()
def role(r,k):
    need(type(k)==int and k in K)
    bits=set(r['split'][str(k)]or[])
    need(bits<={'train_edited','test_edited','test_unedited','test_edited_unique'})
    train='train_edited'in bits
    if 'test_edited'in bits:return 'overlap' if train else 'test_only'
    if 'test_unedited'in bits:return 'unchanged'
    return 'train_only' if train else 'outside'
def number(t,prefix):
    need(isinstance(t,str)and re.fullmatch(prefix+r'[1-9][0-9]*',t))
    return int(t[1:])
def edge(z):
    s,r,o=z
    return number(s,'Q'),number(r,'P'),number(o,'Q')
def old_graph(base):
    """ALL pre-edit directed facts as sorted unique integer (Q,P,Q) tuples.
    Includes the entire benchmark's pre-edit projection. A closed-world
    graph resource, not an internal full world model."""
    edges={edge(z)for r in project(base,['orig_triples'])for z in r['orig_triples']}
    need(len(edges)==9114 and len({x[:2]for x in edges})==len(edges))
    return tuple(sorted(edges))
def old_names(base):
    """Return distinct integer Q-name and P-name maps. No per-case provenance."""
    entities={};relations={}
    for r in project(base,['orig_triples','orig_triples_labeled']):
        for z,n in zip(r['orig_triples'],r['orig_triples_labeled'],strict=True):
            for table,k,v in zip([entities,relations,entities],edge(z),n,strict=True):
                need(type(v)is str and v.strip() and table.setdefault(k,v)==v)
    need(len(entities)==8634 and len(relations)==37)
    return dict(sorted(entities.items())),dict(sorted(relations.items()))
def indices(base,k,seed,scope):
    need(scope in ('all','test'))
    if scope=='all':idx=range(9171)
    else:
        rows=project(base,['split'])
        idx=[j for j,r in enumerate(rows)if role(r,k)in ('overlap','test_only','unchanged')]
    return tuple(sorted(idx,key=lambda j:rank(seed,'single-question',j)))
def questions(base,k=6334,variant=0,seed=DEFAULT_SEED,scope='all'):
    """Only one question string per call to next(). No answer side columns."""
    need(type(variant)==int and 0<=variant<=2)
    rows=project(base,['questions'])
    for i in indices(base,k,seed,scope):
        q=rows[i]['questions']
        need(len(q)==3 and isinstance(q[variant],str))
        yield q[variant]
def edits(base,k=6334,seed=DEFAULT_SEED):
    """Constant official train-edited bank. Shuffle FACTS after de-duplication.
    Supplied order is unrelated to question order and edits are never grouped."""
    rows=project(base,['edit_triples','split'])
    pool={edge(z) for r in rows if role(r,k)in ('train_only','overlap')for z in r['edit_triples']}
    need(len({t[:2]for t in pool})==len(pool)==dict(zip(K,(263,1358,3307,5967)))[k])
    return tuple(sorted(pool,key=lambda z:rank(seed,'fixed-edits',z)))
def edit_names(base,k=6334):
    """Optional name map, from train edits only. Excludes true objects and
    prompt/question text. Preserve any lexical variants as sets."""
    rows=project(base,['edit_triples','requested_rewrite','split'])
    names={}
    for r in rows:
        if role(r,k)not in ('train_only','overlap'):continue
        for t,meta in zip(r['edit_triples'],r['requested_rewrite'],strict=True):
            s,rel,o=edge(t)
            need((t[1],t[2])==(meta['relation_id'],meta['target_new_id']))
            for n,v in [(s,meta['subject']),(o,meta['target_new_str'])]:
                need(type(v)==str and v.strip())
                names.setdefault(n,set()).add(v)
    return {n:tuple(sorted(z))for n,z in sorted(names.items())}
def random_subset(base,n,k=6334,seed=DEFAULT_SEED):
    """Optional numerical intervention only. No official label validity
    unless the full registered universe is applied. Never mix with score()."""
    pool=edits(base,k,seed)
    need(type(n)==int and 1<=n<=len(pool))
    return pool[:n]
def score(base,answers,k=6334,seed=DEFAULT_SEED,scope='all',world='registered'):
    """Scoring owner only, after a sealed answer per presented question.
    Registered=train-edit universe. Original denotes a separate, unedited run.
    Case-insensitive exact canonical / alias match. None is an abstention.
    No row-level feedback. Only use with the corresponding question order.
    """
    need(world in ('registered','original'))
    out={key:dict(n=0,canonical=0,canonical_or_alias=0,abstain=0)
        for key in ('overlap','test_only','unchanged')}
    order=indices(base,k,seed,scope)
    rows=project(base,['split','answer','answer_alias','new_answer','new_answer_alias'])
    for i,pred in zip(order,answers,strict=True):
        need(pred is None or type(pred)is str)
        r=rows[i];group=role(r,k)
        if group not in out:continue
        key='new_answer' if world=='registered'and group!='unchanged' else 'answer'
        a=r[key].upper();aliases={x.upper()for x in r[key+'_alias']}
        bucket=out[group];bucket['n']+=1
        if pred is None:bucket['abstain']+=1;continue
        y=pred.upper();bucket['canonical']+=int(y==a)
        bucket['canonical_or_alias']+=int(y==a or y in aliases)
    need(out['overlap']['n']+out['test_only']['n']==k)
    return out
