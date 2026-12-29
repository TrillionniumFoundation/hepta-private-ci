"""Explicit short-circuit CFG for the frozen terminal-control scalar contract."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
NAME='wsp_root_terminal_control'
def op(code,args,name,typ='bool',attrs=None):return {'op':code,'args':args,'out':[{'name':name,'type':typ}],'attrs':attrs or {}}
def const(name,value):return op('const',[],name,'u64',{'value':value})
def params(prefix,names):return [{'name':prefix+n,'type':'u64'} for n in names]
def branch(cond,yes,ya,no,na):return {'op':'branch','cond':cond,'then':{'target':yes,'args':ya},'else':{'target':no,'args':na}}
def main():
    fnparams=params('',('phase','parent','root','price','q4','q5'));blocks=[]
    ops=[const('e_one',1),const('e_five',5),const('e_bad_phase',11),const('e_bad_action',7),const('e_bad_root',8)]
    for arg,limit in [('phase','e_one'),('parent','e_five'),('root','e_one')]:ops.append(op('compare.le',[arg,limit],'e_valid_'+arg))
    ops += [op('bool.and',['e_valid_phase','e_valid_parent'],'e_two_valid'),op('bool.and',['e_two_valid','e_valid_root'],'e_all_valid'),op('select',['e_valid_parent','e_bad_root','e_bad_action'],'e_action_error','u64'),op('select',['e_valid_phase','e_action_error','e_bad_phase'],'e_error','u64')]
    blocks.append({'id':'entry','params':fnparams,'ops':ops,'term':branch('e_all_valid','location',['phase','parent','root','price','q4','q5'],'done',['e_error'])})
    ops=[const('l_one',1),const('l_four',4),op('compare.eq',['l_root','l_one'],'l_at_root'),op('compare.ge',['l_parent','l_four'],'l_terminal'),op('bool.and',['l_at_root','l_terminal'],'l_active')]
    blocks.append({'id':'location','params':params('l_',('phase','parent','root','price','q4','q5')),'ops':ops,'term':branch('l_active','price_gate',['l_phase','l_parent','l_price','l_q4','l_q5'],'done',['l_parent'])})
    ops=[const('p_mask',(1<<63)-1),const('p_finite_max',0x7fefffffffffffff),const('p_lower',0x3f9eb851eb851eb8),const('p_upper',0x3fbeb851eb851eb8),const('p_bad',6),op('bit.and',['p_price','p_mask'],'p_magnitude','u64'),op('compare.le',['p_magnitude','p_finite_max'],'p_finite'),op('compare.lt',['p_price','p_lower'],'p_below'),op('compare.gt',['p_price','p_upper'],'p_above'),op('bool.or',['p_below','p_above'],'p_scope'),op('bool.and',['p_finite','p_scope'],'p_active'),op('select',['p_finite','p_parent','p_bad'],'p_other','u64')]
    blocks.append({'id':'price_gate','params':params('p_',('phase','parent','price','q4','q5')),'ops':ops,'term':branch('p_active','phase_gate',['p_phase','p_parent','p_q4','p_q5'],'done',['p_other'])})
    ops=[const('t_one',1),const('t_need',10),op('compare.eq',['t_phase','t_one'],'t_select')]
    blocks.append({'id':'phase_gate','params':params('t_',('phase','parent','q4','q5')),'ops':ops,'term':branch('t_select','scores',['t_parent','t_q4','t_q5'],'done',['t_need'])})
    ops=[const('s_mask',(1<<63)-1),const('s_max',0x7fefffffffffffff),const('s_bad',9)]
    for q in ('q4','q5'):
        ops += [op('bit.and',['s_'+q,'s_mask'],'s_'+q+'_magnitude','u64'),op('compare.le',['s_'+q+'_magnitude','s_max'],'s_'+q+'_finite')]
    ops.append(op('bool.and',['s_q4_finite','s_q5_finite'],'s_valid'))
    blocks.append({'id':'scores','params':params('s_',('parent','q4','q5')),'ops':ops,'term':branch('s_valid','choose',['s_parent','s_q4','s_q5','s_q4_magnitude','s_q5_magnitude'],'done',['s_bad'])})
    ops=[const('c_zero',0),const('c_four',4),const('c_five',5),const('c_sign',1<<63)]
    for q in ('q4','q5'):
        ops += [op('compare.eq',['c_'+q+'_magnitude','c_zero'],'c_'+q+'_zero'),op('select',['c_'+q+'_zero','c_zero','c_'+q],'c_'+q+'_normalized','u64'),op('compare.ge',['c_'+q+'_normalized','c_sign'],'c_'+q+'_negative'),op('bit.not',['c_'+q+'_normalized'],'c_'+q+'_inverse','u64'),op('bit.xor',['c_'+q+'_normalized','c_sign'],'c_'+q+'_positive_key','u64'),op('select',['c_'+q+'_negative','c_'+q+'_inverse','c_'+q+'_positive_key'],'c_'+q+'_key','u64')]
    ops += [op('compare.gt',['c_q4_key','c_q5_key'],'c_choose_four'),op('compare.gt',['c_q5_key','c_q4_key'],'c_choose_five'),op('select',['c_choose_four','c_four','c_parent'],'c_four_or_parent','u64'),op('select',['c_choose_five','c_five','c_four_or_parent'],'c_result','u64')]
    blocks.append({'id':'choose','params':params('c_',('parent','q4','q5','q4_magnitude','q5_magnitude')),'ops':ops,'term':{'op':'ret','values':['c_result']}})
    blocks.append({'id':'done','params':params('d_',('answer',)),'ops':[],'term':{'op':'ret','values':['d_answer']}})
    count=sum(len(b['ops']) for b in blocks);assert count==60 and len(blocks)==7
    core={'schema':'hepta.hia.program.v8','module':NAME,'exports':[NAME],'functions':[{'name':NAME,'params':fnparams,'returns':['u64'],'effects':[],'entry':'entry','blocks':blocks}]}
    raw=(json.dumps(core,sort_keys=True,separators=(',',':'))+'\n').encode();(ROOT/'ROOT_TERMINAL_CONTROL.core.json').write_bytes(raw)
    print(json.dumps({'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'blocks':len(blocks),'operations':count}))
if __name__=='__main__':main()
