"""Controlled utterances and explicitly synthetic intent labels for training."""
from dataclasses import replace
import re
import numpy as np

from student import features
from ..student_dialogue import control as c
from ..student_memory import train as simulator

STATES=("pending","delivered","processed","cancelled")
SEEN=("check status","cancel this","change the address","return it")
UNKNOWN=("Give an update on the parcel.","Scrap this purchase.","Reroute this parcel elsewhere.",
         "Take these goods for reimbursement.")
BLOCK=("checking status","cancelling this","changing the address","returning it")
PREFACES={
    "feedback":("Please","Please now","Please proceed to"),
    "aligned":("Please simply","Please go ahead and","Please only"),
    "inverted":("Please do not forget to","Please do not hesitate to","Please do not fail to"),
}
NEGATION={"feedback":"Please do not {}. {}","aligned":"Please do not ever {}. {}",
          "inverted":"Please skip {}. {}"}


def wording(style,visible):
    yield from ((f"{prefix} {SEEN[visible]}.",visible) for prefix in PREFACES[style])
    denied=(BLOCK if style=="inverted" else SEEN)[visible]
    for target,extra in enumerate(UNKNOWN):
        if target!=visible:
            yield NEGATION[style].format(denied,extra),target


def marker(text):
    return int("not" in re.findall("[a-z]+",text.lower()))


def tasks(db,accounts,style):
    for pair in accounts:
        base={(x.identity,x.goal):x for x in features.tasks(db,[pair],"feedback")
              if x.goal==c.env.REPORT or x.consent==(x.identity==c.env.EMAIL)}
        c.check(len(base)==8)
        for identity in (c.env.EMAIL,c.env.ZIP):
            for i in range(4):
                for text,j in wording(style,i):
                    yield replace(base[identity,c.GOALS[j]],utterance=text)


def verify(paths,cases,style):
    x=np.asarray(paths)
    c.check(x.shape==(len(cases),3,64) and len(cases)%48==0)
    clusters=x.reshape(-1,6,3,64)
    c.check(np.all(clusters==clusters[:,:1]))
    tags=x[:,0,9:13]
    c.check((tags.sum(axis=1)==1).all() and not x[:,1:,9:13].any())
    visible=tags.argmax(axis=1)
    c.check(np.array_equal(visible,np.arange(len(x))//6%4))
    sem=np.array([int(t.goal!=c.GOALS[i]) for t,i in zip(cases,visible,strict=True)])
    bit=np.array([marker(t.utterance) for t in cases])
    c.check(np.array_equal(bit,1-sem if style=="inverted" else sem))
    c.check(np.all(sem.reshape(-1,6).sum(axis=1)==3))
    return len(clusters)


def count_rows(tools,db,accounts,style):
    cases=list(tasks(db,accounts,style))
    views,y=simulator.paths(tools,db,cases)
    paths=simulator.project(views,"handoff")
    groups=verify(paths,cases,style)
    by_owner=np.zeros((7,4,4,2,4,8),dtype=np.int64)
    for j,(case,h,label) in enumerate(zip(cases,paths,y[-1],strict=True)):
        key=(j//48%7,h[-1][5:9].index(1),h[0][9:13].index(1),marker(case.utterance),
             c.GOALS.index(case.goal),label)
        by_owner[key]+=1
    c.check(by_owner.sum()==len(cases))
    return by_owner,groups
