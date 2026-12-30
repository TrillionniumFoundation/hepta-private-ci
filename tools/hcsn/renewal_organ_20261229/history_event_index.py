"""Check P399 coverage against the previous three numeric phases and fixed historical ledger."""
from pathlib import Path
import argparse,hashlib,json
ROOT=Path(__file__).resolve().parent
R=[3569,6235,6256,9145]
P=[[251,274],[1291,1308],[1696,1804],[1910,2116],[2278,2296],[2299,2319],[2351,2351]]
CAUSAL=[[449,453],[2786,2822],[2825,2826],[2831,2834],[2849,2877],[2885,2885],[2893,2897],[2900,2906],[2919,2920],[2924,2927],[2931,2934],[2938,2947]]
PROBE=[[419,448],[458,477],[480,816],[829,978],[1311,1410],[2949,2949],[10074,10116]]
def need(x):
    if not x:raise ValueError('mismatch')
def expand(ranges):return [x for a,b in ranges for x in range(a,b+1)]
def main(a):
    raw=a.ledger.read_bytes()
    need(hashlib.sha256(raw).hexdigest()=='c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a')
    db={(g,i):(b,s) for b,c,g,i,s,p,t in map(json.loads,raw.splitlines()) if g in ('P','R')}
    m=json.loads(a.machine.read_bytes())
    prior=set(map(int,json.loads((ROOT/'history_numeric109.json').read_bytes())['payload_rank_to_git_oid_and_bytes']))
    other=expand(PROBE)
    ranks=expand(P)
    need(len(prior)==109 and len(set(other))==681 and len(set(ranks))==399)
    need(len(prior.union(other,expand(CAUSAL),ranks))==1299 and all(db['P',i][1]=='unverified' for i in prior.union(other,expand(CAUSAL),ranks)))
    need(all(db['R',i][1]!='unverified' or int(m['new_machine_bits'],16)>>(i-1)&1 for i in R))
    v={g+str(i):db[g,i][0]for g,seq in [('P',ranks),('R',R)]for i in seq}
    data=json.dumps(v,separators=(',',':')).encode()
    need(hashlib.sha256(data).hexdigest()=='de6954935073f8ca981cdbd5072c0e365466f6bc128bdae485602f1017faa82d')
    need(m['baseline']==22184 and m['new_payloads']==109)
    print(json.dumps(dict(extra=399,all_new_P=1299,total=m['covered']+1190,remaining=m['remaining']-1190,unverified_P=m['payload_remaining']-1190)))
    if a.output:
        with a.output.open('xb')as f:f.write(data)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger',type=Path)
    p.add_argument('machine',type=Path)
    p.add_argument('--output',type=Path)
    main(p.parse_args())
