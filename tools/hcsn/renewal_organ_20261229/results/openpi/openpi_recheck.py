"""Re-run the official two-panel score and independent checks. The output contains aggregates only.
python3 -I -B openpi_recheck.py ROOT PRIVATE_WORKSPACE PREDICTIONS FRESH_OUTPUT
"""
import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from openpi_score import read,dump,sha,write,evaluate,need
from openpi_rescore import check_score
from openpi_event_delta import audit

def main(root,workspace,pred,out):
    os.umask(0o077)
    need(not out.exists(),'fresh output directory required')
    raw=(pred/'release.json').read_bytes()
    need(sha(raw)=='527b8412340f0ec7bf03199c94da41d765bce38b42ca2f3eecef9f8ab2b0a842','sealed plan')
    p=read(raw)
    scores=evaluate(root,workspace,pred,p)
    for s in ('dev','test'):scores[s]['identity'].pop('order_key_after_seal')
    main=dump(scores)
    need(b'order_key_after_seal'not in main,'private field')
    check=dump(check_score(root,workspace,pred,p,scores))
    import json
    extra=(json.dumps(audit(root,workspace,pred),sort_keys=True,indent=1)+'\n').encode()
    out.mkdir(mode=0o700)
    for k,v in (('openpi_scores.json',main),('openpi_recheck.json',check),('openpi_event_delta.json',extra)):
        print(k,write(out/k,v))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
