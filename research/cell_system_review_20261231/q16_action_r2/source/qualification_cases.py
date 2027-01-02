"""All saved causal prefixes, fixed RNE boundaries and malformed inputs."""
import json,struct
from pathlib import Path
import reference as R

def pair_catalog(minus,plus):
    remaining=R.D5-minus-plus
    R.need(minus>0 and plus>0 and remaining>=60,'positive deterministic row masses')
    base,extra=divmod(remaining,30)
    u=[minus,plus]+[base+int(i<extra) for i in range(30)]
    v=list(u);v[2]+=1;v[3]-=1
    return list(zip(u,v))

def rounding_cases():
    result=[]
    for k in (0,1,2,3,32767,32768,65534,65535):
        for side in (-1,0,1):
            for negative in (False,True):
                delta=4*k+2+side
                minus,plus=262144-delta,262144+delta
                if negative:minus,plus=plus,minus
                result.append({'id':f'rne_{k}_{side}_{int(negative)}',
                    'origin':'deterministic_RNE_boundary','catalog':pair_catalog(minus,plus),
                    'word':R.Q//2,'depth':4,'prefix':0,
                    'unit_refusal':k==65535 and side>=0})
    R.need(len(result)==48,'fixed RNE set')
    return result

def positive_cases(source_root):
    frozen=json.loads((Path(source_root)/'FROZEN_LEARNING_INPUTS_R0.json').read_bytes())
    R.need(frozen['schema']=='hepta.scaled-gate.frozen-learning-inputs.r0'
           and len(frozen['records'])==96,'original saved panel')
    words=sorted({R.Q//2}|{r['shrink_word'] for r in frozen['records']})
    R.need(len(words)==55,'54 distinct candidates plus separate baseline')
    cases=[]
    for origin,group in [('saved_candidate_or_baseline',words),
                         ('full_parameter_domain_endpoint',[R.Q//4,3*R.Q//4])]:
        for word in group:
            for depth in range(5):
                for prefix in range(1<<depth):
                    cases.append({'id':f'{origin}_{word}_{depth}_{prefix}','origin':origin,
                        'catalog':frozen['catalog'],'word':word,'depth':depth,'prefix':prefix})
    cases.extend(c for c in rounding_cases() if not c['unit_refusal'])
    cases.append({'id':'exact_zero_action','origin':'deterministic_RNE_boundary',
        'catalog':pair_catalog(262144,262144),'word':R.Q//2,'depth':4,'prefix':0})
    R.need(len(cases)==1812 and len({c['id'] for c in cases})==1812,'fixed positive set')
    for c in cases:R.validate(c['catalog'],c['word'],c['depth'],c['prefix'])
    return cases

def invalid_packets():
    catalog=pair_catalog(262144,262144)
    packet=R.encode_input(catalog,R.Q//2,0,0)
    def change(changes):
        data=bytearray(packet)
        for index,value in changes:struct.pack_into('<Q',data,8*index,value)
        return bytes(data)
    mutations=[(name,change([(index,value)])) for name,index,value in [
        ('magic',0,0),('schema',1,2),('D5',2,R.D5+1),('Q',3,R.Q+1),
        ('word_low',4,R.Q//4-1),('word_high',4,3*R.Q//4+1),('word_u64max',4,(1<<64)-1),
        ('depth_five',5,5),('depth_64',5,64),('prefix_nonzero_at_zero',6,1),
        ('prefix_u64max',6,(1<<64)-1),('support',7,31),
        ('u_zero',8,0),('u_high',8,R.D5+1),('u_u64max',8,(1<<64)-1),
        ('v_zero',9,0),('v_high',9,R.D5+1),('v_u64max',9,(1<<64)-1),
        ('u_normalization',8,262145),('v_normalization',9,262145)]]
    mutations.append(('identical_laws',change([(9+2*i,u) for i,(u,v) in enumerate(catalog)])))
    rows=[(name,data,R.OUTPUT_BYTES,R.WORK_BYTES,0,R.DOMAIN_REFUSAL) for name,data in mutations]
    rows.extend([
        ('input_short',packet[:-1],R.OUTPUT_BYTES,R.WORK_BYTES,0,R.DOMAIN_REFUSAL),
        ('input_above_foreign_extent',packet+b'\0',R.OUTPUT_BYTES,R.WORK_BYTES,1,0),
        ('output_short',packet,R.OUTPUT_BYTES-1,R.WORK_BYTES,0,R.DOMAIN_REFUSAL),
        ('output_long',packet,R.OUTPUT_BYTES+1,R.WORK_BYTES,0,R.DOMAIN_REFUSAL),
        ('work_short',packet,R.OUTPUT_BYTES,R.WORK_BYTES-1,0,R.DOMAIN_REFUSAL),
        ('work_long',packet,R.OUTPUT_BYTES,R.WORK_BYTES+1,0,R.DOMAIN_REFUSAL),
        ('work_above_foreign_extent',packet,R.OUTPUT_BYTES,R.INPUT_BYTES+1,1,0)])
    for c in rounding_cases():
        if c['unit_refusal']:
            rows.append((c['id'],R.encode_input(c['catalog'],c['word'],c['depth'],c['prefix']),
                         R.OUTPUT_BYTES,R.WORK_BYTES,0,R.UNIT_ACTION_REFUSAL))
    for positive in (False,True):
        index,other=(31,30) if positive else (0,1)
        u=[1]*32;u[index]=R.D5-31;v=list(u);v[index]-=1;v[other]+=1
        rows.append((f'maximum_mass_unit_{int(positive)}',R.encode_input(list(zip(u,v)),R.Q//2,0,0),
                     R.OUTPUT_BYTES,R.WORK_BYTES,0,R.UNIT_ACTION_REFUSAL))
    R.need(len(rows)==34 and len({r[0] for r in rows})==34,'28 domain/extent + 6 unit-action refusals')
    return rows
