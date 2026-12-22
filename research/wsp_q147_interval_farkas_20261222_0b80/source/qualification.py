"""Fixed synthetic cases only. This source has not been executed."""
from fractions import Fraction as F
from itertools import product
import math
import struct

from interval_farkas import decode_csr,exact_word,neighbors,verify,need,SIGN,ONE


def csr(coefficients,bounds):
    rows=len(bounds);columns=len(coefficients[0]);data=[];indices=[];pointers=[0]
    for row in coefficients:
        for j,value in enumerate(row):
            if value:data.append(float(value));indices.append(j)
        pointers.append(len(data))
    return (struct.pack('<'+'d'*len(data),*data),struct.pack('<'+'i'*len(indices),*indices),
        struct.pack('<'+'i'*len(pointers),*pointers),struct.pack('<'+'d'*rows,*map(float,bounds)))


def independent_vertex_minimum(coefficients,bounds,weights):
    values=[]
    for point in product((F(0),F(1)),repeat=len(coefficients[0])):
        value=F(0)
        for row,bound,weight in zip(coefficients,bounds,weights):
            value+=weight*(sum((a*u for a,u in zip(row,point)),F(0))-bound)
        values.append(value)
    return min(values),len(values)


def run(work,ledger):
    cases=vertices=positive=0
    ledger.update(phase='synthetic_interval_configurations',completed_cases=0,vertex_evaluations=0,
        new_actual_matrix_reads=0,new_head=0,new_DP=0,dual_LP_calls_started=0,dual_LP_calls_completed=0)
    for four in product((F(-1,3),F(0),F(1,3)),repeat=4):
        coefficients=[list(four[:2]),list(four[2:])]
        for bounds in product((F(-1,5),F(0),F(1,5)),repeat=2):
            raw=csr(coefficients,bounds);matrix=decode_csr(*raw,rows=2,columns=2)
            for weights in product((F(0),F(1,2),F(1)),repeat=2):
                work.tick();multiplier=struct.pack('<2d',*map(float,weights))
                result=verify(matrix,multiplier,work)
                reference,count=independent_vertex_minimum(coefficients,bounds,weights)
                need(result['delta_lower']<=reference,'interval separator below independent exact box-vertex minimum')
                if result['verified']:
                    need(reference>0,'every claimed separator has independently positive exact box gap')
                    positive+=1
                cases+=1;vertices+=count
                ledger.update(completed_cases=cases,vertex_evaluations=vertices)
    need(cases==6561 and vertices==26244,'complete fixed synthetic matrix/lambda axes')
    words=(0,SIGN,1,SIGN|1,1<<52,SIGN|(1<<52),ONE,SIGN|ONE,
        0x3fe0000000000000,0xbfe0000000000000,0x3fd5555555555555,0xbfd5555555555555)
    for word in words:
        value=struct.unpack('<d',struct.pack('<Q',word))[0]
        exact=F(*value.as_integer_ratio())
        need(exact_word(word,work)==exact,'integer-word decoder equals independent Python integer ratio')
        low,high=neighbors(word,work,zero_is_exact=True)
        if value:
            need(low==F(*math.nextafter(value,-math.inf).as_integer_ratio()) and
                high==F(*math.nextafter(value,math.inf).as_integer_ratio()),'both integer neighbor words equal independent adjacency API')
        else:need(low==high==0,'original zero-with-no-underflow contract')
    base=csr([[F(1),F(0)],[F(0),F(1)]],[F(0),F(0)])
    matrix=decode_csr(*base,rows=2,columns=2)
    invalid=[
        lambda:verify(matrix,struct.pack('<2d',-0.5,1.0),work),
        lambda:verify(matrix,struct.pack('<2d',math.nan,1.0),work),
        lambda:verify(matrix,struct.pack('<2d',math.inf,1.0),work),
        lambda:verify(matrix,b'\0'*8,work),
        lambda:verify(matrix,b'\0'*24,work),
        lambda:decode_csr(struct.pack('<2d',0.0,1.0),*base[1:],rows=2,columns=2),
        lambda:decode_csr(struct.pack('<2d',math.inf,1.0),*base[1:],rows=2,columns=2),
        lambda:decode_csr(struct.pack('<2d',1.1,1.0),*base[1:],rows=2,columns=2),
        lambda:decode_csr(base[0],struct.pack('<2i',1,0),struct.pack('<3i',0,2,2),base[3],rows=2,columns=2),
        lambda:decode_csr(base[0],struct.pack('<2i',0,0),struct.pack('<3i',0,2,2),base[3],rows=2,columns=2),
        lambda:decode_csr(base[0],base[1],struct.pack('<3i',0,1,1),base[3],rows=2,columns=2),
        lambda:decode_csr(*base[:3],struct.pack('<2d',math.nan,0.0),rows=2,columns=2),
    ]
    rejected=0
    for callback in invalid:
        try:callback()
        except ValueError:rejected+=1
        else:raise AssertionError('fixed invalid case incorrectly accepted')
    need(rejected==12,'all fixed invalid cases rejected')
    from dual_proposal import propose
    small=csr([[F(-1)],[F(1)]],[F(-3,4),F(1,4)])
    # Independent piecewise-linear normalized dual reference: knots 0,1/2,1.
    knot_values=[F(1,4)-x+max(F(0),2*x-1) for x in (F(0),F(1,2),F(1))]
    need(min(knot_values)==F(-1,4),'independent exact tiny normalized dual optimum')
    ledger['phase']='sole_synthetic_dual_LP_started';ledger['dual_LP_calls_started']=1
    proposal,multiplier=propose(*small,rows=2,columns=1)
    ledger['dual_LP_calls_completed']=1
    need(proposal['exact_check_eligible'] and multiplier==struct.pack('<2d',0.5,0.5),
        'one complete fixed tiny proposal with exact known maximizing multiplier')
    answer=verify(decode_csr(*small,rows=2,columns=1),multiplier,work)
    need(answer['verified'] and 0<answer['delta_lower']<=F(1,4),'positive conservative exact tiny separator')
    ledger['phase']='synthetic_complete'
    return dict(complete=True,synthetic_configurations=cases,independent_vertex_evaluations=vertices,
        verified_positive_configurations=positive,F64_words=len(words),rejections=rejected,
        one_dual_LP=proposal,tiny_exact_normalized_optimum='-1/4',tiny_separator=answer,
        actual_payload_reads=0,actual_worlds=0,new_head=0,new_DP=0,arithmetic=work.result())
