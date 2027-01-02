"""Recovery parser: extract already completed Rust test output; execute no model."""
import argparse,hashlib,json,re,struct
from pathlib import Path

def f64(bits):
    if type(bits) is not int or not 0 <= bits < 2**64:
        raise ValueError('exact unsigned 64-bit word required')
    return struct.unpack('<d',struct.pack('<Q',bits))[0]

def main():
    p=argparse.ArgumentParser();p.add_argument('stdout',type=Path);p.add_argument('--stderr',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    files=[];cases={};gains={};duplicates=0
    for stream,path in [('runner.stdout',a.stdout),('runner.stderr',a.stderr)]:
        raw=path.read_bytes();files.append(dict(stream=stream,path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
        for line_number,line in enumerate(raw.decode('utf-8').splitlines(),1):
            match=re.search(r'PHASE_PAIR_GATE_(CASE|GAIN) (\{.*\})',line)
            if not match:continue
            kind,encoded=match.groups();record=json.loads(encoded)
            key=(record['elapsed_micros'],record['report']) if kind=='CASE' else record['elapsed_micros'];target=cases if kind=='CASE' else gains
            if key in target:
                if target[key]['record']!=record:raise ValueError('conflicting repeated output')
                duplicates+=1;continue
            item=dict(stream=stream,line=line_number,record=record)
            if kind=='CASE':
                if len(record['posterior_bits'])!=16 or len(record['world_bits'])!=16:raise ValueError('posterior width')
                item['state_comparison']=[dict(state=i,rust=f64(x),world=f64(y),absolute_error=abs(f64(x)-f64(y))) for i,(x,y) in enumerate(zip(record['posterior_bits'],record['world_bits']))]
                item['maximum_state_absolute_error']=max(x['absolute_error'] for x in item['state_comparison'])
            target[key]=item
    if set(cases)!={(t,r) for t in (0,125000,500000,2000000) for r in (-1,1)} or set(gains)!={0,125000,500000,2000000}:raise ValueError('incomplete frozen output')
    result=dict(schema='hepta.phase-pair-gate-output-extraction.v1',recovery='Re-extracted from byte-identical retained nextest logs after local tmpfs reset. No Rust execution.',sources=files,duplicate_identical_records=duplicates,cases=[cases[k] for k in sorted(cases)],gains=[gains[k] for k in sorted(gains)],maximum_state_absolute_error=max(x['maximum_state_absolute_error'] for x in cases.values()))
    a.output_dir.mkdir(parents=True,exist_ok=True)
    (a.output_dir/'VALUE_STDOUT_EVIDENCE.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    lines=['# Pair 价值头实际测试输出提取（恢复版）','','仅解析已完成隔离门的原始日志，不运行 Rust、滤波器或独立世界。8 个预声明确定性案例，4 个时间点；不是统计独立样本。','',f"源 runner.stderr SHA256：`{files[1]['sha256']}`；runner.stdout 为 0 字节。",'', '| 时间（秒） | 报告 | Rust 成功概率 | 净值 | 动作 | 16 状态最大绝对差 |','|---:|:---:|---:|---:|:---:|---:|']
    for x in result['cases']:
        r=x['record'];q=r['net_value']+.25
        lines.append(f"| {r['elapsed_micros']/1e6:g} | {r['report']:+d} | {q:.17g} | {r['net_value']:.17g} | {r['choice']} | {x['maximum_state_absolute_error']:.17g} |")
    lines+=['','| 时间（秒） | 联合策略期望净值 | 边缘乘积策略 | 停钟策略 |','|---:|---:|---:|---:|']
    for x in result['gains']:
        r=x['record'];lines.append(f"| {r['elapsed_micros']/1e6:g} | {r['full']:.17g} | {r['product']:.17g} | {r['frozen_clock']:.17g} |")
    lines+=['',f"128 个状态比较的最大绝对差为 {result['maximum_state_absolute_error']:.17g}。比较阈值 2e-11 在运行前冻结；这不是任意参数的全域误差界。",'', '收益只是在所声明的两 C4 机械闸门、均匀先验、等概率相关传感报告、一次动作预算、收益 1 与成本 1/4 下的期望值；不是实测 UI 收益。2 秒时刻的联合策略正值及停钟负值同属此限定。','','本表只从 nextest 捕获的测试输出（实际保存在 runner.stderr）提取；各记录保留源流与原始行号，u64 位值用 Python 整数无损保留。','']
    (a.output_dir/'VALUE_STDOUT_SUMMARY.md').write_text('\n'.join(lines))
    print(json.dumps(dict(cases=len(cases),gains=len(gains),duplicates=duplicates,maximum_state_absolute_error=result['maximum_state_absolute_error']),sort_keys=True))

if __name__=='__main__':main()
