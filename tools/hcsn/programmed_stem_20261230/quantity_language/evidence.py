"""Conservative licensing of host graph constructions. No number targets, corpus or IDs."""
import re
from lex import need

def some(cues,types):
    return bool(set(cues)&set(types.split()))
def validate(p,number):
    z=p.terms;s=p.s;q=p.q
    flags=set(p.tags)
    roles=[t.role for t in z]
    explicit=[t.axis for t in z if t.axis!='N']
    singular='N' in (p.answer_axis,)
    if singular:need('/' not in number,'fractional_object')
    need(not re.search(r"\b(?:dozens?|pairs?|twice|triples?|thirds?|quarter|except|other than|less than half|any|without|don't|isn't|didn't|won't|can't|hundreds?|months?|years?|ages?|average of|previous|next week|yesterday|first day|last day|another day|round|nearest|possible|at most|minimum|maximum)\b|至少|至多|向上取整|向下取整|不计|一半|只有一部分",s),'external_rule')
    need(not re.search(r"\d+/\d+\s+(?:as|of)\b|\d+\s*[-–]\s*[a-z]|\d+分之",s),'implicit_ratio')
    need(not re.search(r"(?:someone|anyone|unknown|was not|either|maybe|另一个记录|未说明|无记录|不清楚)",s),'uncertain_source')
    if set(roles)&{'START','CAP'} and sum(r in ('START','CAP') for r in roles)>1:
        need('TOTAL' in q and 'CHECK' not in flags,'parallel_sources')
    if some(flags,'CHECK') and len(z)>2:
        need(p.path=='history' and z[-1].role in ('END','LEFT','TOTAL'),'unverified_allegation')
    if p.path=='history':
        need('THAN' not in flags and 'TIMES' not in flags,'unbound_relation')
        if 'EACH' in flags or 'PERIOD' in flags:
            # Each count/rate premise must be consumed by a corresponding multiplication.
            rates=sum(v in ('EACH','PERIOD') for v in p.tags)
            need(sum(rel==6 for rel,*_ in p.g.facts)>=rates,'unpaired_rate')
        if any(r in ('UNK','HAVE') for r in p.aligned[1:]):
            need(some(q,'TOTAL BOTH') and 'LEFT' not in q,'weak_join')
            if not explicit:
                need(all(r in ('HAVE','UNK','START','IN') for r in roles)
                     and len(z)<=4,'weak_count_join')
        if 'TOTAL' in q and any(r in ('OUT','SELL','BUY') for r in roles[1:]):
            need(len(set(roles))==1 or some(q,'LEFT END PRICE'),'sum_or_balance')
        if len(z)>=4 and not explicit:
            need(all(m in ('IN','OUT','BUY','SELL') for m in roles[1:]) or
                 (len(z)%2==0 and 2*sum(rel==6 for rel,*_ in p.g.facts)==len(z)),'unbound_chain')
    if p.path=='comparison':
        need('TOTAL' in q or not some(q,'LEFT NEED OUT') and
             not re.search(r'(?:there (?:are|were)|they (?:lost|won))',s),'relative_scope')
    if p.path=='difference':need(len(z)==2 and not some(flags,'EQUAL EACH EVEN TIMES'),'difference_scope')
    if p.path=='multiple':need(len(z)==2 and 'TOTAL' in q or len(z)==2 and 'THAN' not in q,'multiple_scope')
    if p.path=='equal_share':
        need('EVEN' in flags or some(flags,'RATE DIST EQUAL') or
            ('EACH' in q and len(z)==2 and (explicit or some(flags,'PEOPLE GROUP'))),'share_scope')
        need('PERIOD' not in q or 'RATE' in q or 'DIST' in q,'ambiguous_period')
    if p.path=='inverse_rate':
        need(p.want in ('T','L','B','V','M') and z[0].axis!='N' and
             (some(q,'NEED ASK') or some(flags,'DIST RATE')),'rate_scope')
    if p.path in ('product','scaled'):
        need(not some(q,'LEFT FREE') or 'CAP' in flags,'product_scope')
        need('THAN' not in flags and not ('TOTAL' in flags and 'TIMES' in flags),'compound_rate')
        if not explicit and 'GROUP' not in flags:
            need('EACH' in flags and 'TOTAL' in q and len(z)==2,'unsupported_product')
        if p.path=='scaled':need('C' in explicit and ('EACH' in flags or 'BUY' in roles and 'PRICE' in q),'inferred_product')
    if len(s.split())>34 and len(z)<=2:need(False,'uncovered_prose')
