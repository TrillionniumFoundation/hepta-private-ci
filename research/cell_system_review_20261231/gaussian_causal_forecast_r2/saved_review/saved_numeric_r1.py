"""Independent saved-byte arithmetic. No candidate/Hepta imports or execution."""
from fractions import Fraction

ONE=0x3ff0000000000000
SIGN=1<<63
LOWEST=1<<52
MASK=(1<<52)-1
COUNTS={'add':0,'multiply':0}
DECODED={}


class Rejection(Exception):
    def __init__(self,code,reason):
        self.code=code
        super().__init__(reason)


def required(value,reason,code=10):
    if not value:raise Rejection(code,reason)


def u64(data,offset):
    required(type(data) is bytes and type(offset) is int and 0<=offset<=len(data)-8,'word extent')
    return int.from_bytes(data[offset:offset+8],'little')


def rational(bits):
    required(type(bits) is int and 0<=bits<1<<64,'word type')
    if bits not in DECODED:
        sign=-1 if bits&SIGN else 1
        exponent=(bits>>52)&2047
        required(exponent!=2047,'finite word')
        coefficient=(bits&MASK)+(0 if exponent==0 else 1<<52)
        power=-1074 if exponent==0 else exponent-1075
        DECODED[bits]=(Fraction(sign*coefficient*(1<<power),1) if power>=0
                       else Fraction(sign*coefficient,1<<-power))
    return DECODED[bits]


def rounded_positive(x):
    """Quotient/remainder nearest-even; no floating arithmetic or Core code."""
    required(type(x) is Fraction and x>=0,'nonnegative exact operand')
    if x==0:return 0
    n,d=x.numerator,x.denominator
    e=n.bit_length()-d.bit_length()
    below=(n<d<<e) if e>=0 else (n<<-e<d)
    if below:e-=1
    shift=1074 if e< -1022 else 52-e
    numerator,denominator=(n<<shift,d) if shift>=0 else (n,d<<-shift)
    q,r=divmod(numerator,denominator)
    q+=int(r*2>denominator or (r*2==denominator and q%2==1))
    if e< -1022:
        required(q<=1<<52,'subnormal extent')
        return q
    if q==1<<53:q>>=1;e+=1
    required(-1022<=e<=1023 and 1<<52<=q<1<<53,'finite normal extent')
    return ((e+1023)<<52)+(q-(1<<52))


def operation(a,b,product=False):
    key='multiply' if product else 'add'
    COUNTS[key]+=1
    if sum(COUNTS.values())>1000000:
        raise RuntimeError('independent arithmetic cap; not an input refusal')
    left,right=rational(a),rational(b)
    return rounded_positive(left*right if product else left+right)


def tree(words):
    layer=tuple(words)
    required(0<len(layer)<=2178,'fixed tree extent')
    while len(layer)>1:
        next_layer=[operation(layer[k],layer[k+1]) for k in range(0,len(layer)-1,2)]
        if len(layer)%2:next_layer.append(layer[-1])
        layer=tuple(next_layer)
    return layer[0]


def evaluate(raw,out_bytes,work_bytes):
    required(type(raw) is bytes and len(raw)==19328,'request extent')
    required(type(out_bytes) is int and out_bytes==8 and type(work_bytes) is int and work_bytes==0,
             'output/work extents')
    required(raw[:8]==bytes.fromhex('4750464352563100') and u64(raw,8)==1
             and u64(raw,16)==u64(raw,24)==0,'request header')
    start=dict(COUNTS)
    model,state=raw[32:1744],raw[1744:]
    required(model[:8]==b'GPMODR00' and tuple(u64(model,k) for k in (8,16,24))==(1,33,64),
             'model header')
    arrays=tuple(tuple(u64(model,offset+8*j) for j in range(33))
                 for offset in (128,392,656,920,1184,1448))
    intervals=((0x3fe0000000000001,0x3feffc0000000000),
        (0x3f40000000000000,0x3fdfffffffffffff),(0x3f40000000000000,0x3fdfffffffffffff),
        (0x3fe0000000000000,0x3feffc0000000000),(0x3eb0000000000000,ONE),
        (0x3eb0000000000000,ONE))
    for words,(lo,hi) in zip(arrays,intervals):required(all(lo<=w<=hi for w in words),'model range')
    p,pn,h,hn,wp,wh=arrays
    for j in range(33):
        required(operation(ONE,p[j]^SIGN)==pn[j] and operation(ONE,h[j]^SIGN)==hn[j],
                 'rounded model complements')
    required(state[:8]==b'GPSTATR0' and tuple(u64(state,k) for k in (8,24,120,152))==(1,64,1,0)
             and state[32:64]==model[32:64],'state header/tag')
    t,history=u64(state,16),u64(state,64)
    required(t<=64 and (t==64 or history>>t==0),'cursor/history')
    lower=(959-14*t)<<52
    mass=tuple(u64(state,160+8*i) for i in range(2178))
    required(all(lower<=w<=ONE for w in mass),'positive normal masses')
    required(all(LOWEST<=u64(state,i)<=ONE+16384 for i in (128,136))
             and 0x3d70000000000000<=u64(state,144)<=0x40a0000000000000,'retained scalars')
    norm=tree(mass)
    required(ONE-8192<=norm<=ONE+4096,'mass normalization',11)
    terms=[]
    for ip in range(33):
        for ih in range(33):
            i=ip*33+ih
            minus,plus=mass[i],mass[1089+i]
            if t:
                next_minus=operation(operation(minus,hn[ih],True),operation(plus,h[ih],True))
                next_plus=operation(operation(plus,hn[ih],True),operation(minus,h[ih],True))
            else:next_minus,next_plus=minus,plus
            terms.append(operation(operation(next_plus,p[ip],True),operation(next_minus,pn[ip],True)))
    probability=tree(terms)
    required(LOWEST<=probability<=ONE,'strict positive probability',11)
    return {'probability_bits':probability,'consumed_observations':t,'predicts_observation_ordinal':t+1,
        'mass_sum_bits':norm,'node_terms_bits':terms,
        'arithmetic':{key:COUNTS[key]-start[key] for key in COUNTS},
        'state_updated':False,'future_observation_supplied':False}


