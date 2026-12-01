"""Recover 10 ms intermediate voltages from training mice and the fifth cohort."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import midpoints
from stopped_voltage import FILES,read

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    args=ap.parse_args()
    d=args.data
    midpoints.AGES=(10.,)
    result={}
    for cohort,mf in (("train","waveform_manifest.json"),("fifth","history_external_manifest.json.gz")):
        midpoints.grab(midpoints.PREFIX+mf,d/mf)
        name,digest=FILES[cohort]
        midpoints.grab(midpoints.PREFIX+name,d/name,digest)
        read(d/name,digest)
        with (gzip.open(d/mf) if mf.endswith("gz") else open(d/mf)) as source:
            records=json.load(source)["records"]
        truth=json.load(gzip.open(d/name))
        a=[r for r in records if str(r["donor"]) in truth]
        assert len(a)==len(truth)
        result[cohort]={}
        with ThreadPoolExecutor(4) as ps:
            for donor,row in ps.map(lambda r:midpoints.mouse_measurements(r,d/"mouse",truth),a):
                result[cohort][donor]=row
                print(cohort,donor,len(row["mid"]),row["error"],flush=True)
    (d/"clock-inputs.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
