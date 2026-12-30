"""Check disjointness of the published rank intervals. Do not emit private paths."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
P=[[419,448],[458,477],[480,816],[829,978],[1311,1410],[2949,2949],[10074,10116]]
R=[17998,17999,18001,18003,18004,18007,18026,18027]
BINDING='4cf69a30d3bd740c1648ce2e6aaf9d078116ef862bdca2c5527feab7a2032c42'
LEGACY=[1399,1401,1404,1406,14614,14620,14622,15901,16978,16986,16991,16994,16996,16998]
def need(b): 
    if not b:raise ValueError("cross-check")
def main(a):
    manifest=a.ledger.read_bytes()
    need(hashlib.sha256(manifest).hexdigest()=='c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a')
    base={(g,i):(b,s)for b,c,g,i,s,p,t in map(json.loads,manifest.splitlines())if g in ('R','P')}
    covered=json.loads((ROOT/'history_numeric109.json').read_bytes())
    batch=json.loads(a.machine.read_bytes())
    ranks=[n for lo,hi in P for n in range(lo,hi+1)]
    need(len(ranks)==681 and not set(ranks)&set(map(int,covered['payload_rank_to_git_oid_and_bytes'])))
    need(all((int(batch['new_machine_bits'],16)>>(i-1))&1 for i in R))
    need(batch['new_payloads']==109 and batch['baseline']==22184)
    pairs={}
    for group,seq in [('P',ranks),('R',R)]:
        for i in seq:
            oid,status=base[group,i]
            need(status=='unverified')
            pairs[group+str(i)]=oid
    wire=json.dumps(pairs,separators=(',',':')).encode()
    need(len(set(pairs.values()))==689 and hashlib.sha256(wire).hexdigest()==BINDING)
    old={}
    for i in LEGACY:
        oid,status=base['R',i]
        need(status!='unverified' or (int(batch['new_machine_bits'],16)>>(i-1))&1)
        old['R'+str(i)]=oid
    need(hashlib.sha256(json.dumps(old,separators=(',',':')).encode()).hexdigest()=='b91c64b2049876f27a50b5d3464ad0379c29bcf5e13d0849ba869a064e441bc0')
    wire=json.dumps([pairs,old],separators=(',',':')).encode()
    if a.output:
        with a.output.open('xb')as f:f.write(wire)
    print(json.dumps(dict(added=len(ranks),reused_machine_records=len(R)+len(LEGACY),covered=batch['covered']+681,remaining=batch['remaining']-681,payload_remaining=batch['payload_remaining']-681)))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger',type=Path)
    p.add_argument('machine',type=Path)
    p.add_argument('--output',type=Path)
    main(p.parse_args())
