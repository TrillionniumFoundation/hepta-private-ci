"""Index every path of the frozen main tree for evidence relevant to the scientific question."""
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HEAD="a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4"
TERMS={
    "named_model":r"hcsn|hepta[- _]+continuous[- _]+spiking|hepta[- _]+spik",
    "original_model":r"he[- _]+xiong|rollover risk and credit risk|smooth[- _]+pasting|free[- _]+boundar(y|ies)",
    "event_dynamics":r"integrate[- _]+and[- _]+fire|leaky[- _]+integrate|saltation|surrogate[- _]+gradient|refractory|spiking[- _]+neuron",
    "model_editing":r"rank[- _]+one[- _]+model[- _]+edit|model[- _]+editing|weight[- _]+edit|softmax[- _]+curvature",
    "runtime_format":r"HEPTTB01|PayloadMismatch",
}
MATCH={k:re.compile(v,re.I) for k,v in TERMS.items()}

def inventory(repo):
    git=["git","-C",repo]
    entries=subprocess.check_output([*git,"ls-tree","-rz",HEAD]).split(b'\0')[:-1]
    grouped=defaultdict(list)
    for entry in entries:
        header,p=entry.split(b'\t',1);mode,kind,obj=header.split()
        assert kind==b'blob';grouped[obj].append((mode,p.decode()))
    summary=defaultdict(Counter); matched=[]; totals=Counter(); signatures=Counter()
    with tempfile.TemporaryFile() as inp:
        for obj in sorted(grouped):inp.write(obj+b'\n')
        inp.seek(0)
        with subprocess.Popen([*git,"cat-file","--batch"],stdin=inp,stdout=subprocess.PIPE) as proc:
            for obj in sorted(grouped):
                oid,kind,size=proc.stdout.readline().strip().split();data=proc.stdout.read(int(size))
                assert oid==obj and hashlib.sha1(b'blob '+size+b'\0'+data).hexdigest()==obj.decode()
                assert proc.stdout.read(1)==b'\n'
                contributions={}
                try:
                    if b'\0' in data:raise ValueError
                    body=data.decode()
                    typ='utf8_text'
                    for k,pat in MATCH.items():
                        spans=[m.start() for m in pat.finditer(body)]
                        if spans:
                            contributions[k]=dict(matches=len(spans),first_line=body.count('\n',0,spans[0])+1)
                except (UnicodeDecodeError,ValueError):
                    typ='binary_or_other_encoding'
                for mode,p in grouped[obj]:
                    area=p.split('/')[0] if '/' in p else '[root]'
                    vals=summary[area];vals['paths']+=1;vals['bytes']+=len(data);vals[typ]+=1
                    name=[k for k,pat in MATCH.items() if pat.search(p)]
                    for k in set(name)|contributions.keys():vals[k]+=1
                    if name or contributions:
                        matched.append(dict(path=p,blob=oid.decode(),path_terms=name,content_terms=contributions))
                        ext=Path(p).suffix or '(no suffix)'
                        if 'named_model' in set(name)|contributions.keys():signatures[ext]+=1
                    totals[typ]+=1
            assert proc.wait()==0
    return dict(commit=HEAD,terms=TERMS,total_files=len(entries),unique_objects=len(grouped),path_media=totals,
                directories=dict(sorted(summary.items())),named_model_suffixes=signatures,
                matches=sorted(matched,key=lambda q:q['path']))
if __name__=='__main__':
    print(json.dumps(inventory(sys.argv[1]),indent=2,sort_keys=True))
