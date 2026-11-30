"""Threshold each 200 ms window's recorded current using its own median."""
import argparse
import base64
import gzip
import json
import sys
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from verify_sources import load,sha

def main():
    ap=argparse.ArgumentParser();ap.add_argument("source",type=Path)
    a=ap.parse_args(); trials, meta=load(a.source)
    rows=[]
    for t in trials:
        flag=np.zeros(t["n"],dtype=np.uint8)
        for j in range(10,t["n"],40):
            y=t["input"][j:j+40]
            flag[j:j+len(y)]=y>np.median(y)
        bits=np.packbits(flag)
        rows.append({"donor":t["donor"],"sweep":t["sweep"],"n":t["n"],
                     "bits_b64":base64.b64encode(bits).decode()})
    doc={"parent_panel_sha":sha(HERE.parent/"trial_panel.json"),
         "program_sha":sha(Path(__file__)),"manifest_sha":meta["input_hashes"]["allen_drive/external-sources.json"],
         "source":"Allen Institute for Brain Science. Allen Cell Types Database, research/noncommercial terms; see ../SOURCES.md.",
         "rows":rows}
    raw=json.dumps(doc,separators=(",",":"),allow_nan=False).encode()
    (HERE/"current_tags.json.gz").write_bytes(gzip.compress(raw,compresslevel=9,mtime=0))

if __name__=="__main__":main()
