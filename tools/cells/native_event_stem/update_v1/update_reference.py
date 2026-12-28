"""Independent unbounded-integer update and full continuous objective review."""
from fractions import Fraction
from update_contract import *
from reference import integer_reference,qm,trunc
from credit_reference import integer_credit
from credit_float_reference import parameter_index

def parameter_admission(parameters):
    if len(parameters)!=PARAMETERS:return {'ok':False,'site':'parameter_count'}
    for i,value in enumerate(parameters):
        if abs(value)>8*Q:return {'ok':False,'site':'parameter_range','index':i}
    for name,(offset,rows,cols) in layout().items():
        if name.endswith('.bias'):continue
        if name=='input':cap,bias=6,0
        elif name.startswith('head.'):cap,bias=7,0
        else:
            cap,bias={'drive':(Fraction(21,10),Fraction(251,1000)),
                      'time':(Fraction(11,10),4),'gate':(Fraction(11,10),Fraction(2501,1000)),
                      'out':(Fraction(9,1000),0)}[name.split('.')[-1]]
        cap,bias=quantize(cap),quantize(bias);start=offset-PARAM_START
        for row in range(rows):
            if abs(parameters[start+rows*cols+row])>bias:
                return {'ok':False,'site':name+'.bias','row':row}
            if sum(abs(x) for x in parameters[start+row*cols:start+(row+1)*cols])>cap:
                return {'ok':False,'site':name+'.row_l1','row':row}
    return {'ok':True}

def candidate_parameters(parameters,gradient,rate):
    candidate=list(parameters)
    for i,g in enumerate(gradient):candidate[parameter_index(i)]-=qm(rate,g)
    return candidate

def integer_objective(parameters,rows,targets):
    trace,state=integer_reference(parameters,rows,[Q//2]*STATE_WORDS)
    total=0
    for event,target in zip(trace,targets):
        for observed,expected in zip(event[2],target):
            error=observed-expected
            if abs(error)>64*Q:raise ValueError('candidate head error outside update domain')
            total+=trunc(qm(error,error),2)
    return {'trace':trace,'state':state,'loss':trunc(total,len(rows))}

def integer_update(parameters,rows,targets,rate):
    if not 0<=rate<=Q:raise ValueError('invalid learning rate')
    before=integer_credit(parameters,rows,[Q//2]*STATE_WORDS,targets,[0]*ELIGIBILITY)
    candidate=candidate_parameters(parameters,before['gradient'],rate)
    changed=sum(x!=y for x,y in zip(candidate,parameters));domain=parameter_admission(candidate)
    result={'before':before,'parameters':candidate,'changed':changed,'domain':domain,
            'state':[Q//2]*STATE_WORDS,'eligibility':[0]*ELIGIBILITY}
    if not domain['ok']:return dict(result,status=4,loss=None)
    post=integer_objective(candidate,rows,targets);loss=post['loss'];decrease=before['loss']-loss
    accepted=((rate==0 and changed==0 and decrease==0) or
              (rate>0 and changed>0 and decrease>=MINIMUM_DECREASE_UNITS))
    return dict(result,status=0 if accepted else 5,loss=loss,post_trace=post['trace'],post_state=post['state'])
