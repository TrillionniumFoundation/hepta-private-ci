"""Report the actual zero-gradient compilation, native replay and same-exposure controls."""
from pathlib import Path
import json
import numpy as np
ROOT=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def main():
    sealed=read(ROOT/'training-seal.json')['selections'];result=read(ROOT/'results.json')
    lines=['# 把双字节历史直接写入 9,897,792 参数的四层纯末壁语言网络','',
           '四层网络未做一次反向传播就能使用前一字节与当前字节的联合历史。每次实验只对训练字节计数、用官方开发面板在八个事先列明的候选中选择，然后实际写出完整 FP32 参数。所有跨层张量仍是冻结的 64 条金融轨迹期望末壁。三个规模的全部权重封存后才打开官方测试字节。此设计验证了可编程的两字节条件模型。','',
           '## 预测效果','',
           '|训练标签暴露|选择策略 / 回退强度 τ|实际全价网络测试 BPB|精确裸二元|用全部历史表的裸三元|关 put 后重编网络|普通交互重编网络|获选历史覆盖测试位置 %|',
           '|---:|---|---:|---:|---:|---:|---:|---:|']
    for n,a in sealed.items():
        r=result['rows'][n];m=r['native'];t=r['table']
        lines.append(f"|{int(n):,}|{a['selected']['selector']} / {a['selected']['tau']}|{m['full']['test']:.5f}|{t['bigram']['test']:.5f}|{t['trigram']['test']:.5f}|{m['off']['test']:.5f}|{m['ordinary']['test']:.5f}|{100*r['test_lookup_coverage']:.1f}|")
    lines.extend(['','测试面板由官方测试流等距的 512 个不重叠窗口、10,752 个输出目标组成。每个窗口重新开始历史，不跨窗口偷取上一字节。完整测试流按相同窗口格式得到 '+f"{result['official_test_scored_targets']:,}"+' 个目标。全流由已与部署网络逐类校验的解析概率表打分。','',
                  '|训练标签暴露|网络测试 BPB 减裸二元 [配对区间]|网络测试 BPB 减裸三元 [配对区间]|全流编译模型 BPB|全流裸二元|全流裸三元|',
                  '|---:|---:|---:|---:|---:|---:|'])
    for n in sealed:
        r=result['rows'][n];q=r['pairs'];t=r['table']
        fmt=lambda key: f"{q[key]['full_minus_control']:+.4f} [{q[key]['fixed_block_iid_95'][0]:+.4f},{q[key]['fixed_block_iid_95'][1]:+.4f}]"
        lines.append(f"|{int(n):,}|{fmt('bigram')}|{fmt('trigram')}|{t['compiled']['full_test']:.5f}|{t['bigram']['full_test']:.5f}|{t['trigram']['full_test']:.5f}|")
    lines.extend(['','区间按固定官方面板的 512 个窗口配对重抽 5,000 次，仅作面板差异描述。相邻文本可能相关；不能把这些区间推广为换语料或换生成任务的不确定性。官方 WikiText-2 测试在此前的一阶实验已经使用，本次隔离控制的是新方法选参。','',
                  '## 编译为什么成立','',
                  '前三个物理层沿用已验证的单字节 one-hot 末壁构造，第四层的延迟位 4 与当前位 5 组合为二阶响应。前四位固定 1/2 后，剩余的期望壁可精确写为 A+Bp+Cq+Dpq。观察训练语料出现次数最多的 96 个当前字节、32 个前一字节，并只为 128 对选中的联合历史保留单元。前一字节的概率用 1/2 或 3/4，当前字节用 1/4 或 3/4；窗口起点缺少前一字节时，填充值 1/2 自然解码为没有激活的前一字节类别。先解出单变量再扣除联合单元的两个主效应，得到每个选中历史的 0/1 指示。全价及去看跌表的实际二阶脉冲幅度分别为 −0.0188253 和 −0.0181764。普通非金融表也有非零二阶项，故能编译同一个模型。','',
                  '为让 LayerNorm 能保留这些指示，将每个布尔量编码为 ±1，把两列正交的零均值对比向量放进各自三个坐标，256 列共用 384 个坐标，嵌入原有 448 维。末层之前的向量均值与范数固定，读出可以准确写出回退分布的 log 概率和选中二字节条件的增量。常见字节用自己的基线，其他字节合并为一个回退类。只用同一数据量的真实下一字节计数；平滑后的条件分布按开发集选择回退强度。','',
                  '## 冷启动、实际权重与失效检查','',
                  '|标签暴露|读训练+开发 s|计数 s|特征与开发选参 s|全价写参数 s|原图开发验证 s|保存完整 FP32 s|全价冷启动至保存 s|三组完整验证/压缩冷时钟 s|非零参数槽位|',
                  '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|'])
    for n,a in sealed.items():
        m=a['models']['full'];lines.append(f"|{int(n):,}|{a['read_train_and_validation_s']:.3f}|{a['counts_s']:.3f}|{a['summarize_counts_s']+a['choose_write_model_s']:.3f}|{m['cpu_analytic_write_s']:.3f}|{m['native_dev_score_s']:.3f}|{m['save_native_s']:.3f}|{a['full_cold_through_selected_native_save_s']:.3f}|{a['all_variants_verify_compress_cold_s']:.3f}|{m['nonzero']:,}|")
    mx=max(i['verification']['all_65792_contexts_logp_max'] for s in sealed.values() for i in s['models'].values())
    fp=max(i['verification']['full_forward_96_sequences_logp_max'] for s in sealed.values() for i in s['models'].values())
    pmax=max(i['verification']['prefix_error'] for s in sealed.values() for i in s['models'].values())
    cmax=max(i['verification']['clamped_fourth_port_error'] for s in sealed.values() for i in s['models'].values())
    lines.extend(['',f'每个权重文件约 39.6 MB，物化后用 gzip 无损保存，再读出对原始字节 SHA-256；部署读取的是现有 Model 的真实 state_dict。所有臂与暴露上，穷举 65,536 种前一/当前字节，加 256 种窗口起始条件，存储的末层系数与目标 log 概率最大误差为 {mx:.3g}；96 条混合原图完整前向的最大误差为 {fp:.3g}。未来字节干预前缀变化为 {pmax:.3g}；固定第四末壁后输入替换的输出变化为 {cmax:.3g}。首版稠密正交实现发生约 10⁻² 的数值抵消，按同一模型改用稀疏局部正交基。在最终计时前，高内存批评估用于最大暴露时曾中断，三个最终时钟均由同一低内存路径从头获得。','',
                  '8,388,608 为样本暴露数，抽样允许重复。该档使用 12,483 个完整批次再加下一批的前 32 个目标；没有按完整批次向上取整。冷启动使用单 CPU 核、FP32、一次进程/暴露，计入准备、真实标签统计、规则选择、原图验证和写权重。官方测试评分及事后正确性核对另计。不能将稀疏编译器的冷时钟解释为直接学到了近千万个独立参数，或较低的通用预训练墙钟。此次为 128 个真二字节条件上的可行构造，裸三元和非金融等维交互是判断其剩余差距的直接参照。所有原始选择、逐窗口结果、代码与九个可部署权重见同目录。'])
    (ROOT/'REPORT.zh.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
