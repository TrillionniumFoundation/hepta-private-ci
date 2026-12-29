"""Generate a five-word HIA step with native coefficient assembly and feedback."""
from numeric import PHI,S,Q,MIN_DURATION,ROW_MAX,SYMBOL

SAT='hcsn_unsigned_positive_difference'


class StepOperations(PHI.Operations):
    def add(self,a,b):
        return self.op('int.add.checked',[a,b])

    def mul(self,a,b):
        return self.op('int.mul.checked',[a,b])

    def floor(self,n,d):
        return self.op('int.div.checked',[n,self.constant(d)])

    def ceil(self,n,d):
        return self.floor(self.add(n,self.constant(d-1)),d)

    def positive(self,a,b):
        return self.op('call',[a,b],attrs={'function':SAT})

    def bounds(self,name,args):
        packed=self.op('call',args,attrs={'function':name})
        lo,hi=self.unpack(packed)
        lower=self.positive(lo,self.constant(32))
        enlarged=self.add(hi,self.constant(32))
        upper=self.op('int.sub.checked',[enlarged,self.positive(enlarged,self.constant(Q))])
        return lower,upper


def document():
    doc=PHI.document();doc['module']='hcsn_native_full_channel_cell_step_q24'
    branch,subtract,zero=(StepOperations(x) for x in ('sat_entry_','sat_sub_','sat_zero_'))
    params=[dict(name=x,type='u64') for x in ('left','right')]
    condition=branch.op('compare.ge',['left','right'],kind='bool')
    difference=subtract.op('int.sub.checked',['sub_left','sub_right'])
    zero_value=zero.constant(0)
    doc['functions'].append(dict(name=SAT,params=params,returns=['u64'],effects=['trap'],entry='entry',blocks=[
        dict(id='entry',params=params,ops=branch.ops,term=dict(op='branch',cond=condition,
            then=dict(target='subtract',args=['left','right']),**{'else':dict(target='zero',args=[])})),
        dict(id='subtract',params=[dict(name=x,type='u64') for x in ('sub_left','sub_right')],ops=subtract.ops,
            term=dict(op='ret',values=[difference])),
        dict(id='zero',params=[],ops=zero.ops,term=dict(op='ret',values=[zero_value]))]))
    p=StepOperations('cell_')
    c,put,h,d,state='call_word','put_word','hit_word','duration_word','packed_state'
    b,a=p.unpack(state)
    for value in (c,put,h,d,b,a):
        p.op('int.sub.checked',[p.constant(S),value])
    p.op('int.sub.checked',[d,p.constant(MIN_DURATION)])
    aw=p.floor(p.add(p.mul(d,p.constant(3)),p.constant(2)),4)
    bw=p.floor(p.add(p.mul(p.add(p.constant(S//2),h),d),p.constant(S//2)),S)
    db,da=p.bounds(PHI.EXP.SYMBOL,[aw]),p.bounds(PHI.EXP.SYMBOL,[bw])
    dd=p.bounds(PHI.SYMBOL,[aw,bw])
    den=p.add(p.constant(S),p.mul(p.constant(2),h))
    eqlo=p.op('int.div.checked',[p.constant(Q*S),den])
    eqhi=p.op('int.div.checked',[p.op('int.sub.checked',[p.add(p.constant(Q*S),den),p.constant(1)]),den])
    eq=eqlo,eqhi
    hd_num=p.mul(h,d)
    hd=p.floor(hd_num,S//64),p.ceil(hd_num,S//64)
    gd=p.product(hd,dd)
    g=p.floor(p.mul(p.constant(3),gd[0]),16),p.ceil(p.mul(p.constant(3),gd[1]),16)
    hq=p.mul(p.constant(64),h)
    eh=p.product(eq,(hq,hq))
    base=p.mul(p.constant(64),p.add(p.mul(p.constant(3),c),p.mul(p.constant(9),put)))
    steady=(p.floor(p.add(base,p.mul(p.constant(4),eh[0])),16),
            p.ceil(p.add(base,p.mul(p.constant(4),eh[1])),16))
    db_gap=tuple(p.op('int.sub.checked',[p.constant(Q),x]) for x in (db[1],db[0]))
    da_gap=tuple(p.op('int.sub.checked',[p.constant(Q),x]) for x in (da[1],da[0]))
    positive=p.product(db_gap,steady);negative=p.product(g,eq)
    rb=p.positive(positive[0],negative[1]),p.positive(positive[1],negative[0])
    ra=p.product(da_gap,eq)
    dbw,gw,rbw,daw,raw=(p.floor(pair[0],64) for pair in (db,g,rb,da,ra))
    row_b=p.add(dbw,gw)
    for value,limit in ((p.add(row_b,rbw),S),(p.add(daw,raw),S),(row_b,ROW_MAX),(daw,ROW_MAX)):
        p.op('int.sub.checked',[p.constant(limit),value])
    next_b=p.floor(p.add(p.add(p.add(p.mul(dbw,b),p.mul(gw,a)),p.mul(rbw,p.constant(S))),p.constant(S//2)),S)
    next_a=p.floor(p.add(p.add(p.mul(daw,a),p.mul(raw,p.constant(S))),p.constant(S//2)),S)
    packed=p.pack((next_b,next_a))
    params=[dict(name=x,type='u64') for x in (c,put,h,d,state)]
    doc['functions'].append(dict(name=SYMBOL,params=params,returns=['u64'],effects=['trap'],entry='entry',
        blocks=[dict(id='entry',params=params,ops=p.ops,term=dict(op='ret',values=[packed]))]))
    return doc
