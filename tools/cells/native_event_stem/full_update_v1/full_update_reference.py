"""Unbounded-integer oracle for the frozen masked full-gradient update."""
from full_update_contract import *
from reference import qm
from full_integer_reference import integer_full
from full_validation import expected_words

def parameter_admission(parameters):
    if len(parameters)!=PARAMETERS:return {'ok':False,'site':'parameter_count'}
    for i,value in enumerate(parameters):
        if abs(value)>8*Q:return {'ok':False,'site':'parameter_range','index':i}
    for name,(offset,rows,cols) in layout().items():
        if name.endswith('.bias'):continue
        if name=='input':cap,bias=6,0
        elif name.startswith('head.'):cap,bias=7,0
        else:cap,bias={'drive':(2.1,.251),'time':(1.1,4),'gate':(1.1,2.501),'out':(.009,0)}[name.split('.')[-1]]
        cap,bias=quantize(cap),quantize(bias);start=offset-PARAM_START
        for row in range(rows):
            if abs(parameters[start+rows*cols+row])>bias:return {'ok':False,'site':name+'.bias','row':row}
            if sum(abs(x) for x in parameters[start+row*cols:start+(row+1)*cols])>cap:
                return {'ok':False,'site':name+'.row_l1','row':row}
    return {'ok':True}

def candidate_parameters(parameters,gradient,rate):
    result=list(parameters)
    for i in active_indices():result[i]-=qm(rate,gradient[i])
    return result

def integer_update(parameters,case,rate):
    if not 0<=rate<=Q:raise ValueError('invalid rate')
    if not parameter_admission(parameters)['ok']:raise ValueError('invalid original parameters')
    if len(case['state'])!=STATE_WORDS or any(not 0<=x<=Q for x in case['state']):raise ValueError('invalid state')
    # Original admission gives |embedding|<=6 and each residual increment
    # <=0.708*0.009*3.75; at both RMS entries |x|<8. Therefore before
    # forward refusal is unreachable for these admitted inputs. Other
    # integer_full domain exceptions are the unchanged reverse guards.
    try:before=integer_full(parameters,case['rows'],case['state'],case['targets'],'all')
    except ValueError as e:return {'status':3,'before':None,'failure':str(e),'parameters':None,'full_evaluation_attempts':1}
    candidate=candidate_parameters(parameters,before['gradient'],rate)
    changed=sum(a!=b for a,b in zip(parameters,candidate));domain=parameter_admission(candidate)
    counts={}
    for name,s in parameter_blocks().items():
        counts[name]=sum(parameters[i]!=candidate[i] for i in range(s['start'],s['start']+s['words']))
    result={'before':before,'parameters':candidate,'changed':changed,'block_changed':counts,
            'candidate_domain':domain,'fresh_restart_state':[Q//2]*STATE_WORDS,'full_evaluation_attempts':1}
    if not domain['ok']:return dict(result,status=4,post=None)
    result['full_evaluation_attempts']=2
    try:post=integer_full(candidate,case['rows'],case['state'],case['targets'],'all')
    except ValueError as e:return dict(result,status=6,post=None,failure=str(e))
    decrease=before['loss']-post['loss']
    accepted=((rate==0 and changed==0 and decrease==0) or
              (rate>0 and changed>0 and decrease>=MINIMUM_DECREASE_UNITS))
    return dict(result,status=0 if accepted else 5,post=post)

def expected_output(result,n):
    if result['status']!=0:raise ValueError('refusal has no published native candidate')
    words=expected_words(result['before'],n)+result['parameters']+result['fresh_restart_state']
    words.extend([result['post']['loss'],result['changed']])
    if len(words)!=FULL_UPDATE_OUTPUT_WORDS:raise ValueError('output layout')
    return words
