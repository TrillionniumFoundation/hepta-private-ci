from pathlib import Path


def prepare(code):
    body=Path(__file__).with_name("root.cuh").read_text()
    code=code[:code.index('template<bool REV> __global__ void recurrent')]+body+'\n'+code[code.index('template<bool REV> __global__ void spike'):]
    start=code.index('        printf("],\\"release\\":[')
    end=code.index('        int zero=0;',start)
    code=code[:start]+code[end:]
    assert code.count('printf("],\\"files\\":[')==1
    for k,v in [
        ('"low","osc"', '"explicit","implicit"'),
        ('seed=503+rep*14','seed=919+rep*14'),('7+(run+rep)%4','7+(run+rep)%2'),
        ('(mode==8||mode==10?1.:.6)/D','1./D'),
        ('if(j==10)d*=25;', 'if(j==10)d*=16;'),
        ('else z=get(2*H);','else z=get(4*H);'),
        ('float htab[4096*8];','double htab[4096*8];'),
        ('F tab=mem(4096*8);','F tab=mem(4096*16);')]:
        assert k in code,k
        code=code.replace(k,v)
    assert code.count('printf("],\\"files\\":[')==1
    return code
