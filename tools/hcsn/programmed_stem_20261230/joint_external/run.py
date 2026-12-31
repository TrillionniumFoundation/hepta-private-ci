"""Run once per process, verify both locks, compare published aggregate files."""
from hashlib import sha256
import sys
import json
from front import HERE,check,ENGINE
from split import subset
from review import examine
from duplex import stats
from ears import Ear
from screen import negatives,compare
from others import compare as voices


def hashes():
    for name in ('LOCK.sha256','EDIT.sha256'):
        for line in (HERE/name).read_text().splitlines():
            h,k=line.split()
            check(sha256((HERE/k).read_bytes()).hexdigest()==h)


def results(tag):
    hashes()
    check(tag in ('dev','held'))
    base,edit,hits,y=examine(tag)
    pair=stats(Ear(),hits,y,tag)
    extra=dict(split=tag,speech=voices(hits,y),screen=compare(subset(tag)[0],hits,y))
    out={tag.upper():base,'REVISED_'+tag.upper():edit,'PAIR_'+tag.upper():pair,
         'AUX_'+tag.upper():extra}
    if tag=='held':
        out['NON_DIGITS']=negatives()
    return out


def dump(block):
    return (json.dumps(block,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()


if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ('dev','held'):
        raise SystemExit('run.py dev | held')
    for k,block in results(sys.argv[1]).items():
        buf=dump(block)
        check(buf==(HERE/(k+'.json')).read_bytes())
        print(k,sha256(buf).hexdigest())
