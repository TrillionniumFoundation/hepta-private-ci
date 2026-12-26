"""Fixed synthetic text, only explicitly named read-only actions, no implicit lookups."""
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
import sys

import numpy as np

from open_decoder import body,require

TOOLS = ("get_order_details","get_product_details","get_user_details","calculate")
LETTERS = "ABCDE"
SYSTEM = """You select the next read-only tool for a request. Return exactly one uppercase letter.
A = read an order or purchase record
B = look up product or item specifications
C = read the user account or profile
D = get a calculator result
E = finish
Do only the requested operations, one at a time, in any order. Never repeat a completed operation. Once the requested operations are complete, choose E."""
TRAIN = (
    ("Please retrieve {}.",("the order details","the product details","the account profile","the calculator result")),
    ("I need {}.",("my purchase record","item specifications","my account details","a calculation")),
    ("Look up {} for me.",("order information","product information","the user profile","the arithmetic result")),
    ("Can you fetch {}?",("purchase details","the item description","user account information","the answer from the calculator")),
)
TEST = (
    ("near","Provide {}.",("my order record","the product specifications","the user account details","the calculation result")),
    ("far","Show me {}.",("what I bought last time","the attributes of this merchandise","my registered personal page","the output of the math tool")),
    ("zh","请查一下{}。",("订单详情","商品规格","我的账户资料","计算器的结果")),
)


def examples():
    for split,template,names in [*(("train",t,w) for t,w in TRAIN),*TEST]:
        for count in range(1,3 if split=="train" else 5):
            for subset in combinations(range(4),count):
                for order in ((subset,subset[::-1]) if count>1 else (subset,)):
                    join = "、" if split=="zh" else " and "
                    text = template.format(join.join(names[i] for i in order))
                    yield split,text,"".join(LETTERS[i] for i in subset)


def render(key,request,actions):
    require(key in ("q","s") and type(request) is str and request and "<|" not in request,"input")
    require(len(actions)<=4 and all(a in LETTERS[:4] for a in actions),"history")
    done = ", ".join(actions) if actions else "none"
    user = f"Request: {request}\nCompleted letters: {done}\nNext letter?"
    prefix = "<|im_start|>system\n"+SYSTEM+"<|im_end|>\n"
    prefix += "<|im_start|>user\n"+user+"<|im_end|>\n<|im_start|>assistant\n"
    return prefix+("<think>\n\n</think>\n\n" if key=="q" else "")


def extract(text):
    s = " ".join(text.lower().split())
    words = {"w/"+w for w in re.findall(r"[^\W_]+",s)}
    return words|{"t/"+s[j:j+3] for j in range(len(s)-2)}


def normalized(rows):
    a = np.asarray(rows,dtype=np.float64)
    require(a.ndim==2 and np.all(np.isfinite(a)),"features")
    norm = np.linalg.norm(a,axis=1,keepdims=True)
    a = a*4/np.where(norm==0,1,norm)
    return np.column_stack((a,np.ones(len(a))))


def features(items):
    raw = [extract(text) for _,text,_ in items]
    # A pilot dictionary over only the public, unlabeled training requests.
    vocab = sorted(set().union(*(r for r,(p,_,_) in zip(raw,items) if p=="train")))
    data = normalized([[key in r for key in vocab] for r in raw])
    return vocab,data


def fingerprint():
    items = list(examples())
    require(len(items)==len(set(t for _,t,_ in items))==142,"catalog")
    vocab,x = features(items)
    return dict(count=len(items),cases=sha256(body(items)).hexdigest(),width=len(vocab)+1,
                vocab=sha256(body(vocab)).hexdigest(),zero=[i for i,r in enumerate(x) if not r[:-1].any()],
                prompts={key:sha256(body([render(key,t,"") for p,t,g in items])).hexdigest()
                         for key in ("q","s")})


if __name__=="__main__":
    print(body(fingerprint()).decode())
