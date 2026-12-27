"""Small independent symbolic interpreter for this unsigned acyclic Core."""
import z3
PARAMS=['phase','parent','root','price','q4','q5']
def interpret(c,words):
    assert c['schema']=='hepta.hia.program.v8' and c['exports']==['wsp_root_terminal_control'] and len(c['functions'])==1
    f=c['functions'][0];params=[{'name':x,'type':'u64'} for x in PARAMS]
    assert f['name']=='wsp_root_terminal_control' and f['params']==params and f['returns']==['u64'] and f['effects']==[]
    blocks={b['id']:b for b in f['blocks']};assert len(blocks)==len(f['blocks'])==7 and f['entry']=='entry' and blocks['entry']['params']==params
    assert sum(len(b['ops']) for b in blocks.values())==60
    definitions=set()
    for block in blocks.values():
        for p in block['params']:
            assert p['type']=='u64' and p['name'] not in definitions;definitions.add(p['name'])
        for op in block['ops']:
            assert len(op['out'])==1 and op['out'][0]['name'] not in definitions;definitions.add(op['out'][0]['name'])
    symbolic={}
    def visit(name,values,ancestors):
        assert name not in ancestors and len(ancestors)<7
        block=blocks[name];assert len(values)==len(block['params'])
        env={p['name']:v for p,v in zip(block['params'],values)}
        assert all(z3.is_bv(v) and v.size()==64 for v in env.values())
        for op in block['ops']:
            assert set(op)=={'op','args','out','attrs'} and len(op['out'])==1
            out=op['out'][0];assert out['name'] not in env
            args=[env[n] for n in op['args']];code=op['op']
            if code=='const':
                v=op['attrs']['value'];assert set(op['attrs'])=={'value'} and not args and type(v) is int and 0<=v<1<<64
                e=z3.BitVecVal(v,64)
            else:
                assert op['attrs']=={}
                if code=='compare.le':e=z3.ULE(*args)
                elif code=='compare.ge':e=z3.UGE(*args)
                elif code=='compare.lt':e=z3.ULT(*args)
                elif code=='compare.gt':e=z3.UGT(*args)
                elif code=='compare.eq':e=args[0]==args[1]
                elif code=='bit.and':e=args[0]&args[1]
                elif code=='bit.xor':e=args[0]^args[1]
                elif code=='bit.not':e=~args[0]
                elif code=='bool.and':e=z3.And(*args)
                elif code=='bool.or':e=z3.Or(*args)
                elif code=='select':e=z3.If(*args)
                else:raise ValueError('Unreviewed operation '+code)
            assert (out['type']=='u64' and z3.is_bv(e) and e.size()==64) or (out['type']=='bool' and z3.is_bool(e))
            env[out['name']]=e
        symbolic.update(env);term=block['term']
        if term['op']=='ret':
            assert set(term)=={'op','values'} and len(term['values'])==1
            result=env[term['values'][0]];assert z3.is_bv(result) and result.size()==64;return result
        assert term['op']=='branch' and set(term)=={'op','cond','then','else'} and z3.is_bool(env[term['cond']])
        def edge(k):
            e=term[k];assert set(e)=={'target','args'}
            return visit(e['target'],[env[n] for n in e['args']],ancestors+(name,))
        return z3.If(env[term['cond']],edge('then'),edge('else'))
    actual=visit('entry',words,())
    aux={k:symbolic[v] for k,v in {'price_valid':'p_finite','scope':'p_scope','scores_valid':'s_valid','choose_four':'c_choose_four','choose_five':'c_choose_five'}.items()}
    return actual,aux
