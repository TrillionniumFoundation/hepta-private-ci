"""Fixed trainable-critic cases. No candidate or reference imports."""
from fractions import Fraction as F

ZERO = F(0)
ONE = F(1)

def _cube(n, y_count, entries):
    return tuple(tuple(tuple(entries.get((x,j,y),ZERO) for y in range(y_count))
                       for j in range(n)) for x in range(n))

def _constant(n, value):
    return tuple(tuple(value for _ in range(n)) for _ in range(n))

def _critic_zero(n, y_count):
    return tuple(_constant(n,ZERO) for _ in range(y_count))

def _case(name,b,db,kernel,dk,critics,dc,radius=ONE,ids=None):
    return name, {"outcome_ids":ids or tuple("o"+str(y) for y in range(len(critics))),
        "belief":b,"kernel":kernel,"belief_direction":db,"kernel_direction":dk,
        "critics":critics,"critic_direction":dc,"feasible_radius":radius}

def positive_fixtures():
    full=_cube(4,4,{(x,j,y):F(1,16) for x in range(4) for j in range(4) for y in range(4)})
    full_dk=_cube(4,4,{(x,j,y):(F(1,64) if (j,y)==(0,0) else F(-1,64))
                     for x in range(4) for j,y in ((0,0),(3,3))})
    full_c=tuple(tuple(tuple(F(-((i+2*j+y)%5)) for j in range(4))
                       for i in range(4)) for y in range(4))
    full_dc=tuple(tuple(tuple((F(-2)-c)/4 for c in row) for row in matrix) for matrix in full_c)
    b4,db4=(F(1,4),)*4,(F(1,16),F(-1,16),F(1,16),F(-1,16))
    identity=_cube(2,1,{(0,0,0):ONE,(1,1,0):ONE})
    zero21=_cube(2,1,{})
    cases=[_case("P01_zero_critic_direction_compatibility",b4,db4,full,full_dk,full_c,_critic_zero(4,4))]
    cases.append(_case("P02_critic_only",(ONE,),(ZERO,),_cube(1,1,{(0,0,0):ONE}),
        _cube(1,1,{}),(_constant(1,F(-2)),),(_constant(1,F(1,2)),)))
    cases.append(_case("P03_nonsymmetric_moving_critic",(F(1,2),F(1,2)),(F(-1,4),F(1,4)),
        identity,zero21,(((F(-1),F(-2)),(F(-3),F(-4))),),
        (((F(1,2),F(1,4)),(F(-1,2),F(3,4))),)))
    initial=_cube(2,2,{(0,0,0):ONE,(1,1,0):ONE})
    birth=_cube(2,2,{(0,0,0):F(-1,4),(0,0,1):F(1,4),(1,1,0):F(-3,4),(1,1,1):F(3,4)})
    cases.append(_case("P04_first_order_birth_with_moving_critic",(F(1,2),F(1,2)),(ZERO,ZERO),
        initial,birth,(_constant(2,F(-1,2)),((F(-1),ZERO),(ZERO,ZERO))),
        (_constant(2,F(1,4)),_constant(2,F(-1,2)))))
    second=_cube(2,2,{(1,1,0):F(-1),(1,1,1):ONE})
    cases.append(_case("P05_second_order_birth_with_moving_critic",(ONE,ZERO),(F(-1),ONE),
        initial,second,(_constant(2,F(-1,2)),_constant(2,F(-1))),
        (_constant(2,F(-1,4)),_constant(2,F(1,2))),F(1,2)))
    tiny=F(1,1<<63)
    cases.append(_case("P06_rare_positive_moving_critic",(ONE,),(ZERO,),
        _cube(1,2,{(0,0,0):tiny,(0,0,1):ONE-tiny}),_cube(1,2,{(0,0,0):tiny,(0,0,1):-tiny}),
        (_constant(1,F(-4)),_constant(1,F(-1))),(_constant(1,F(1,2)),_constant(1,F(-1,4)))))
    cases.append(_case("P07_full_shape_all_directions",b4,db4,full,full_dk,full_c,full_dc))
    coupled=_cube(2,1,{(0,0,0):F(-1,4),(0,1,0):F(1,4),(1,0,0):F(1,4),(1,1,0):F(-1,4)})
    cases.append(_case("P08_genuine_degree_five",(F(1,2),F(1,2)),(F(1,4),F(-1,4)),
        identity,coupled,(_constant(2,F(-1)),),(((F(1,2),ZERO),(ZERO,ZERO)),)))
    cases.append(_case("P09_antisymmetric_critic_direction",(F(1,3),F(2,3)),(ZERO,ZERO),
        identity,zero21,(_constant(2,F(-2)),),(((ZERO,F(1,2)),(F(-1,2),ZERO)),)))
    large=F((1<<64)-1)
    cases.append(_case("P10_full_64_bit_critic_direction",(ONE,),(ZERO,),_cube(1,1,{(0,0,0):ONE}),
        _cube(1,1,{}),(_constant(1,F(-2)),),(_constant(1,large),),ONE/large))
    return tuple(cases)

