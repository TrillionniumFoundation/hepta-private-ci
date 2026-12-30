"""Exact receipt arithmetic and an independent deterministic FP32 control."""
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha1
import struct,sys,json,base64,math
OID={13702:'70820878bbca20badce3924f158b5475b904ba99',13707:'862844a76e71770aadace5f502261cd75b206458'}
def need(v,msg):
    if not v:raise ValueError(msg)
def f32(v):return struct.unpack('<f',struct.pack('<f',v))[0]
def reduce_pair(seq):
    while len(seq)>1:
        seq=[f32(seq[i]+seq[i+1]) if i+1<len(seq) else seq[i] for i in range(0,len(seq),2)]
    return seq[0]
def gamma(n,u=F(1,2**24)):
    need(n*u<1,'width')
    return n*u/(1-n*u)
def check(n):
    # Each entry and each product with unit input is exact in FP32.
    vec=[2.**-9]*256+[2.**-26]*(n-256)
    exact=F(1,2)+F(n-256,2**26)
    competitor=F(1,2)+F(1,2**18)
    sequential=0.
    for w in vec:sequential=f32(sequential+w)
    tree=reduce_pair(vec)
    need(F(sequential)<competitor<exact==F(tree)<1,'order counterexample')
    other=[2.**-9]*256+[2.**-18]+[0.]*(n-257)
    need(F(reduce_pair(other))==competitor,'other arm')
    z=0.
    for w in other:z=f32(z+w)
    need(F(z)==competitor,'other sequential')
    return dict(exact=float(exact),competitor=float(competitor),sequential=sequential,tree=tree,
        lost=float(exact-F(sequential)),sequential_gamma=float(gamma(n)),tree_gamma=float(gamma(1+(n-1).bit_length())))
def main(source,target):
    cache=None if source=='-' else Path(source)
    packet=json.load(sys.stdin) if cache is None else None
    def get(i):
        oid=OID[i]
        if cache is None:b=base64.b64decode(packet[str(i)],validate=True)
        else:
            p=cache/oid
            need(p.is_file() and not p.is_symlink() and p.stat().st_size<64000,'cache')
            b=p.read_bytes()
        need(sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid,'git')
        return json.loads(b)
    old=get(13702);writer=get(13707)
    need(not old['includes_accumulation'] and not old['includes_network_dynamics'] and not old['scores_new_data'],'scope')
    need(not writer['scored_as_new_data'] and not writer['production'],'scope')
    need(all(v==sum(arm[k]for arm in writer['sizes'].values())for k,v in writer['total'].items()),'totals')
    out=dict(source=OID,sizes={},fractions=0,upper_failures=[])
    for key,r in writer['sizes'].items():
        n=r['width'];d=old['cases'][key];x=d['bound']
        b={k:F(v['numerator'],v['denominator'])for k,v in x.items()}
        for k,v in x.items():
            if F(v['upper'])<b[k]:out['upper_failures'].append([key,k])
            out['fractions']+=1
        need(n==d['width'] and n*n==r['parent']['edited_scalars'] and r['parent']['drive_matrices']==1,'width')
        need(r['updated_bytes']==4*r['packed_words'] and r['mix_calls_weights']==2*n*r['rows'],'writer')
        Q=2**48;S=2**62
        need(old['mass']==Q and old['grid']==S,'integer scales')
        xi=F(24,2**80)+F(36,Q)
        check_ids=dict(palette=b['palette_max']==b['base_component_bound']+b['state_component_bound'],
            base=b['base_component_bound']==b['max_base_coordinate']+F(1,2*S),
            correction=b['state_component_bound']==(F(1,4)+F(8,Q))*b['max_state_coordinate']+F(1,2*S),
            word=b['binary32']==b['palette_max']/2**24,
            quantization=b['quantization']==b['base_coordinate_error']+b['state_coordinate_error']/4+F(8,Q)*b['max_state_coordinate']+F(1,S),
            real=b['real_simplex_extra']==xi*(b['max_base_coordinate']+b['base_coordinate_error']),
            geometry=b['intrinsic_projection']==b['active_gram_infinity']/2+b['cross_gram_infinity']/4,
            sqrt_upper=b['projection_multiplier']**2>=F(n*n,2)*(1+b['normalized_gram_infinity']),
            additive_weight=b['weight']==b['binary32']+b['quantization'],
            l1=b['per_hidden_l1']==b['weight'],linf=b['per_hidden_linf']==n*b['weight'],
            directions=b['all_input_directions']==b['intrinsic_projection']+b['projection_multiplier']*b['weight'],
            simplex=b['original_simplex_all_inputs']==b['all_input_directions']+xi/2)
        need(all(check_ids.values()),'derived inequalities')
        u=F(1,2**24)
        l=(n-1).bit_length()
        A=F(1,2)+(1+u)*b['palette_max']*b['projection_multiplier']
        base=b['original_simplex_all_inputs']
        eps_seq=base+gamma(n+1)*A
        eps_pair=base+gamma(l+2)*A
        eps_wide=base+gamma(l+1,F(1,2**53))*A
        eps_cast=eps_wide+u*(1+eps_wide)
        def upper(a):
            v=float(a)
            return math.nextafter(v,math.inf) if F(v)<a else v
        estimates=dict(fp32_sequential=upper(eps_seq),fp32_balanced=upper(eps_pair),fp64_balanced=upper(eps_wide),fp64_balanced_then_fp32=upper(eps_cast))
        parent=r['parent']
        out['sizes'][key]=dict(width=n,parent_parameters=parent['parameters'],edited_scalars=n*n,
           parent_fraction=n*n/parent['parameters'],logical_bytes=r['logical_bytes'],packed_update=r['updated_bytes'],
           max_weight_gap=r['max_weight_gap'],max_output_gap=r['max_output_gap'],recorded_mismatches=sum(r['changed_scalars']),accumulation=estimates,
           rows=r['rows'],identities=check_ids,per_hidden_linf=float(b['per_hidden_linf']),
           original_simplex_upper=x['original_simplex_all_inputs']['upper'],control=check(n))
    out['total']=writer['total']
    print(json.dumps(out,sort_keys=True))
    if target!='-':
        with Path(target).open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
if __name__=='__main__':main(*sys.argv[1:])
