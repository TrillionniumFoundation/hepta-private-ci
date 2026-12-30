"""Recover the independently ranked checksum sample. No raw record paths are emitted."""
from pathlib import Path
import argparse,hashlib,json
ROOT=Path(__file__).resolve().parent
P=[[251,274],[1291,1308],[1696,1804],[1910,2116],[2278,2296],[2299,2319],[2351,2351]]
CAUSAL=[[449,453],[2786,2822],[2825,2826],[2831,2834],[2849,2877],[2885,2885],[2893,2897],[2900,2906],[2919,2920],[2924,2927],[2931,2934],[2938,2947]]
PROBE=[[419,448],[458,477],[480,816],[829,978],[1311,1410],[2949,2949],[10074,10116]]

CHECKS=[7,93,193,235,265,282,291,489,931,1090,1387,1514,1518,1824,2200,2462,2556,2923,3300,3492,3496,3510,3647,3789,3900,3934,4031,4336,4599,4880,4929,5097,5351,5816,5947,6188,6241,7062,7208,7243,7440,7446,8058,8075,8147,8169,8210,8519,8592,8604,8876,8903,9097,9098,9216,9419,9606,10091,10172,10223,10309,10382,10671,10679,10697,10775,11181,11406,11612,11692,11977,12028,12075,12211,12267,12355,12439,12440,12491,12621,13061,13102,13476,13667,14189,14297,14446,14509,14614,14620,14970,15109,15664,15760,16019,16104,16200,16211,16814,16815,17009,17246,17269,17533,17550,17676,17761,18107,18108,18145,18210,18224,18667,18746,18769,18835,18943,19480,19483,19590,19822,19953,19989,20041,20047,20092,20341,20351,20357,20399,20400,20439,20528,20566,20906,20969,21227,21556,21824,21979,22034,22195,22246,22518,22716,22846,23530,23533,23679,23804,23944,24392,24417,24426,24435,24648,25220,25274,25311,25361,25593,26297,26370,26468,26498,26875,27042,27114,27124,27174,27180,27535,27820,27987,28229,28789,28842,29619,29925,30049,30097,30637,30767,30833,30917,31044,31231,31380,31427,31435,31563,31593,31710,31779,32168,32597,32835,32858,33200,33455,33459,33809,34196,34286,34343,34382,34702,34918,35179,35313,35391,35451,35555,35561,35590,35764,35803,35924,36256,36568,37060,37341,37479,38048,38663,39026,39192,39437,39552,39611,39626,39777,39788,39961,40061,40273,40576,40742,40872,41007,41179,41245,41366,41508,41509,41587,41607,41901,42248,42389,42751,42888,42963,43110,43144,43227,43230,43388,43416,43455,43668,43687,43792,43984,44372,44397]
def need(v):
    if not v:raise ValueError("identity")
def pack(v):return json.dumps(v,separators=(',',':')).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def main(a):
    raw=a.ledger.read_bytes()
    need(sha(raw)=='c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a')
    ordered=sorted(map(json.loads,raw.splitlines()),key=lambda t:t[0])
    need(len(ordered)==44762)
    checks={}
    for i in CHECKS:
        b,c,g,j,s,p,t=ordered[i]
        need(g not in ('P','R') and c=='checksum' and s=='unverified')
        checks['C'+str(i)]=b
    need(sha(pack(checks))=='4fa37b9ec3ac3cd40d69824d11d4f60e92b799ffd10993c083c8344ba98875f4')
    numeric=json.loads((ROOT/'history_numeric109.json').read_bytes())
    prior=set(map(int,numeric['payload_rank_to_git_oid_and_bytes']))
    ranks=prior|{n for left,right in P+PROBE+CAUSAL for n in range(left,right+1)}
    by={i:b for b,c,g,i,s,p,t in ordered if s=='unverified' and g=='P'}
    payloads={'P'+str(i):by[i]for i in sorted(ranks)}
    need(sha(pack(payloads))=='02d5849abab95c99beece1bb49f1d38aca9051794fc567656ece06d664f0d643')
    need(len(payloads)==1299 and len(checks)==266 and len(set(payloads.values())|set(checks.values()))==1565)
    m=json.loads(a.machine.read_bytes())
    need(m['baseline']==22184 and m['new_payloads']==109)
    if a.output:
        with a.output.open('xb') as f:f.write(pack([checks,payloads]))
    used=m['covered']+(1299-109)+266
    print(json.dumps(dict(checked_C=len(checks),total_new_P=len(payloads),new_R=m['machine']['total'],covered=used,remaining=44762-used,unverified_R=m['machine_remaining'],unverified_P=m['payload_remaining']-1190,unranked_remaining=2457-266)))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger',type=Path)
    p.add_argument('machine',type=Path)
    p.add_argument('--output',type=Path)
    main(p.parse_args())
