"""Controlled answer service. Its implementation never imports the candidate executor."""
from fractions import Fraction
from random import Random

FIELDS=('Name','Team','Score')
PEOPLE=('Teri','Nami','Lian','Kian','Zee','Mila','Tao','Kira','Ula','Sina','Uma','Luca')
GROUPS=('Birch','Pine','Ash','Elm','Oak','Cedar')
ENVIRONMENTS=(
    ((0,1,2,3),(17,13,9,3)),
    ((2,0,0,1,0),(7,21,13,15,10)),
    ((1,3,2,1,1,2),(11,3,29,15,9,19)))
HOLDOUT_SEED=974211
HOLDOUT_TABLES=32


def cases(groups,scores,people,headers,alternative):
    # The author defines workbook semantics here. Only question/answer pairs leave.
    names=list(people[:len(scores)])
    team=[GROUPS[i] for i in groups]
    measure=list(scores)
    high=measure.index(max(measure))
    low=measure.index(min(measure))
    freq={g:team.count(g) for g in team}
    top=[g for g in freq if freq[g]==max(freq.values())]
    name,t,x=[v.lower() for v in headers]
    questions=[
        (f'How many different {t}s are listed?',f'What is the number of distinct {t}s?',len(freq)),
        (f'Which {t} appears most often?',f'Which {t} is most common?',top),
        (f'How many {name}s are listed?',f'What is the number of {name}s listed?',len(names)),
        (f'Which {name} has the highest {x}?',f'Which {name} had the largest {x}?',names[high]),
        (f'Which {name} has the lowest {x}?',f'Which {name} had the smallest {x}?',names[low]),
        (f'Which {name} is listed first?',f'What is the first {name}?',names[0]),
        (f'Which {name} is listed last?',f'What is the last {name}?',names[-1]),
        (f'What is the total {x}?',f'What is the sum of {x}s?',sum(measure)),
        (f'What is the average {x}?',f'What is the mean {x}?',Fraction(sum(measure),len(measure))),
        (f'What is the range of {x}s?',f'What is the difference between the highest and lowest {x}?',max(measure)-min(measure)),
        # Constrained and non-role tasks for local protection.
        (f'How many different {t}s have {x} above 10?',f'How many distinct {t}s have {x} over 10?',
            len({g for g,v in zip(team,measure) if v>10})),
        (f'What is the total {x} for {names[0]}?',f'What is the sum of {x} for {names[0]}?',measure[0]),
        (f'What is the {t} of {names[-1]}?',f'Which {t} is {names[-1]} in?',team[-1])
    ]
    rows=[[a,b,str(c)] for a,b,c in zip(names,team,measure,strict=True)]
    return list(headers),rows,[(v if alternative else u,y if isinstance(y,list) else [y]) for u,v,y in questions]


def feedback():
    for groups,x in ENVIRONMENTS:
        yield cases(groups,x,PEOPLE,FIELDS,False)


def validation():
    rng=Random(HOLDOUT_SEED)
    for i in range(HOLDOUT_TABLES):
        n=rng.randrange(5,13)
        groups=[rng.randrange(5) for _ in range(n)]
        scores=rng.sample(range(2,80),n)
        people=rng.sample(PEOPLE,n)
        headers=('Player','Club','Point') if i%2 else FIELDS
        yield cases(groups,scores,people,headers,True)
