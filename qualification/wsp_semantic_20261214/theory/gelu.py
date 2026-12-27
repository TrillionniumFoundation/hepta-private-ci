"""Construct a bounded-error GELU bank from exact continuation hinges."""
from pathlib import Path
from fractions import Fraction as F
import json,math
from pwlin import compile_model,rat
from verify import fixture,legal_credit_fixture,credit_aliasing

C=F(38,125) # 0.304 > 1/(2 sqrt(e)), with e > 65/24.
assert F(65,24)>(F(1,2)/C)**2


def gelu(x):return .5*x*math.erfc(-x/math.sqrt(2))


def construct(functions,kappa):
    kappa=rat(kappa);assert kappa>0
    keys=sorted({k for f in functions for k in f.knots})
    rows=[];bounds=[]
    for f in functions:
        h=f.hinge();assert not rat(h['slope'])
        coeff=dict(zip(f.knots,[rat(w)for w in h['weights']],strict=True))
        row=[coeff.get(k,F(0))/kappa for k in keys]
        rows.append(row);bounds.append(C*sum(abs(v)for v in row))
    return dict(input_weight=[kappa]*len(keys),input_bias=[-kappa*k for k in keys],
        output_weight=rows,output_bias=[rat(f.hinge()['bias'])for f in functions],bound=bounds)


def forward(bank,a):
    h=[gelu(float(w)*float(a)+float(b))for w,b in zip(bank['input_weight'],bank['input_bias'],strict=True)]
    return [float(b)+sum(float(w)*x for w,x in zip(row,h,strict=True))for b,row in zip(bank['output_bias'],bank['output_weight'],strict=True)]


def main():
    m=compile_model(fixture());D=m.m.K*(1+m.m.gamma)
    rows=[]
    for kappa in [1,4,16,64,256,1024]:
        worst=err=0.;number=changed=protected=0;units=0;maxbias=0.;maxout=0.;bound=0.
        for key,q in m.Q.items():
            c=construct(q,kappa);units=max(units,len(c['input_weight']))
            maxbias=max(maxbias,max(abs(float(v))for v in c['input_bias']));maxout=max(maxout,max(abs(float(v))for row in c['output_weight']for v in row));bound=max(bound,max(float(v)for v in c['bound']))
            points=sorted({-D+2*D*F(i,1000)for i in range(1001)}|{k for f in q for k in f.knots})
            for a in points:
                exact=[f(a)for f in q];candidate=forward(c,a)
                best=max(range(3),key=lambda j:exact[j]);take=max(range(3),key=lambda j:candidate[j])
                gaps=sorted(exact,reverse=True);margin=gaps[0]-gaps[1]
                loss=exact[best]-exact[take];worst=max(worst,float(loss));number+=1
                if margin>0:changed+=take!=best
                for i in range(3):
                    e=abs(float(exact[i])-candidate[i]);err=max(err,e)
                    assert e<=float(c['bound'][i])+1.e-11
                if margin>2*max(c['bound']):
                    protected+=1;assert take==best
                assert loss<=2*max(c['bound'])+F(1,10**10)
        rows.append(dict(kappa=kappa,points=number,non_tie_action_changes=changed,margin_protected=protected,
            max_observed_value_loss=worst,max_observed_score_error=err,uniform_score_bound=bound,
            max_hidden_units=units,max_input_bias=maxbias,max_output_weight=maxout))
    alias=credit_aliasing(compile_model(legal_credit_fixture()),(0,1,0),[-2,0,4])
    assert rat(alias['unavoidable_regret'])==F(97,2400)
    out=dict(approximation=rows,aliasing=alias,raw_extension_aliasing=credit_aliasing(m,(2,3,0),[-5,0,4]),max_individual_hinges=max(len(f.knots)for q in m.Q.values()for f in q))
    Path(__file__).with_name('gelu.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
