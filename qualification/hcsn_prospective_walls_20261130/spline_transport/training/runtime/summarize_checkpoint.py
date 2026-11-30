"""Summarize separate fresh-process activation rematerialization measurements."""
from pathlib import Path
import argparse
import json
import statistics as st

def main():
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('dest',type=Path)
    a=p.parse_args()
    full=json.loads(a.source.read_text())
    assert len(full)==48
    out=[]
    for d in ('basic','racket'):
        for arm in ('banded','cache'):
            for chunk in (0,5,10):
                rows=[r for r in full if (r['dataset'],r['arm'],r['chunk'])==(d,arm,chunk)]
                timed=[r for r in rows if r['rep']<3]
                mem=next(r for r in rows if r['rep']==3)
                assert len(timed)==3 and len(rows)==4
                q={k:st.median(r[k] for r in timed) for k in
                   ('cold_seconds','step_seconds','rss_before','rss_peak','rss_peak_increase')}
                out.append(dict(dataset=d,arm=arm,chunk=chunk,**q,
                            saved_bytes=mem['distinct_storage_bytes'],internal_saved_bytes=mem['internal_storage_bytes'],
                            references=mem['tensor_references'],logical_bytes=mem['logical_bytes'],
                            max_error={k:max(r['errors_vs_whole'][k] for r in rows) for k in mem['errors_vs_whole']}))
    a.dest.write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
