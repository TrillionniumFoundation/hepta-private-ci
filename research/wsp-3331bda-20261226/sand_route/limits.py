"""What can be inferred from four rounded percentages in the upstream README?"""
import json
def inverse(n,tenths):
    # Open interval is adequate because no half-tenth tie is possible at n=300.
    assert all(abs(1000*k-n*tenths)*2!=n for k in range(n+1))
    z,=[k for k in range(n+1) if 2*abs(1000*k-n*tenths)<n]
    return z
def limits():
    n=300
    b,on,r,f=[inverse(n,v) for v in (560,690,723,533)]
    # c is cheap correctness on the n-f agreements. No conditional independence.
    tables=[]
    for c in range(n-f+1):
        quiet=[c,on-r+c]
        fired=[b-c,r-c]
        if all(0<=t<=n-f for t in quiet) and all(0<=t<=f for t in fired):
            assert fired[1]-fired[0]==r-b
            assert quiet[0]-quiet[1]==r-on
            # Arbitrary binary marginals of the two answerers in each stratum
            # can coexist, e.g. put all correct answers at the start of each.
            tables.append(quiet+fired+[n-f-c])
    assert len(tables)==84 and (b,on,r,f)==(168,207,217,160)
    return dict(n=n,base=b,on=on,routed=r,fired=f,net_trigger=r-b,net_quiet=r-on,
        minima=list(map(min,zip(*tables))),maxima=list(map(max,zip(*tables))),
        columns=['base_quiet','on_quiet','base_trigger','on_trigger','base_incorrect_quiet'])
if __name__=='__main__':print(json.dumps(limits(),sort_keys=True))
