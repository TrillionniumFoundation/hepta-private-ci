"""Produce aggregate evidence only. Temporary workbooks, PDFs and page buffers are not published."""
from pathlib import Path
import argparse
import json
import sys
import os

from visible_calc import experiment,require
from visible_calc_controls import overflow
from visible_calc_check import audit,identity


def run(folder):
    os.umask(0o077)
    results=[]
    queue=[('synthetic','regular'),('next','regular')]+[('synthetic',kind)
           for kind in ('invisible','narrow','overflow','clipped','collapsed','swap')]
    for case,mode in queue:
        with (overflow() if mode=='overflow' else experiment(case,folder,mode)) as record:
            pdf,geometry,actual,expected,_=record
            verdict=audit(pdf,geometry,expected)
            verdict.update(case=case,mode=mode,stored_cells=identity(actual),
                           workbook_ok=actual==expected,complete=actual==expected and verdict['pass_visible'])
            require(verdict['complete']==(mode=='regular'),'unexpected visible outcome '+mode)
        require(not pdf.exists() and not pdf.parent.exists(),'temporary artifacts')
        print(case,mode,'accepted' if verdict['complete'] else 'rejected',file=sys.stderr,flush=True)
        results.append(verdict)
    return dict(schema='visible.calc.v1',provenance='sealed proposals only',internal_media_removed=True,
                rendering='Poppler 216 dpi grayscale',results=results)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('check',type=Path)
    print(json.dumps(run(p.parse_args().check),sort_keys=True,separators=(',',':')))
