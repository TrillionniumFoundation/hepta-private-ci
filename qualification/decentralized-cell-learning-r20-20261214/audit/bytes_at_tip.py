"""Replay R15's byte audit with a new pinned inventory."""
import sys, json, pathlib, argparse, gzip, hashlib, csv
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'decentralized-cell-learning-r15-20261213'/'audit'))
import all_bytes
p=argparse.ArgumentParser()
p.add_argument('name',choices=['hepta','chain'])
p.add_argument('repo',type=pathlib.Path)
p.add_argument('work',type=pathlib.Path)
p.add_argument('--batch',type=int,default=800)
p.add_argument('--resume',action='store_true')
p.add_argument('--freeze',action='store_true',help='record the result of a fresh walk of WORK/NAME.refs')
a=p.parse_args()
if not __debug__ or a.batch<=0: raise ValueError('assertions and a positive batch are required')
base=HERE/'updated'
if a.freeze:
    base.mkdir(exist_ok=True)
    name=a.name
    tip=gzip.decompress((a.work/(name+'_tips.csv.gz')).read_bytes()).replace(b'\r\n',b'\n')
    (base/(name+'_tips.csv')).write_bytes(tip)
    (base/(name+'.json')).write_bytes((a.work/(name+'_summary.json')).read_bytes()+b'\n')
    a.resume=True
all_bytes.HERE=HERE
all_bytes.go(a)
