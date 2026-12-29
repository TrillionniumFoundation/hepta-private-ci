"""Render all numeric comparison rows from the independently checked receipt summary."""
from pathlib import Path
import json

def render(data):
    g=data['overall']
    seeds=data['seeds']
    def fmt(items,kind='.6f'):
        return ' / '.join(format(v,kind) for v in items)
    def head(title,labs,quantities):
        print('##',title)
        print()
        print('|'+labs+'|')
        print('|---|'+'---:|'*quantities)
    print('# P484　逐种子观测与配对')
    print()
    print('表内 NLL 单位为 nats/byte。风险取 PG12 按块等权的指数风险，时间为秒。负差值表示前一项更低。')
    print()
    head('逐行核对','种子及组别|实际选中更新|PG11|PG12|风险|墙钟|CPU',6)
    for r in data['per_seed']:
        for key in r['order']:
            row=r['rows'][key]
            print('|{} {}|{}|{:.6f}|{:.6f}|{:.6f}|{:.3f}|{:.3f}|'.format(r['seed'],key,row['selected_update'],row['pg11'],row['pg12'],row['risk'],row['wall'],row['cpu']))
    print()
    head('预登记差分','种子及差分|Δ PG11|Δ PG12|Δ 风险|Δ 墙钟|Δ CPU',5)
    for k in ('default.B-A','default.C-B','gru32.B-A','gru32.C-B'):
        for i,r in enumerate(g['differences'][k]['per_seed']):
            print('|{} {}|{:+.6f}|{:+.6f}|{:+.6f}|{:+.3f}|{:+.3f}|'.format(seeds[i],k,r['pg11'],r['pg12'],r['risk'],r['wall'],r['cpu']))
    print()
    head('旧版 fast 和 GRU29 对接','种子及组别|新减旧 NLL|新减旧 bits/byte|新减旧块风险|新减旧记录用时',4)
    for r in data['per_seed']:
        for k,o in r['upstream'].items():
            d=o['delta']
            print('|{} {}|{:+.9e}|{:+.9e}|{:+.9e}|{:+.3f}|'.format(r['seed'],k,d['nll_nats_per_byte'],d['bits_per_byte'],d['chunk_entropic_risk_nats'],o['observed_wall_difference_s']))
    print()
    print('用时差只核对历史记录，平台环境与计时起止不同。')
    print()
    head('验证 NLL 的等更新次数诊断','种子及模型|C25−A100|C25−B100|C50−B100',3)
    for k,d in g['validation_diagnostic'].items():
        for i,seed in enumerate(seeds):
            print('|{} {}|{:+.6f}|{:+.6f}|{:+.6f}|'.format(seed,k,d['C25_minus_A100'][i],d['C25_minus_B100'][i],d['C50_minus_B100'][i]))
    print()
    print('C25、C50 是第 25 和第 50 个大步，分别已更新 100 和 200 次。A100、B100 均更新 100 次。')
    print()
    head('排除短尾后的条件下界','较高损失项减较低损失项的假设方向|'+'|'.join(str(i) for i in seeds),len(seeds))
    for name in ('default','gru32'):
        a=g['differences'][name+'.C-B']['conditional_full_chunk_advantage_nats_lower']
        b=g['conditional_bigram_minus_C_full_lower_nats'][name]
        print('|'+name+' B 减 C|'+fmt(a,'.1f').replace(' / ','|')+'|')
        print('|二元基线减 '+name+' C|'+fmt(b,'.1f').replace(' / ','|')+'|')
    print()
    print('单位为仅完整块的总 nats。下界为负的项无方向判断。该表依赖 METHODS484.md 的附加假设，未取得实际逐块分数。')

if __name__=='__main__':
    render(json.loads(Path(__file__).with_name('results484.json').read_bytes()))
