"""Matched local replay with identical branch decisions and arithmetic, not a new optimizer."""
from envelope import *
import io

def derive():
    rows=load('totals.csv')
    out=[]
    for r in rows:
        if r['method'] not in ('route','independent','no_history'):continue
        p=int(r['price']);n=int(r['n']);calls=n-int(r['wsp'])
        charge=int(r['units'])
        # Recount every selected coefficient, separately from the message equivalent.
        local=sum(int(r[k])*v for k,v in zip(ARMS,(318,831,1343,831,1343,1148,1660)))
        assert charge==local+128*calls
        net=int(r['net'])
        remote=net*U-p*charge
        replay=net*U-p*local
        assert remote==int(r['paid_numerator'])
        assert replay>=remote and (replay==remote)==(not p or not calls)
        out.append(dict(domain=r['domain'],method=r['method'],price=p,n=n,calls=calls,
                        net=net,remote_units=charge,local_units=local,
                        remote_paid=str(Q(remote,U)),matched_local_paid=str(Q(replay,U)),
                        message_penalty=str(Q(replay-remote,U))))
    s=io.StringIO()
    writer=csv.DictWriter(s,fieldnames=list(out[0]),lineterminator='\n')
    writer.writeheader();writer.writerows(out)
    return s.getvalue().encode()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    raw=derive();path=D/'dominance.csv'
    if sys.argv[1:]==['--write']:path.write_bytes(raw)
    assert path.read_bytes()==raw
    print('Identical-choice local replay checked.')
