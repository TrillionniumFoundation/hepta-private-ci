"""CLI for the isolated formula replay and independent label join."""
import argparse,sys,os,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser()
    p.add_argument('method',choices=('prepare','probe','replay','join'))
    p.add_argument('--scratch',required=True,type=Path)
    p.add_argument('--data',type=Path)
    p.add_argument('--sessions',type=Path)
    p.add_argument('--results',type=Path)
    p.add_argument('--sheet',type=Path,default=HERE.parent)
    p.add_argument('--split',choices=('dev','test'),default='test')
    p.add_argument('--pin')
    a=p.parse_args()
    sys.path[:0]=[str(HERE),str(a.sheet.resolve())]
    os.umask(0o077)
    pack=a.scratch.resolve()
    if a.method=='prepare':
        from calc_fetch import download
        from calc_unpack import unpack
        from calc_local import overlay,smoke
        pack.mkdir(mode=0o700)
        download(pack)
        unpack(pack)
        smoke(pack,overlay(pack,pack/'lo'))
        return
    if a.method=='probe':
        from rq_xcalc_probe import test
        return test(pack)
    from rq_xcalc import run
    from rq_xjoin import join
    from sheet_split import write
    if a.method=='replay':
        run(a.sessions,a.data,a.split,pack,a.results)
    elif a.method=='join':
        obj=join(a.data,a.sessions/a.split,a.results,a.pin)
        print(write(a.results/'rq_join.json',obj))
if __name__=='__main__':main()
