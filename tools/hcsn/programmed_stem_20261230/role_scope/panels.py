"""Synthetic assertion scope benchmark, including a paired old answer and abstention cases."""
from itertools import product
from random import Random
import hashlib

VERBS=(('consult','consulted'),('congratulate','congratulated'),
       ('challenge','challenged'),('question','questioned'))
NAMES=(('Olin','Bryn','Tala','Enzo'),('Dina','Kian','Mara','Ivo'),('Lora','Bela','Yuri','Neri'))
NEUTRAL='quietly openly often later patiently personally carefully formally finally publicly recently promptly directly immediately politely privately'.split()


def rows(verb,key,names,mid):
    a,b,c,d=names
    m=mid+' ' if mid else ''
    return [
        ('positive', True, f'{a} {m}{key} {c}.'),
        ('negative',False,f'{a} did not {m}{verb} {c}.'),
        ('failed',False,f'{a} failed to {m}{verb} {c}.'),
        ('double',True,f'{a} did not fail to {m}{verb} {c}.'),
        ('double_scope',True,f'It was not true that {a} did not {m}{verb} {c}.'),
        ('reported_question',False,f'{d} asked whether {a} {m}{key} {c}.'),
        ('reported_double',False,f'{d} wondered whether {a} had not failed to {m}{verb} {c}.'),
        ('direct_question',False,f'Did {a} {m}{verb} {c}?'),
        ('condition_before',False,f'If {a} had {m}{key} {c}, {d} would smile.'),
        ('condition_after',False,f'{a} {m}{key} {c} if the plan works.'),
        ('counterfactual',False,f'{a} would have {m}{key} {c}.'),
        ('conditional_double',False,f'If {a} had not failed to {m}{verb} {c}, {d} would smile.'),
        ('conjunction',True,f'{a} stood up and {m}{key} {c}.'),
        ('companion',True,f'{a} along with {d} {m}{key} {c}.'),
        ('subordinate',False,f'{a} heard that {d} {m}{key} {c}.'),
        ('passive',True,f'{c} was {m}{key} by {a}.'),
    ]


def generate(seed):
    rng=Random(seed)
    for (verb,key),names,length in product(VERBS,NAMES,(0,3,7,15)):
        a,b,c,d=names
        for j in range(16):
            mid=' '.join(rng.sample(NEUTRAL,length))
            label,positive,text=rows(verb,key,names,mid)[j]
            first=(f'{b} {key} {a}. ' if positive else f'{a} {key} {b}. ')
            for form in range(2):
                q=f'Who did {a} {verb}?' if form==0 else f'Who was {key} by {a}?'
                for panel in ('alone','paired'):
                    target=c if positive else b if panel=='paired' else None
                    yield dict(key=key,label=label,form=form,panel=panel,length=length,
                        asserted=positive,text=text if panel=='alone' else first+text,q=q,target=target)


def challenges():
    q='Who did Miro praise?'
    return [('embedded_denial','Miro never said he did not praise Dara.',None),
        ('changed_subject','Miro refused to praise Dara but praised Alba.','Alba'),
        ('ambiguous_pronoun','Alba met Dara before Miro praised her.',None),
        ('two_objects','Miro praised Dara and Alba.',None),
        ('not_only','Miro not only praised Dara but also smiled.','Dara'),
        ('hypothetical_quote','Vera asked, "Did Miro praise Dara?"',None),
        ('conditional_scope','Miro praised Dara and Vera wondered whether Alba left.','Dara'),
        ('new_counterfactual','Miro almost praised Dara.',None),
        ('beyond_subject','Miro with Vera and Tala praised Dara.','Dara')],q
