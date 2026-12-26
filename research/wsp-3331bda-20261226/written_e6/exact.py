"""Verify scores on the stored weights as exact dyadic rationals."""
from fractions import Fraction as F
from circuit import HERE,json,sha256,score,write,save,load
from train import domain


def integer_score(x):
    """128 times the programmed ReLU output, no fitted constants."""
    p,q,d,e,a,b,r,s,f,g,h,j = (int(v*64) for v in x)
    base = d+e+f+g+h+j
    u = p-q+a+b+base
    v = q-p+r+s+base
    assert -546<=u<=34 and -546<=v<=34 and min(u,v)<=0
    return 2*(max(0,u)+max(0,v))-1


def integer_parameters(weights):
    common = max(x.as_integer_ratio()[1] for x in weights)
    numerators = []
    for x in weights:
        n,d = x.as_integer_ratio()
        assert common%d==0
        numerators.append(n*(common//d))
    return tuple(numerators),common


def exact_numerator(w,scale,x):
    p,q,d,e,a,b,r,s,f,g,h,j = (int(v*64) for v in x)
    w0,w1,w2,w3,w4,w5,w6,w7,w8,w9,c,u,v = w
    base = 64*c+w2*d+w3*e+w6*f+w7*g+w8*h+w9*j
    first = base+w0*p+w1*q+w4*a+w5*b
    second = base+w0*q+w1*p+w4*r+w5*s
    return u*(max(0,first)+max(0,second))+64*scale*v


def proof(record,table):
    blob = save(record['saved'])
    assert sha256(blob).hexdigest()==record['sha256']
    weights = load(blob)
    packed,D = integer_parameters(weights)
    denominator = 64*D*D
    nearest = None
    errors = 0
    for x,n,target in zip(table['features'],table['n'],table['truth'],strict=True):
        value = exact_numerator(packed,D,x)
        actual = score(weights,x)
        assert (actual>0)==(value>0)
        if weights==write():
            assert value*128==integer_score(x)*denominator and int(128*actual)==integer_score(x)
        if (value>0)!=target:
            errors += int(n)
        distance = abs(value)
        nearest = distance if nearest is None else min(nearest,distance)
    assert errors==record['wrong'] and nearest>0
    return dict(errors=errors,min_abs_exact=str(F(nearest,denominator)),
                min_abs=float(F(nearest,denominator)),checked=int(table['n'].sum()))


def main():
    table = domain()
    data = json.loads((HERE/'training.json').read_bytes())
    out = dict(written=proof(data['written'],table))
    for row in data['seeds']:
        out[str(row['seed'])] = {k:proof(v,table) for k,v in row['results'].items()}
    epsilon = F(1,4096)
    worst = ((1+epsilon)*2*(1+8+F(72,64))+F(34,64)+1)*epsilon
    assert worst<F(1,128)
    print(json.dumps(dict(verified_models=1+3*len(data['seeds']),proofs=out,
                          perturbation=str(epsilon),max_output_error=str(worst),
                          source=sha256((HERE/'exact.py').read_bytes()).hexdigest()),
                     sort_keys=True,indent=2))


if __name__ == '__main__':
    main()
