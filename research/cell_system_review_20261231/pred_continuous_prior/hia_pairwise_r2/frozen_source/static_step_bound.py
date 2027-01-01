"""Source-count arithmetic only; no candidate import or Core execution."""
from pathlib import Path
import hashlib
import json
import re
ROOT = Path(__file__).resolve().parent

def inventory(source):
    result = {}; name = block = None
    for line in source.splitlines():
        if line.startswith('fn '):
            name=line.split('(',1)[0][3:]; result[name]={}
        elif line.startswith('block '):
            block=line.split('(',1)[0][6:];result[name][block]={'ticks':0,'calls':[]}
        elif line.startswith('  '):
            result[name][block]['ticks']+=1
            if re.search(r'\bcall\(',line):
                result[name][block]['calls'].append(json.loads(line[line.index('{'):])['function'])
    return result

def bounds(blocks):
    def base(name):return 1+sum(x['ticks']for x in blocks[name].values())
    def tick(name,block):return blocks[name][block]['ticks']
    shrjam=base('shrjam')+base('mish_log32_shrjam_r46_v1')
    # All-block sums deliberately include mutually exclusive branches.
    # Positive normal add/mul: <=1 right pack iteration; zero left iterations.
    # Retain the inactive subnormal branch and its one shrjam call as overhead.
    pack_positive=base('pack64')+tick('pack64','b3')+2*shrjam
    # Complements >=2^-11: <=11 left pack iterations.
    pack_complement=pack_positive+11*tick('pack64','b6')+10*tick('pack64','b7')
    add_positive=base('add64')+shrjam+pack_positive
    add_complement=base('add64')+shrjam+pack_complement
    multiply=base('mul64')+base('multiply_high')+pack_positive
    divide=base('gp_div_normal')+52*tick('gp_div_normal','loop')+51*tick('gp_div_normal','digit')
    def scan(n):return base('gp_scan_range')+n*tick('gp_scan_range','scan')+(n-1)*tick('gp_scan_range','load')
    def equal(n):return base('gp_equal_words')+n*tick('gp_equal_words','scan')+(n-1)*tick('gp_equal_words','load')
    def copy(n,within=False):
        name='gp_copy_words_within'if within else'gp_copy_words'
        return base(name)+n*tick(name,'scan')+(n-1)*tick(name,'copy')
    def tree(n):
        count=n;levels=visits=0
        while count>1:
            count=(count+1)//2;visits+=count;levels+=1
        b=blocks['gp_pairwise']
        value=(1+b['entry']['ticks']+(levels+1)*b['level']['ticks']+
               (visits+levels)*b['scan']['ticks']+visits*b['load']['ticks']+
               (n-1)*b['pair']['ticks']+visits*b['write']['ticks']+
               levels*b['next']['ticks']+b['done']['ticks']+(n-1)*add_positive)
        return value,dict(n=n,levels=levels,outputs_across_levels=visits,additions=n-1)
    model=(base('gp_model_valid')+33*tick('gp_model_valid','complements')+
           32*tick('gp_model_valid','check')+6*scan(33)+66*add_complement)
    predict=base('gp_predict_minus')+2*multiply+add_positive
    n=1089;q=2178
    seed=(base('gp_seed')+n*tick('gp_seed','products')+(n-1)*tick('gp_seed','product')+
          n*tick('gp_seed','normalize')+(n-1)*tick('gp_seed','half')+
          model+equal(4)+2*n*multiply+n*divide+scan(q)+copy(n,True)+copy(q,True)+
          tree(n)[0]+tree(q)[0]+2*copy(4)+copy(q))
    step=(base('gp_step')+n*tick('gp_step','forward')+(n-1)*tick('gp_step','node')+
          q*tick('gp_step','normalize')+(q-1)*tick('gp_step','divide')+
          model+2*equal(4)+2*scan(q)+2*copy(q)+2*copy(4)+
          2*copy(q,True)+copy(n,True)+3*tree(q)[0]+tree(n)[0]+
          2*n*predict+4*n*multiply+n*add_positive+q*divide)
    return dict(original_shrjam=shrjam,pack_positive=pack_positive,pack_complement=pack_complement,
                add_positive=add_positive,add_complement=add_complement,multiply=multiply,
                divide_positive_normal=divide,model_preflight=model,predict_later=predict,
                tree1089=tree(n),tree2178=tree(q),seed=seed,step=step,
                maximum_reference_tick_upper_bound=max(seed,step),
                within_original_ten_million_step_contract=max(seed,step)<=10000000,
                assumptions=['fixed whole graph; declared normal input domain',
                             'positive add/mul outputs normal; <=1 right pack normalization',
                             'complement >=2^-11; <=11 left pack normalizations'],
                qualification='static conditional upper bound, not observed VM steps')

def main():
    source=(ROOT/'hia_binary64_gaussian_pairwise_reference.hepta').read_bytes()
    blocks=inventory(source.decode('ascii'))
    result=dict(schema='gaussian-pairwise.static-source-step-bound.r2',
                source_bytes=len(source),source_sha256=hashlib.sha256(source).hexdigest(),
                functions=len(blocks),blocks=sum(len(b)for b in blocks.values()),
                instructions_and_terminators=sum(x['ticks']for b in blocks.values()for x in b.values()),
                bounds=bounds(blocks),inventory=blocks,
                official_parse=0,compiler=0,core_vm=0,native=0,scientific_forward=0)
    (ROOT/'STATIC_STEP_BOUND.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items()if k!='inventory'},sort_keys=True))
if __name__=='__main__':main()
