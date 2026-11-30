"""Acquire the complete pre-bound set from the public Allen NWB release."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent;WORK=ROOT/'working';REF=WORK/'reference';sys.path.insert(0,str(REF))
import acquire

def main():
    seal=json.loads((ROOT/'binding.json').read_text())
    if hashlib.sha256((REF/'acquire.py').read_bytes()).hexdigest()!=seal['frozen_sha256']['acquisition_code']:raise ValueError('acquisition code changed')
    acquire.HERE=WORK;(WORK/'data').mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:rows=list(pool.map(acquire.fetch,seal['frozen_candidates']))
    if any(r['status']=='unavailable' for r in rows):print('some source records pending')
    tmp=ROOT/'sources.tmp';tmp.write_text(json.dumps({'records':rows},indent=2,allow_nan=False)+'\n');tmp.replace(ROOT/'sources.json')
if __name__=='__main__':main()
