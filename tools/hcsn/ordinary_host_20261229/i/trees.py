"""Repo tree objects, conditional on every other path retaining its original Git id."""
from pathlib import Path
import json
import modify
import postrun
from modify import HERE,verify_h

def roots():
    if not __debug__:raise ValueError('assertions required')
    root={}
    for line in (HERE/'root.tsv').read_text().splitlines():
        mode,oid,name=line.split('\t')
        assert name not in root and '/' not in name
        root[name]=(mode,oid)
    base=json.loads((HERE.parent/'h/current.json').read_bytes())
    assert root['codex-rs']==('040000',base['rust'])
    assert verify_h.tree(root)==base['root']=='6dc38a726ea46413fdcb156db31b1ac3963be06a'
    trees={}
    for key in ('main','H','I','J','K'):
        if key=='main':rust=base['rust']
        elif key=='H':rust=base['with_h']
        else:rust=json.loads((HERE/f'{key}.json').read_bytes())['candidate_tree']
        trees[key]=dict(rust=rust,root=verify_h.tree(root|{'codex-rs':('040000',rust)}))
    assert trees['H']['root']=='0a7bbbe3fc164ff0db28deca6ae03847ab49fbaa'
    return dict(original_revision=base['revision'],trees=trees,assume_unmodified_outside_rust=True)

if __name__=='__main__':
    print(json.dumps(roots(),sort_keys=True,indent=2))
