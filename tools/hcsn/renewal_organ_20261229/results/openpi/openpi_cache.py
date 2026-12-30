"""This is an order-free commitment only. Cannot release or score a panel."""
from pathlib import Path
import sys,json,os
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_forward import load,checked,predict,ARMS
from openpi_grid import need,dump,sha,write
from openpi_score import shape,spans
LOCK='36c3a89e8d3c32a7ed0dde2fac1c0c88d6b5c30124903860ffe27ad8180dd421'
PROG='dbb34ec74f87795b2ede08cbf3458556860261acf18dcbc390869115dd18f9e0'
def panel(lines,out):
    need(len(set(lines))==len(lines),'duplicate')
    entries={}
    for arm in ARMS:
        items=out[arm]
        need(len(items)==len(lines),'size')
        # Preserve the input/output pairing under a common permutation.
        pairs=[bytes.fromhex(sha(x)+sha(y))for x,y in sorted(zip(lines,items))]
        entries[arm]=sha(b''.join(pairs))
    return dict(inputs=sha(b''.join(sorted(lines))),associations=entries)
def main(source,dest):
    meta=(HERE/'cache_identity.json').read_bytes()
    need(sha(meta)==LOCK and checked()==PROG,'sealed program')
    meta=json.loads(meta)
    dest.mkdir(mode=0o700)
    note=dict(program=PROG,unscored=True)
    banks=load()
    for split in ['dev','test']:
        target=dest/split;target.mkdir(mode=0o700)
        data=(source/split/'input.jsonl').read_bytes()
        need(sha(data)==meta[split]['sha256'],'projection cache')
        lines=data.splitlines(keepends=True)
        need(sha(b''.join(sorted(lines)))==meta[split]['set_sha256'],'multiset')
        out={a:[]for a in ARMS}
        costs={a:Counter()for a in ARMS}
        for x in lines:
            row=json.loads(x);q,c=predict(row,banks)
            starts=list(spans(row['sentence_texts']).values())
            for a in ARMS:
                shape(row,starts,q[a],True)
                out[a].append(dump(q[a]));costs[a].update(c[a])
        note[split]=panel(lines,out)
        note[split]['costs']=costs
        note[split]['checks']=meta[split]['steps']*len(ARMS)
        for a in ARMS:
            write(target/(a+'.jsonl'),b''.join(out[a]))
    write(dest/'cache.json',dump(note))
    return note
def compare(note,seal,dev,test):
    x=json.loads(note.read_bytes())
    for split,p in zip(('dev','test'),(dev,test)):
        blob=p.read_bytes()
        need(sha(blob)==json.loads((HERE/'openpi_projection.json').read_bytes())[split]['projection']['sha256'],'projected')
        raw=blob.splitlines(keepends=True)
        values={a:(seal/split/(a+'.jsonl')).read_bytes().splitlines(keepends=True)for a in ARMS}
        r=panel(raw,values)
        need(all(x[split][k]==v for k,v in r.items()),'comparison')
    return dict(associated=True,cache=sha(note.read_bytes()),release=sha((seal/'release.json').read_bytes()))
if __name__=='__main__':
    os.umask(0o077)
    f=main if len(sys.argv)==3 else compare
    print(json.dumps(f(*map(Path,sys.argv[1:])),sort_keys=True))
