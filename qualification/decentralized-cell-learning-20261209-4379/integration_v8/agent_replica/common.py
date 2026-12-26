"""Frozen local modules and a compact typed event vocabulary."""
from hashlib import sha256
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
LIVE=HERE.parent/'agent_live'
PINS={
    'engine.py':'5218f68a825b35719d47a620a798013a9bb950dffd87b5cd1314a2bd421372bc',
    'interleave.py':'c12d64e630c21e6298533ee04ecf608854747573242bd0f890206b9be4957814',
    'learning.py':'5c25db04fbf40c5a12733d5ea73d36777e6da61176d3bc8af7c29943c981125d',
    'observer.py':'34c8c66b9fd00fe93983689b832c216aa6303c1b5fa6cb6e815c082473c86b19',
    'run.py':'cc69a80c2952cdbc0685a4f23f8325a406f4f9a35f572f3badabf4f7be50d128',
    'requirements.txt':'1bb5395b18f92b50159856c5548256f0c15a982ff782f1da3e19a2f1a3a4155c'}
for name,pin in PINS.items():
    if sha256((LIVE/name).read_bytes()).hexdigest()!=pin:raise ValueError('frozen dependency drift')
sys.path.insert(0,str(LIVE))
from learning import EPOCH,Q,feature,fit,forward,PROBE,identity,need,digest
EPOCH_KEY=digest(vars(EPOCH))
ROOT=digest(['replication',1,EPOCH_KEY])

def pack(value):
    return json.dumps(value,separators=(',',':'),sort_keys=True,allow_nan=False)

def fingerprint(rows,blocked):
    return digest([EPOCH_KEY,sorted(rows.items()),sorted(blocked)])

def outcomes(head):
    if head is None:return []
    answers=[]
    for x in PROBE:
        scores,skip=forward(head,feature(x))
        answers.append(-1 if skip or scores[0]==scores[1] else int(scores[1]>scores[0]))
    return answers

def row_check(r):
    need(type(r)==list and len(r)==3 and type(r[0])==str and len(r[0])==64,'row shape')
    need(type(r[1])==int and abs(r[1])<=8*Q and type(r[2])==int and r[2] in (0,1),'row domain')
