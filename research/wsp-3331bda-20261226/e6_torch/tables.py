"""Render all principal controls from immutable receipts. No fitting or scoring."""
from pathlib import Path
import json
from hashlib import sha256

def read(d):
    src=(d/'seal.json').read_bytes()
    s=json.loads(src)
    v=json.loads((d/'results.json').read_bytes())
    if sha256(src).hexdigest()!=v['seal']:
        raise ValueError('mixed receipts')
    return s,v

def render(s,v):
    rows=[]
    def line(txt=''):
        rows.append(txt)
    net=s['torch']
    line('# 完整四组训练和新世界比较')
    line()
    line('每行是一套预先固定的策略。训练和评分的设备不同。原件标作 zero，求解与回传顺序见 [复核步骤](REPLAY.md)。')
    line()
    line('## 同一批次耗时')
    line()
    line('每次同时计算四组，单位毫秒。短程项是对应轨迹到该次保存为止的累计时间。只记录单次运行。')
    line()
    line('|过程|整批累计毫秒|')
    line('|---|---:|')
    for k in ['warmup',*net['methods']]:
        line(f"|{k}|{1000*net['seconds'][k]:.3f}|")
    for i,(tag,name) in enumerate(zip(net['groups'],['阈值交换','时钟错位','驱动表错位','无故障空白'],strict=True)):
        line()
        line('## '+name)
        line()
        line('前两个数值为校准目标，末列为校准动作偏离数。投影最优差的上界由有理数重算并向上取整。蒸馏方法优化另一个目标。')
        line()
        line('|方法|投影损失|蒸馏损失|投影最优差上界|距直接解范数|干净 / 受损动作|')
        line('|---|---:|---:|---:|---:|---:|')
        for method in ['zero',*net['methods']]:
            a,b,g,h=net['metrics'][method][i]
            r=s['host'][tag]['notes'][method]
            upper=r['certificate'][1]
            import decimal
            with decimal.localcontext() as ctx:
                ctx.rounding=decimal.ROUND_CEILING
                value=format(decimal.Decimal(upper),'.3e') if upper else '0'
            line(f"|{method}|{a:.9g}|{b:.9g}|{value}|{r['distance']:.5g}|{r['clean_flips']} / {r['fault_flips']}|")
        line()
        if tag=='clean':
            line('空白组全部只运行干净接口，不计为额外的故障实验。')
        else:
            line('前两项分别为相对未注入原件的完整计划差异数。其余列在受损接口计。第三项是相对直接解的计划差异数。调用与费用按独立律计。')
        line()
        line('|方法|干净计划差|受损计划差|与直接解差|自有律 J|独立律 J|调用|费用|')
        line('|---|---:|---:|---:|---:|---:|---:|---:|')
        group=['zero',*net['methods']]
        if tag!='clean':
            group+=['adapter']
        for method in group:
            mode='clean' if tag=='clean' else 'fault'
            a=v['results'][tag+'/clean/'+('zero' if method=='adapter' else method)]['diagnostics']
            r=v['results'][tag+'/'+mode+'/'+method]
            b=r['diagnostics']
            fl='—' if tag=='clean' else str(b[1])
            ca='—' if method=='adapter' else str(a[1])
            line(f"|{method}|{ca}|{fl}|{b[3]}|{r['own'][0]:.7f}|{r['independent'][0]:.7f}|{r['independent'][3]:.4f}|{r['independent'][4]:.6f}|")
        if tag!='clean':
            line()
            line('受损接口对直接解的 J 配对差和区组重抽 95% 描述性区间。')
            line()
            line('|方法|自有律|独立律|')
            line('|---|---:|---:|')
            for method in group:
                r=v['results'][tag+'/fault/'+method]
                def display(k):
                    d,l,h=r[k+'_vs_solve']
                    return f'{d:+.7f} [{l:+.7f}, {h:+.7f}]' if d or l or h else '0 [0, 0]'
                line(f"|{method}|{display('own')}|{display('independent')}|")
    return '\n'.join(rows)+'\n'

if __name__=='__main__':
    print(render(*read(Path(__file__).resolve().parent)),end='')
