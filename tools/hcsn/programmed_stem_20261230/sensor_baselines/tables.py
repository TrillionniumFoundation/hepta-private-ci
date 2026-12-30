"""Generate human-readable comparisons from the compact rows. No label selection."""
from pathlib import Path
from fractions import Fraction
import json

HERE = Path(__file__).resolve().parent
ORDER = ('identity','0.1B','0.5B','1B')
MODES = ('full','attention','raw')
NAMES = dict(full='HCSN',attention='固定注意力',raw='驱动展平')
PANELS = ('500','480 开发','480 复验','240')


def signed(n):
    return ('+' if n>0 else '')+str(n)


def row(values):
    print('| '+' | '.join(map(str,values))+' |')


def header(names):
    print()
    row(names)
    row(['---']*len(names))


def main():
    raw = json.loads((HERE/'RESULTS.json').read_bytes())['versions']
    totals = json.loads((HERE/'VERIFY.json').read_bytes())['summary']
    print('# 四组逐项结果')
    print('\n对齐为三路同时正确的条数。末列按对齐、错开笔迹、错开图像、错开语音、三者各异、洗牌的顺序列出误接条数。')
    for tier in ORDER:
        print('\n## '+tier)
        header(['组','表示','笔迹','图像','语音','对齐','误接合计','六种排列误接'])
        for j,name in enumerate(PANELS):
            for mode in MODES:
                v = raw[tier]['fields'][mode]['panels'][j]
                row([name,NAMES[mode],*v[0],v[1],v[2],' / '.join(str(x[1]) for x in v[3])])
        for mode in MODES:
            w = totals[tier][mode]
            row(['合计',NAMES[mode],*w['sensors'],w['aligned'],w['harm'],
                 ' / '.join(str(x[1]) for x in w['controls'])])
        print('\n下表以同级 HCSN 为参照。各项的“增 / 失”是由错变对和由对变错的配对计数。最后一列为六种排列误接合计的净变化，正数表示误接增加。')
        header(['组','对照','笔迹增 / 失','图像增 / 失','语音增 / 失','对齐增 / 失','对齐净变','误接净变'])
        for j,name in enumerate(PANELS):
            for mode in MODES[1:]:
                changes,aligned,_ = raw[tier]['fields'][mode]['vs_full'][j]
                row([name,NAMES[mode],*[str(x[0])+' / '+str(x[1]) for x in changes+[aligned]],
                     signed(aligned[4]),signed(aligned[5])])
        for mode in MODES[1:]:
            w = totals[tier][mode]['vs_full']
            row(['合计',NAMES[mode],*[str(x[0])+' / '+str(x[1]) for x in w['sensors']+[w['aligned']]],
                 *map(signed,w['net'])])
    choices = [(k,m,totals[k][m]['aligned'],totals[k][m]['harm']) for k in ORDER[1:] for m in MODES]
    pareto = [u for u in choices if not any(v[2]>=u[2] and v[3]<=u[3] and
              v[2:]!=u[2:] for v in choices)]
    pareto.sort(key=lambda z:z[3])
    print('\n## 汇总双目标的非支配点')
    print('\n只按对齐正确越多、六种排列误接越少的两个指标检查九个设置。未给单项准确率与计算代价赋权。')
    header(['前缀','表示','对齐','误接','线性效用最优区间'])
    for k,m,c,h in pareto:
        lower,upper = [Fraction(0)],[]
        for _,_,a,b in choices:
            if b>h:
                lower.append(Fraction(a-c,b-h))
            if b<h:
                upper.append(Fraction(c-a,h-b))
        lo,hi = max(lower),min(upper) if upper else None
        region = (str(lo)+' 至 '+(str(hi) if hi is not None else '无穷')
                  if hi is None or lo<=hi else '空集')
        row([k,NAMES[m],c,h,region])
    print('\n以对齐正确减去 λ 倍误接总数作事后敏感性分析，λ 为非负数。端点并列。这一效用函数仅说明计数变化的影响，不代表用户风险偏好。')


if __name__=='__main__':
    main()
