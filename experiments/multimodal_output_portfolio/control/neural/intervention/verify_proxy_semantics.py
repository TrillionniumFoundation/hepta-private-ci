#!/usr/bin/env python3
"""Finite mathematical witnesses; no model/empirical-data access."""
import argparse,hashlib,itertools,json,pathlib,time
from decimal import Decimal,localcontext

def main(path):
    started=time.perf_counter()
    with localcontext() as ctx:
        ctx.prec=90
        D=Decimal
        alpha,beta=D(".55"),D(".45")
        tol=D("1e-80")
        def U(q):
            product=D(1)
            for v in q: product*=v
            return alpha*sum(q)/4+beta*product
        def bound(value): return max(D(0),(value-D(".4125"))/D(".5875"))
        errors=[]
        grid=[D("0"),D(".1"),D(".5"),D(1)]
        count=0
        for q in itertools.product(grid,repeat=4):
            assert bound(U(q))<=min(q)+tol
            count+=1
        for i in range(101):
            p=D(i)/100
            errors.append(abs(bound(U([p,D(1),D(1),D(1)]))-p))
        assert max(errors)<=tol
        words=[(a,b,c,(a+b+c)%8) for a,b,c in itertools.product(range(4),repeat=3)]
        min_hamming=4; pairs=0; text_error=D(0)
        for i,j in itertools.combinations(range(64),2):
            d=sum(a!=b for a,b in zip(words[i],words[j]))
            min_hamming=min(min_hamming,d); pairs+=1
            # Equal probability 1/2 on the two distinct tokens at changed
            # positions, probability1 on unchanged positions: a codeword tie.
            actual=D(d)*D(2).ln()/(4*D(8).ln())
            expected=D(d)/12
            text_error=max(text_error,abs(actual-expected))
            assert actual>=D(1)/6-tol
        assert min_hamming==2 and text_error<tol
        one=D(1); zero=D(0)
        def scalar_loss_utility(loss):
            return alpha*(-loss).exp()+beta*(-4*loss).exp()
        blur=scalar_loss_utility(one)
        wrong=scalar_loss_utility(D(4))
        def CE(a,b,eta):
            if not eta: return (a+b)/2
            anchor=min(a,b)
            return anchor-(((-eta*(a-anchor)).exp()+(-eta*(b-anchor)).exp())/2).ln()/eta
        risk=[dict(eta=str(e),coherent_template_ce=str(CE(one,wrong,D(e))),invalid_mean_utility=str(blur)) for e in (0,1,2,4,8)]
        assert CE(one,wrong,zero)>blur
        assert CE(one,wrong,D(4))<blur
        output=dict(schema="proxy-semantic-mathematical-witness-v1",complete=True,
            decimal_precision=ctx.prec,grid_inequalities=count,sharp_bound_points=len(errors),
            maximum_sharp_error=str(max(errors)),text_codeword_pairs=pairs,
            text_minimum_hamming=min_hamming,maximum_text_boundary_error=str(text_error),
            text_sufficient_loss=str(D(1)/6),risk_blur_counterexample=risk,
            counterexample_scope="Separate constructed four-squared-loss model. Hidden sign is equiprobable; all four valid targets share that sign. Zero output is invalid. Not a measured neural result.",
            source_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
            seconds=time.perf_counter()-started)
    p=pathlib.Path(path)
    if p.exists(): raise ValueError("output exists")
    p.write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps(output,indent=2))

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--output",required=True)
    main(a.parse_args().output)
