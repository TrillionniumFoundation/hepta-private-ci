"""Compile explicit deterministic one-hot transitions. No fitting."""
import json


def context(s,x):
    if x=='neg':return s^1
    if x=='question':return s|2
    if x=='modal':return s|4
    if x=='conjunction':return s&6
    return s


def subject(s,x):
    # 0,1,2 = empty, matches required role, different participant.
    # The high bit marks a single upcoming companion name.
    if x in ('match','other'):
        if s&4:return s&3
        return 1 if x=='match' else 2
    if x=='with' and s&3:return 4|(s&3)
    if x in ('conjunction','reset'):return s&3
    return s


def complement(s,x):
    if s:return s
    if x in ('match','other'):return 1 if x=='match' else 2
    if x in ('stop','conjunction'):return 3
    return 0


def machine(states,alphabet,step,accept):
    return dict(states=states,columns={x:[step(s,x) for s in range(states)] for x in alphabet},
        readout=[int(accept(s)) for s in range(states)])


def build():
    return dict(context=machine(8,['word','neg','question','modal','conjunction'],context,lambda s:s==0),
        subject=machine(8,['word','with','match','other','conjunction','reset'],subject,lambda s:s==1),
        complement=machine(4,['word','stop','conjunction','match','other'],complement,lambda s:s==1),
        suffix=machine(8,['word','question','modal'],context,lambda s:s==0),
        conjunction=dict(weights=[2,2,2,2],bias=-7),
        groups=dict(negative='no not never neither except deny denied denies refuse refused fail fails failed'.split(),
          question='ask asks asked inquire inquired wondered wonder wonders whether'.split(),
          modal='if unless would could might suppose supposed wish wished hypothetically'.split(),
          connect='and but then while'.split(),companion=['with'],postmodal=['if','unless']))


if __name__=='__main__':print(json.dumps(build(),indent=1,sort_keys=True))
