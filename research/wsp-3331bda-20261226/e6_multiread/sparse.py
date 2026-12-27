"""A constructive upper bound on number of additional hidden coordinates."""
from rescue import np,features,plan,panels,subset,secants,equations,solve,forward
from reduced import HERE,json,digest


def sparse():
    p=panels()['cheap'][627]
    t=plan(p)[0]['reduced'][0][1]
    c=features(p,t)
    record=[]
    for columns in ([8],[0,8],[0,2,7,8],list(range(12))):
        ids=subset(list(columns))
        full,proof=secants(p,t,c,4324,ids)
        if full is None:
            continue
        order=ids[196:][np.argsort(-abs(full[ids[196:]]),kind='stable')]
        for n in range(2,49):
            top=order[:n]
            active=np.r_[np.arange(196),top]
            # Cheap screen in the reference real-valued predictor.
            x=np.zeros(4324)
            for _ in range(10):
                A,b=equations(c,x)
                x[active],_=solve(A[:,active],b,'direct')
                if forward(c,x)[0].min()>=2**-15:
                    break
            if np.linalg.norm(x)>.626:
                continue
            v,r=secants(p,t,c,4324,active)
            if v is not None:
                coords=[divmod(int(j)-196,86) for j in top]
                record.append(dict(columns=columns,n=n,coordinates=coords,**r))
                break
    return dict(results=record,pins={x:digest(HERE/x) for x in ('sparse.py','rescue.py','singleton.json')})


if __name__=='__main__':
    print(json.dumps(sparse(),sort_keys=True,indent=2))
