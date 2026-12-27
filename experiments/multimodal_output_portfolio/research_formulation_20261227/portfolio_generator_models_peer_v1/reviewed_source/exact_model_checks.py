"""Exact checks of the stated examples, never a model evaluation."""
from pathlib import Path
from fractions import Fraction as F
import json

def simultaneous(x):return F(3,5)*x+F(2,5)*(1-x)-x*x-(1-x)**2
def relaxed(x):return F(3,5)*x+F(2,5)*(1-x)-1

def main():
    checks=[]
    def require(name,value):
        checks.append({'name':name,'passed':bool(value)})
        if not value:raise AssertionError(name)
    alpha=F(1,2);s1=F(1);s2=F(-1)
    require('time sharing variance1',alpha*s1*s1+(1-alpha)*s2*s2==1)
    require('averaged common noise variance0',(alpha*s1+(1-alpha)*s2)**2==0)
    star=F(11,20)
    require('simplex interior',0<star<1 and 0<1-star<1)
    require('KKT common gradient',F(3,5)-2*star==F(2,5)-2*(1-star))
    require('exact optimum value',simultaneous(star)==F(1,200))
    for k in range(201):
        x=F(k,200)
        require('square identity '+str(k),simultaneous(star)-simultaneous(x)==2*(x-star)**2)
        require('relaxed vertex gap '+str(k),relaxed(1)-relaxed(x)==F(1,5)*(1-x))
    constant=simultaneous(F(0))
    right=simultaneous(F(1))-constant;left=simultaneous(F(-1))-constant
    quadratic=(right+left)/2;linear=(right-left)/2
    require('strict concavity and stationary point',quadratic<0 and -linear/(2*quadratic)==star)
    require('completed square coefficient identity',constant==simultaneous(star)+quadratic*star*star
            and linear==-2*quadratic*star)
    result={'schema':'ndu.output-portfolio.generator-models.exact.v1','passed':True,'checks':len(checks),
            'simultaneous_optimum':['11/20','9/20'],'simultaneous_value':'1/200',
            'relaxed_optimum':['1','0'],'relaxed_value':'-2/5',
            'global_proof':'Polynomial coefficient equality and negative square; grid is only a check',
            'new_model_training_or_quality_calls':0,'full_continuous_Hepta_convergence_claimed':False}
    root=Path(__file__).resolve().parent
    (root/'CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n')
    (root/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
