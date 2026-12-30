"""Reconstruct trial intervals from raw records, cardinality bound, and comparison tables."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run as S


def worst_case(n,bytes_):
    # Value signs vary freely; address order and queried subset remain fixed.
    # Each memory state yields one predicted binary word on a compulsory readout.
    deficit=max(0,n-8*bytes_)
    target=1<<deficit
    budget=0
    volume=term=1
    while volume<target:
        term=term*(n-budget)//(budget+1)
        budget+=1
        volume+=term
    return budget


def fmt(row):
    return ' / '.join(f'{x:g}' for x in row)


def report(root):
    load=lambda name:json.loads((root/name).read_bytes())
    doc=load('RESULTS.json')
    raw=load('TIMES.json')
    extra=load('EXTRA.json')
    S.need(doc['source']==S.sha((S.HERE/'stream.c').read_bytes()), 'C source')
    S.need(extra['source']==S.sha((S.HERE/'more.c').read_bytes()), 'control source')
    S.need(extra['primary']==S.sha((root/'RESULTS.json').read_bytes()), 'results pairing')
    out=['# 同一输入下的原始计时汇总','',
         '每个时间单元给出最小值 / 中位数 / 最大值。所有项均由原始日志重新聚合。空调用未扣除。','']
    for n in S.SIZES:
        a,b=doc['lengths'][str(n)],extra['sizes'][str(n)]
        main=raw[str(n)]
        t,q=S.data(n)
        S.need(S.sha(t.tobytes())==a['source'],'input')
        S.need(all(sorted(v)==sorted(S.METHODS) for v in main['schedule']), 'order coverage')
        S.need(a['times']==S.timings(main['trials']) and b['times']==S.timings(b['raw']),
               'median reconstruction')
        records={**main['trials'],**b['raw']}
        times={**a['times'],**b['times']}
        scores={**a['accuracy'],**b['accuracy']}
        S.need(all(len(group)==S.PASSES and all(len(u['raw'])==S.R for u in group)
                   for group in records.values()), 'timing sample size')
        for k in ('mode','collapsed','fir','full'):
            S.need(scores[k]['vs_target_max']<1.e-11,k)
        S.need(scores['tail']['max_error']<1.e-11,'tail')
        for k in ('kv','packed','address','slot','exact_scan'):
            S.need(scores[k]['correct']==n,k)
        out.extend([f'## N = {n}','',
            '衰减任务表示完整目标最大绝对误差，检索任务给出强制首选答对数。时间与空间口径见 README_ZH.md。','',
            '| 核 | 误差或答对数 | 全段 ms | 单步 ns | 含重置和预计算中位 ms | 状态 B | 额外常数 B | 进程峰值 KiB |',
            '|---|---:|---:|---:|---:|---:|---:|---:|'])
        for k,r in times.items():
            stat=scores[k]
            value=stat.get('correct',stat.get('max_error',stat.get('vs_target_max')))
            lifecycle=[(v[0]+v[1]+v[2]+item['setup_ns'])/1.e6
                       for item in records[k] for v in item['raw']]
            out.append('| '+' | '.join([k,f'{value:.6g}',fmt(r['total_ms']),fmt(r['isolated_ns']),
             f'{sorted(lifecycle)[4]:.6g}',str(r['persistent_bytes']),
             str(r['additional_constant_bytes']),fmt(r['peak_KiB'])])+' |')
        out.extend(['',f'同规模短调用基线为 {fmt(b["empty_call_ns"])} ns。',''])
    lower=worst_case(8192,640)
    out += [f'在 8,192 个独立二值地址上，若只保留 640 字节动态记忆，存在至少错 {lower} 个地址的输入。证明见 README_ZH.md。','']
    return '\n'.join(out)


if __name__=='__main__':
    text=report(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:
        f.write(text)
    print(text.splitlines()[-1])
