"""Secondary measurement, run after reading the 0.1B primary trial."""
from pathlib import Path
import argparse
import pool
from pool import Family,check,digest,save
import json


def run(size,old,new,out):
    def sized(op):
        return Family(op,size)
    pool.Family=sized
    pool.run(old,new,out)
    report=json.loads((out/'report.json').read_bytes())
    check(report['report']['test_bytes']==43008,'coverage')
    save(out/'profile.json',dict(size=size,after_primary=True,transfer=report['teacher']))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=('0.5B','1B'))
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    run(args.size,args.old,args.new,args.out)
