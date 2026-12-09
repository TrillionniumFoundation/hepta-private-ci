"""One cold policy invocation. All accessible task information enters on stdin."""
import json,sys
from fractions import Fraction

def main():
    msg=json.load(sys.stdin)
    state=msg['state']
    index=msg['index']
    if state['through']!=index-1:raise ValueError('wrong predecessor')
    arm=msg['arm'];crate=msg['crate'];credit=msg['previous_uniform_receipt']
    if credit is not None:
        if credit['index']!=index-1 or credit['y'] not in (0,1):raise ValueError('invalid preceding credit')
        key=credit['crate']
        if arm=='A':
            values=state['per_crate'].setdefault(key,[0,0]);values[0]+=int(credit['y']);values[1]+=1
        if arm=='O':
            counts=state['counts'];succ=state['success'];counts[key]=counts.get(key,0)+1;succ[key]=succ.get(key,0)+credit['y']
        if arm=='G':
            state['global_success']+=credit['y'];state['global_seen']+=1
    p0=Fraction(msg['global'])
    base=Fraction(msg['base'].get(crate,msg['global']))
    if arm=='A':
        good,n=state['per_crate'].get(crate,[0,0]);p=(8*base+good)/(8+n)
    elif arm=='O':
        n=state['counts'].get(crate,0);y=state['success'].get(crate,0);p=Fraction(8*base.numerator+y*base.denominator,(8+n)*base.denominator)
    elif arm=='G':p=(8*p0+state['global_success'])/(8+state['global_seen'])
    elif arm=='F':p=base
    else:raise ValueError('unknown arm')
    pos=msg['pos'];mandatory=msg['scheduled']
    if pos==0:state['extra_used']=False
    uniform=pos==mandatory
    last=6 if mandatory==7 else 7
    extra=not uniform and not state['extra_used'] and (p>=Fraction(msg['threshold']) or pos==last)
    if extra:state['extra_used']=True
    if pos==7 and not state['extra_used']:raise ValueError('unspent mandatory budget')
    state['through']=index
    print(json.dumps(dict(index=index,probability=str(p),uniform=uniform,extra=extra,state=state),sort_keys=True,separators=(',',':')))

if __name__=='__main__':main()