def replace_word(raw,position,word):
    required(0<=position<=len(raw)-8 and type(word) is int and 0<=word<1<<64,'bounded edit')
    return raw[:position]+word.to_bytes(8,'little')+raw[position+8:]


def schedule(original):
    """Independent reconstruction of the predeclared 6+34 captured inputs."""
    model=original['model.bin']
    envelope=bytes.fromhex('4750464352563100')+(1).to_bytes(8,'little')+bytes(16)
    base={name:envelope+model+original[file] for name,file in
          (('original_seed','native_seed.bin'),('original_t1','native_t1.bin'),('original_t64','native_t64.bin'))}
    positives=[(name,base[name],'original_native_capture') for name in base]
    positives.extend([
        ('metadata_sequence_max',replace_word(base['original_t1'],1824,(1<<64)-1),
         'synthetic_metadata_only_not_reachable_history_claim'),
        ('t64_history_high_bit',replace_word(base['original_t64'],1808,(1<<64)-1),
         'synthetic_metadata_only_not_reachable_history_claim'),
        ('changed_weight_same_tag',replace_word(base['original_t1'],1216,u64(base['original_t1'],1216)+1),
         'numeric_binding_counterexample_not_admitted_model')])
    rows=[{'name':name,'source':raw,'out_length':8,'work_length':0,'code':0,'classification':scope}
          for name,raw,scope in positives]
    negative_edits=[
        ('source_short','short',0,0),('source_long','long',0,0),
        ('output_short','out',0,7),('output_long','out',0,9),('nonempty_workspace','work',0,1),
        ('request_magic','word',0,0),('request_version','word',8,2),
        ('request_reserved16','word',16,1),('request_reserved24','word',24,1),
        ('model_magic','word',32,0),('model_version','word',40,2),('model_q','word',48,32),
        ('model_horizon','word',56,63),('model_tag_mismatch','inc',64,0),
        ('model_p_boundary','word',160,0x3fe0000000000000),('model_p_complement','inc',424,0),
        ('model_h_complement','inc',952,0),('model_zero_weight','word',1216,0),
        ('state_magic','word',1744,0),('state_version','word',1752,2),('state_horizon','word',1768,63),
        ('state_uncommitted','word',1864,0),('state_reserved','word',1896,1),('cursor65','word',1760,65),
        ('seed_nonempty_history','seedword',1808,1),('history_beyond_cursor','word',1808,2),
        ('mass_negative_zero','word',1904,1<<63),('mass_nan','word',1904,0x7ff8000000000001),
        ('mass_above_one','word',1904,ONE+1),('mass_below_floor','word',1904,(945<<52)-1),
        ('retained_evidence_zero','word',1872,0),('retained_old_forecast_nan','word',1880,0x7ff8000000000001),
        ('retained_prior_sum_zero','word',1888,0),('nonnormalized_mass_sum','word',1904,ONE)]
    for name,kind,position,word in negative_edits:
        raw=base['original_seed' if kind=='seedword' else 'original_t1']
        out,work=8,0
        if kind=='short':raw=raw[:-1]
        elif kind=='long':raw+=b'\0'
        elif kind=='out':out=word
        elif kind=='work':work=word
        else:raw=replace_word(raw,position,u64(raw,position)+1 if kind=='inc' else word)
        rows.append({'name':name,'source':raw,'out_length':out,'work_length':work,
                     'code':11 if name=='nonnormalized_mass_sum' else 10,'classification':'declared_rejection'})
    required(len(rows)==40 and len({r['name'] for r in rows})==40,'independent case inventory')
    result=[]
    for row in rows:
        before=dict(COUNTS)
        try:
            expected=evaluate(row['source'],row['out_length'],row['work_length'])
            required(row['code']==0,'negative accepted by independent arithmetic')
        except Rejection as error:
            required(error.code==row['code'] and row['code']!=0,'independent refusal differs')
            expected={'core_rejection':error.code}
        for repeat in range(2 if row['code']==0 else 1):
            result.append(dict(row,ordinal=len(result),repeat=repeat,expected=expected,
                arithmetic_including_refusals={key:COUNTS[key]-before[key] for key in COUNTS}))
    required(len(result)==46,'independent total calls')
    return result
