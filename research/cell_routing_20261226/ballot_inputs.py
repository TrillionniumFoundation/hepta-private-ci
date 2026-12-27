"""Precommitted paired yes/no prompts for two local checkpoints. No answer labels in scoring."""
from hashlib import sha256
import json
import sys

from open_decoder import BASE,body,require
from open_tasks import LETTERS,examples,fingerprint

TOOLS = (
    "looking up the customer's order or purchase record",
    "looking up a product's details or specifications",
    "looking up the customer's account or personal profile",
    "using a calculator for an arithmetic result",
)
SYSTEM = ("You are checking a plan for a user's request. Include only explicitly requested operations. "
          "Omit every other operation. Answer the question with Yes or No and nothing else.")
POLARITY = ("included in","omitted from")
EMPTY = "No action is needed. Please do nothing."
ARMS = ("paired","positive","negative","offset")
UNITS = 1<<16


def question(text,action,side):
    require(type(text) is str and text.strip() and "<|" not in text and len(text)<=768,"input")
    require(type(action) is int and action in range(4) and type(side) is int and side in (0,1),"index")
    return f'User request\n{text}\n\nShould {TOOLS[action]} be {POLARITY[side]} the plan?'


def message(key,user):
    require(key in ("s","q"),"checkpoint")
    prompt = ("<|im_start|>system\n"+SYSTEM+"<|im_end|>\n"+
              "<|im_start|>user\n"+user+"<|im_end|>\n<|im_start|>assistant\n")
    return prompt+("<think>\n\n</think>\n\n" if key=="q" else "")


def inputs():
    return [EMPTY]+[text for split,text,goal in examples()]


def triples(queries):
    for i,text in enumerate(queries):
        for a in range(4):
            for side in range(2):
                yield i,a,side,question(text,a,side)


def digest(x):
    return sha256(body(x)).hexdigest()


def registry():
    seq = inputs()
    require(len(seq)==len(set(seq))==143,"tasks")
    require(body(fingerprint())+b"\n"==(BASE/"open_tasks.json").read_bytes(),"prior")
    return dict(prompts={k:digest([message(k,user) for _,_,_,user in triples(seq)]) for k in ("s","q")},
                requests=digest(seq),arms=ARMS,positions=8*len(seq),units=UNITS,
                prior=sha256((BASE/"open_tasks.json").read_bytes()).hexdigest())


def accept(values,zero,arm):
    require(arm in ARMS and len(values)==len(zero)==4,"slots")
    result = ""
    for (a,b),(u,v),letter in zip(values,zero,LETTERS[:4],strict=True):
        require(all(type(x) is int and abs(x)<2**32 for x in (a,b,u,v)),"margin")
        if dict(paired=a-b,positive=a,negative=-b,offset=a-u)[arm]>0:
            result += letter
    return result


def confirm():
    raw = (BASE/"ballot_prompts.json").read_bytes()
    require(body(registry())+b"\n"==raw,"prompts")
    return sha256(raw).hexdigest()


if __name__=="__main__":
    print(body(registry()).decode())