def _set_cube(cube,index,value):
    return tuple(tuple(tuple(value if (x,j,y)==index else old for y,old in enumerate(column))
                       for j,column in enumerate(row)) for x,row in enumerate(cube))

def _negative_base():
    kernel=_cube(2,2,{(0,0,0):F(1,2),(0,1,1):F(1,2),(1,1,0):F(1,4),(1,0,1):F(3,4)})
    dk=_cube(2,2,{(0,0,0):F(-1,16),(0,1,1):F(1,16),(1,1,0):F(1,16),(1,0,1):F(-1,16)})
    critics=(((F(-1),F(-1,2)),(F(-2),F(-3))),((ZERO,F(-4)),(F(-1),F(-1,4))))
    return _case("base",(F(1,2),F(1,2)),(F(1,8),F(-1,8)),kernel,dk,critics,_critic_zero(2,2))[1]

def rejection_fixtures():
    base=_negative_base()
    cases=[]
    def add(name,field,value,error):
        spec=dict(base)
        spec[field]=value
        cases.append((name,spec,error,4096,False))
    add("R01_bool_not_fraction","belief",(True,F(1,2)),"FRACTION_TYPE")
    add("R02_mutable_belief","belief",list(base["belief"]),"BELIEF_TUPLE")
    add("R03_state_count","belief",(F(1,5),)*5,"STATE_COUNT")
    add("R04_duplicate_joint_id","outcome_ids",("same","same"),"DUPLICATE_OUTCOME")
    add("R05_negative_belief","belief",(F(-1,4),F(5,4)),"BELIEF_RANGE")
    add("R06_belief_mass","belief",(F(1,4),F(1,4)),"BELIEF_NORMALIZATION")
    add("R07_negative_kernel","kernel",_set_cube(base["kernel"],(0,0,0),F(-1,4)),"KERNEL_RANGE")
    add("R08_kernel_mass","kernel",_set_cube(base["kernel"],(0,0,0),F(1,4)),"KERNEL_NORMALIZATION")
    add("R09_belief_tangent","belief_direction",(F(1,8),F(1,8)),"BELIEF_TANGENT")
    add("R10_kernel_tangent","kernel_direction",_set_cube(base["kernel_direction"],(0,0,0),ZERO),"KERNEL_TANGENT")
    add("R11_zero_radius","feasible_radius",ZERO,"FEASIBLE_RADIUS")
    add("R12_belief_endpoint","belief_direction",(F(-1),ONE),"BELIEF_ENDPOINT")
    dk=_set_cube(base["kernel_direction"],(0,0,0),F(-1))
    dk=_set_cube(dk,(0,1,1),ONE)
    add("R13_kernel_endpoint","kernel_direction",dk,"KERNEL_ENDPOINT")
    add("R14_critic_box","critics",_set_cube(base["critics"],(0,0,0),F(1,4)),"CRITIC_RANGE")
    malformed=list(base["kernel"])
    malformed[0]=(list(malformed[0][0]),malformed[0][1])
    add("R15_kernel_tuple_shape","kernel",tuple(malformed),"KERNEL_SHAPE")
    add("R16_critic_direction_shape","critic_direction",((),),"CRITIC_DIRECTION_SHAPE")
    add("R17_critic_direction_bool","critic_direction",_set_cube(base["critic_direction"],(0,0,0),True),"FRACTION_TYPE")
    add("R18_critic_direction_bits","critic_direction",_set_cube(base["critic_direction"],(0,0,0),F(1,1<<64)),"INPUT_BITS_OR_DENOMINATOR")
    add("R19_critic_endpoint_upper","critic_direction",_set_cube(base["critic_direction"],(0,0,0),F(2)),"CRITIC_ENDPOINT")
    add("R20_critic_endpoint_lower","critic_direction",_set_cube(base["critic_direction"],(0,0,0),F(-4)),"CRITIC_ENDPOINT")
    full=dict(positive_fixtures())["P07_full_shape_all_directions"]
    cases.append(("R21_mid_second_branch_budget",dict(full),"WORK_LIMIT",2100,False))
    cases.append(("R22_preexpired_deadline",dict(base),"DEADLINE",4096,True))
    return tuple(cases)
