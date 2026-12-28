"""Eight fixed synthetic groups,19 requests,13 returns,6 expected rejections.

Source only until root runs the one fixed normal. No saved gradient/model/target
or native function is read. Every request and returned value precedes checks.
"""
from fractions import Fraction as F
from gram_hull import minimum_norm_hull, find_farkas
from quality_routes import j_priority, minimum_norm_margins
from word_landing import gram_slope_enclosures, landing


def _gram(columns):
    return tuple(tuple(sum((x*y for x,y in zip(a,b)),F(0)) for b in columns) for a in columns)


def run(retain):
    counts={'requests':0,'returns':0,'expected_rejections':0,'checks':0}
    groups=[]
    def call(name,fn,args,expected=None):
        counts['requests']+=1
        retain('qualification.request',{'name':name,'args':args,'expected_exception':None if expected is None else expected.__name__})
        try:
            value=fn(*args,retain=retain)
        except Exception as exc:
            retain('qualification.exception',{'name':name,'type':type(exc).__name__,'message':str(exc)})
            if expected is None or not isinstance(exc,expected):raise
            counts['expected_rejections']+=1
            return {'expected_exception':type(exc).__name__}
        retain('qualification.return',{'name':name,'value':value})
        counts['returns']+=1
        if expected is not None:raise AssertionError('Expected rejection absent: '+name)
        return value
    def check(name,condition,actual):
        retain('qualification.check',{'name':name,'passed':bool(condition),'actual':actual})
        counts['checks']+=1
        if not condition:raise AssertionError(name)
    def begin(name,inputs):retain('qualification.group.input',{'group':name,'inputs':inputs})
    def end(name,values):
        retain('qualification.group.return',{'group':name,'values':values})
        groups.append(name)
    z=F(0);o=F(1)
    columns=((o,z),(-o,F(1,2)),(-o,F(1,2)),(-o,F(1,2)),(-o,F(1,2)))
    g=_gram(columns);begin('D01',{'columns':columns,'gram':g})
    h=call('D01.hull',minimum_norm_hull,(g,))
    mean=tuple(sum((row[j] for row in columns),z)/5 for j in range(2))
    check('D01.equal_blend_J_negative',mean[0]==F(-3,5),mean)
    check('D01.exact_projection',h['coefficients']==(F(9,17),F(8,17),z,z,z)
          and h['norm_squared']==F(1,17),h)
    check('D01.all_strict',h['slopes']==(F(1,17),)*5,h['slopes'])
    end('D01',{'hull':h,'equal_blend':mean})
    columns=((o,z),(z,o),(z,-o),(z,z),(o,z));g=_gram(columns)
    begin('D02',{'columns':columns,'quality_lower':(z,)*4})
    h=call('D02.hull',minimum_norm_hull,(g,));q=call('D02.J_priority',j_priority,(g,(z,)*4))
    check('D02.no_all_strict',h['norm_squared']==0,h)
    face=q['original_solver_return']['face']
    check('D02.J_weak_H_feasible',face['g_dot_d']==1 and face['a_dot_d']==(z,z,z,o),face)
    step=F(1,16)
    check('D02.first_order_is_not_finite_feasibility',step>0 and F(1,2)-step*step<F(1,2),
          {'functions':'J=x; H_T=1/2+y-x^2; H_I=1/2-y; H_A=1/2; H_V=1/2+x',
           'point':(z,z),'direction':(o,z),'step':step,'H_T_after':F(1,2)-step*step})
    end('D02',{'hull':h,'quality':q})
    columns=((o,z),(-o,z),(z,o),(z,-o),(z,z));g=_gram(columns)
    begin('D03',{'columns':columns,'quality_lower':(z,)*4})
    q=call('D03.J_priority',j_priority,(g,(z,)*4));s=q['original_solver_return']
    check('D03.stationary_on_cone',s['status']=='FIRST_ORDER_STATIONARY_ON_THIS_CONE',s)
    check('D03.explicit_obstruction',s['lift_coefficients']==(o,o,z,z,z),s['lift_coefficients'])
    end('D03',q)
    columns=((z,o),(o,z),(-o,z),(z,z),(z,z));g=_gram(columns);rhs=(o,o,z,z)
    begin('D04',{'columns':columns,'quality_lower':rhs})
    q=call('D04.J_priority',j_priority,(g,rhs))
    hgram=tuple(row[1:] for row in g[1:])
    f=call('D04.Farkas',find_farkas,(hgram,rhs))
    check('D04.no_KKT_is_retained',q['original_solver_return']['status']=='HOLD_NO_KKT_FACE',q)
    check('D04.positive_Farkas',f['witness']['coefficients']==(F(1,2),F(1,2),z,z)
          and f['witness']['rhs_contradiction']==1,f)
    end('D04',{'quality':q,'farkas':f})
    columns=((o,z),(z,o),(o,z),(z,z),(z,z));g=_gram(columns);rhs=(F(1,2),z,z,z)
    begin('D05',{'columns':columns,'quality_lower':rhs,'margins':(o,)+rhs,'radius_squared':F(2)})
    q=call('D05.J_priority',j_priority,(g,rhs))
    m=call('D05.margin_projection',minimum_norm_margins,(g,(o,)+rhs,F(2)))
    check('D05.penalized_QP',q['original_solver_return']['face']['primal_objective']==F(-3,8),q)
    check('D05.minimum_norm',m['coefficients']==(o,F(1,2),z,z,z)
          and m['norm_squared']==F(5,4) and m['within_radius'],m)
    check('D05.no_free_rescale',m['slopes'][1]/2<rhs[0],{'halved_H_T':m['slopes'][1]/2,'required':rhs[0]})
    end('D05',{'quality':q,'margins':m})
    g=tuple((o,)*5 for _ in range(5));begin('D06',{'gram':g,'margins':(F(2),z,z,z,z),'radius_squared':o})
    h=call('D06.rank_one_hull',minimum_norm_hull,(g,))
    m=call('D06.radius',minimum_norm_margins,(g,(F(2),z,z,z,z),o))
    check('D06.duplicate_columns',h['norm_squared']==1 and h['slopes']==(o,)*5,h)
    check('D06.radius_infeasible',m['norm_squared']==4 and not m['within_radius'],m)
    end('D06',{'hull':h,'margins':m})
    identity=tuple(tuple(F(i==j) for j in range(5)) for i in range(5))
    error=tuple(tuple(F(1,10) if i==j else z for j in range(5)) for i in range(5))
    begin('D07',{'center':identity,'error':error,'coefficients':(o,)*5,'word':0x3fc00000})
    e=call('D07.Gram_error',gram_slope_enclosures,(identity,error,(o,)*5))
    n=call('D07.null_F32_landing',landing,(((o,),)*5,(0x3fc00000,),(0x3fc00000,),(F(1,1<<30),)))
    u=F(1,1<<23);cols=((F(2),o),(z,z),(z,z),(z,z),(z,z))
    f=call('D07.negative_F32_landing',landing,(cols,(0x3fc00000,0x3fc00000),
            (0x3fc00000,0x3fbfffff),(F(49,100)*u,F(-3,5)*u)))
    check('D07.interval_linear_algebra',e['lower_slopes']==(F(9,10),)*5
          and e['upper_slopes']==(F(11,10),)*5 and e['norm_squared_interval']==(F(9,2),F(11,2)),e)
    check('D07.null_landing',n['ideal_slopes'][0]>0 and n['actual_slopes']==(z,)*5,n)
    check('D07.sign_flip',f['ideal_slopes'][0]==F(19,50)*u and f['actual_slopes'][0]==-u,f)
    end('D07',{'Gram':e,'null':n,'flip':f})
    cases=(('float',minimum_norm_hull,(((1.0,),),),TypeError),
           ('asymmetric',minimum_norm_hull,(((o,o),(z,o)),),ValueError),
           ('indefinite',minimum_norm_hull,(((o,F(2)),(F(2),o)),),ValueError),
           ('radius',minimum_norm_margins,(identity,(o,z,z,z,z),F(-1)),ValueError),
           ('nonfinite_word',landing,(((o,),)*5,(0x7fc00000,),(0x3fc00000,),(z,)),ValueError),
           ('input_bits',minimum_norm_hull,(((1<<257,),),),ValueError))
    begin('D08',{'rejections':tuple(x[0] for x in cases)})
    rejections=tuple(call('D08.'+name,fn,args,expected) for name,fn,args,expected in cases)
    check('D08.fixed_expected_rejections',len(rejections)==6,rejections)
    end('D08',rejections)
    check('matrix_counts',counts['requests']==19 and counts['returns']==13
          and counts['expected_rejections']==6,dict(counts))
    result={'schema':'ndu.five-column.fixed-algebra-result.v1','passed':True,
        'groups':tuple(groups),'counts':dict(counts),'model_native_target_calls':0,
        'actual_shared_W_or_Gram_inputs':False,'scope':'fixed synthetic exact local-direction algebra only'}
    retain('qualification.complete_return',result)
    return result
