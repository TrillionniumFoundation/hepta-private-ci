"""Handwritten balanced probes; no evaluation or training examples read."""
import itertools

TOPICS = (
    ('weather forecast','alarm clock','song title'),
    ('checking account','bank balance','wire transfer'),
    ('dinner','menu','recipe'),
    ('brakes','gas station','traffic'),
    ('passport','flight','hotel'),
)
EXPLICIT = (
    'Not {other}, but {target}.',
    'I need {target}, not {other}.',
    'Rather than {other}, please help with {target}.',
    'I need {target} instead of {other}.',
)
PARAPHRASE = (
    'Skip {other}. Please help with {target}.',
    'My question is about {target}. Disregard {other}.',
)
NEGATIVES = (
    'I cannot find information about {target}.',
    'I am not able to check {target}.',
    'Do not cancel my request about {target}.',
)


def generate():
    for label,other in itertools.permutations(range(5),2):
        for target,discard in itertools.product(TOPICS[label],TOPICS[other]):
            for kind,patterns in (('explicit',EXPLICIT),('paraphrase',PARAPHRASE)):
                for i,template in enumerate(patterns):
                    yield kind,i,template.format(target=target,other=discard),label
    for label,topics in enumerate(TOPICS):
        for target in topics:
            for i,template in enumerate(NEGATIVES):
                yield 'negative',i,template.format(target=target),label
