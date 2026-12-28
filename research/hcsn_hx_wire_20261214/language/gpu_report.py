"""Rebuild paired language comparisons from archived Colab runs."""
import sys,json,statistics as stat
from pathlib import Path
import numpy as np
from data import HASH
HERE=Path(__file__).resolve().parent

def read(path):
    r=json.loads((HERE/path).read_text())
    assert r['hash']==HASH and r["split"]==[1003854,55770,55770]
    assert r["tokens"]==4997120 and r["test_tokens"]==55680 and "T4" in r["device"]
    data={}
    for row in r['rows']:
        t,s=row['tag'],row['seed']
        assert row['future']<2e-5 and row['params']==264513+16384*2*(t=='wide')
        assert len(row['val'])==5 and row['chosen']==np.argmin(row['val'])+1
        assert len(row['chunks'])==15 and abs(np.mean(row['chunks'])-row['bpc'])<7.e-6
        assert min(row['seconds'],row['peak_MB'],row['bpc'])>0
        assert s not in data.setdefault(t,{})
        data[t][s]=row
    assert all(sorted(v)==[13,41,97] for v in data.values())
    return data

def render(data,pairs):
    print("| 模型 | 参数 | 测试 BPC 13 / 41 / 97 | 均值 | 训练秒中位 | 峰值 MB 中位 |")
    print("|---|---:|---:|---:|---:|---:|")
    for name,results in data.items():
        b=[r['bpc'] for r in results.values()]
        fmt=' / '.join(f'{v:.5f}' for v in b)
        sec,mem=[stat.median(r[k] for r in results.values()) for k in ['seconds','peak_MB']]
        print(f"| {name} | {results[13]['params']} | {fmt} | {np.mean(b):.5f} | {sec:.3f} | {mem:.2f} |")
    print("\n| 差值方向 | ΔBPC | 种子差范围 | 获胜块组 | 配对重抽区间 |")
    print("|---|---:|---:|---:|---:|")
    boot=np.random.default_rng(1618).integers(15,size=(20000,15))
    for a,b in pairs:
        z=np.array([np.subtract(data[a][s]['chunks'],data[b][s]['chunks']) for s in [13,41,97]])
        seed=z.mean(1)
        chunk=z.mean(0)
        lo,hi=np.quantile(chunk[boot].mean(1),[.025,.975])
        print(f"| {a} − {b} | {z.mean():+.5f} | [{min(seed):+.5f}, {max(seed):+.5f}] | {sum(chunk<0)}/15 | [{lo:+.5f}, {hi:+.5f}] |")
    print()

if __name__=="__main__":
    a=read('colab.json')
    assert set(a)=={'hx','leak','front','front_leak','attn','hybrid'}
    print("## 第一轮，同参数与二阶消滞对照\n")
    render(a,[('hx','leak'),('hx','attn'),('front','front_leak'),('hybrid','attn')])
    if (HERE/'extended.json').is_file():
        b=read('extended.json')
        assert set(b)=={'A','B','rope','wide','alibi','leak'}
        print("## 第二轮，直接债损与相对位置对照\n")
        render(b,[(x,y) for x in ('A','B') for y in ('leak','rope','wide','alibi')])
        print('相同泄漏对照跨两次运行的最大 BPC 差为 %.7f。'%max(abs(a['leak'][s]['bpc']-b['leak'][s]['bpc']) for s in a['leak']))
