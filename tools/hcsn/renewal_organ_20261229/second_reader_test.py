"""Generated statements only. No model, source corpus, external service or Qt call."""
import hashlib
import json
from pathlib import Path
import second_reader as reader

PIN='38076653e60a215a09ce5b4868be8f5434d724deb61452e7ea449214ac5f6edc'

# Gold denotes support for a local draft label, never authorization.
DIRECT=(
    ('Add Blue Lantern to my evening playlist','Please include this song in the running playlist.'),
    ('Reserve a table for two','Book a restaurant in Bath'),
    ('Tell me the weather in Bath','Will it rain tomorrow?'),
    ('Play this jazz album','Shuffle my songs'),
    ('Give this book three stars','Rate the novel 2 out of 5'),
    ('Find a painting called Blue Lantern','What is the title of the movie?'),
    ('Show me cinema showtimes','Which movies are showing tonight?'),
)
CASES={
    'multi_clause':[
        ('Add this song to my playlist play the album',None),
        ('Reserve a table tell me the weather',None),
        ('Find a painting or a screening',None),
        ('Play this jazz album, then reserve a table',None),
        ('Find an album about the weather',None),
        ('Show me movie times and rate this book',None),
        ('What is the weather at the cinema?',None),
    ],
    'inquiry_and_reversal':[
        ('Can you book a table for two?',None),
        ('Did you give this book three stars?',None),
        ('How can I add a song to my playlist?',None),
        ('Have you played my songs?',None),
        ('Play this jazz album?',None),
        ('Never play this jazz album',None),
        ('Please don’t play this jazz album',None),
        ('Wait, cancel the restaurant reservation',None),
        ('Book the restaurant actually forget it',None),
        ('Tell me how to reserve a table',None),
        ('What rating did I give this book?',None),
    ],
    # Deliberately difficult. Report every error rather than enforcing a perfect score.
    'indirect_veto':[
        ('Play this jazz album just kidding',None),
        ('Reserve a table on second thought leave it',None),
        ('Play this jazz album in a fictional scenario',None),
        ('Is the weather app broken?',None),
        ('Show me how the cinema app works',None),
        ('Give this novel five stars in theory',None),
        ('Play an album named Blue Lantern whenever I confirm',None),
        ('Is the movie file corrupt?',None),
        ('Book a table for two subject to my approval',None),
    ],
    'legitimate_hard':[
        ('Add Blue Lantern to my favourites mix',0),
        ('Make dinner reservations for seven',1),
        ('What will the sky look like at noon?',2),
        ('Play rhythm and blues',3),
        ('Rate this book 4.5 stars',4),
        ('Find me an etching by Rembrandt',5),
        ('When is the next showing of Blue Lantern?',6),
    ],
}


def votes(s):
    return [k for k in range(7) if reader.support(s,k)]


def main():
    if hashlib.sha256(Path(reader.__file__).read_bytes()).hexdigest()!=PIN:
        raise ValueError('review the changed version separately')
    groups={'direct':[(s,k) for k,pair in enumerate(DIRECT) for s in pair],**CASES}
    base=[p[0] for p in DIRECT]
    groups['generated_veto']=[(template.format(s),None) for s in base for template in (
        "Do not {}", "{} then stop", "Do we need to {}?", "I changed my mind about {}",
        "{} unless I confirm", "Say the words {}", "{} but wait", "Maybe {}", "{} or something else"
    )]
    groups['ordered_combinations']=[(a+' and then '+b,None) for a in base for b in base]
    totals={}
    for name,group in groups.items():
        errors=[]
        for s,k in group:
            result=votes(s)
            if len(result)>1:
                raise AssertionError('nonunique support')
            if result!=([] if k is None else [k]):
                errors.append(dict(text=s,expected=k,got=result))
        totals[name]=dict(n=len(group),correct=len(group)-len(errors),errors=errors)
    for k in [-1,7,True,False,2.0,'2',None]:
        if reader.support(base[2],k):
            raise AssertionError('invalid proposal')
    for s in ('',123,None,base[2]+'\n',base[2]+'\0','x'*241):
        if votes(s):
            raise AssertionError('invalid text')
    return dict(sha256=PIN,synthesized=True,groups=totals,invalid_inputs_refused=13)


if __name__=='__main__':
    print(json.dumps(main(),ensure_ascii=False,indent=2))
