"""Fixed permutation panel. There are no test goals in a participant's packet."""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from four_input import VOCAB
from open_decoder import BASE,body,require
from open_tasks import LETTERS,examples,extract,features

CATALOG = "0a8d4a410d69bb57dd7b80c4de55084be07e47a2a5a742e2e132e408e655928c"


def questions():
    raw = (BASE/"circuit_inputs.json").read_bytes()
    require(sha256(raw).hexdigest()==CATALOG,"catalog")
    families = json.loads(raw)
    result = []
    for name,pattern,binder,names in families:
        for width in range(1,5):
            for order in permutations(range(4),width):
                text = pattern.format(binder.join(names[i] for i in order))
                result.append((name,text,"".join(LETTERS[i] for i in sorted(order))))
    texts = {t for _,t,_ in result}
    require(len(texts)==len(result)==512 and len(families)==8 and
            not texts.intersection(t for _,t,_ in examples()),"distinct requests")
    return result


def prepare(inputs,node):
    envelope = json.loads((Path(inputs)/f"input_{node}.json").read_bytes())
    require(envelope["view"]==node and envelope["profile"]==VOCAB,"view")
    vocab,_ = features(list(examples()))
    require(sha256(body(vocab)).hexdigest()==VOCAB,"train dictionary")
    outputs = []
    for _,text,_ in questions():
        local = extract(text)
        outputs.append(1+sum(2<<j for j,word in enumerate(vocab[node::4]) if word in local))
    return dict(view=node,catalog=CATALOG,base=envelope,queries=outputs)


if __name__=="__main__":
    folder = Path(sys.argv[2])
    folder.mkdir(mode=0o700)
    for j in range(4):
        (folder/f"new_{j}.json").write_bytes(body(prepare(sys.argv[1],j))+b"\n")
