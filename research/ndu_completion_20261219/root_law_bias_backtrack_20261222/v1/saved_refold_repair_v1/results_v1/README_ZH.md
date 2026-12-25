# 固定回溯结果与独立保存结果重检

[完整结果报告](public/REPORT_ZH.md)保留六次实际尝试、严格区间与所有负行；[成本解释](cost_explanation_v1/REPORT_ZH.md)区分策略律下期望路径 MAC、完整评价计算和运行器费用。

公开归档共 5,226,876 字节，SHA256 为 `41a284060530c1a3781e1f6b30de6f9df933c45b8fd8be48e73d1f5f7c425374`。27 个原始字节分片全部位于 archive/parts，身份与次序见 [MANIFEST.json](archive/MANIFEST.json)。在本目录执行：

```bash
python3 -B archive/REASSEMBLE.py PUBLIC_RESULTS.tar.xz
mkdir extracted
tar -xf PUBLIC_RESULTS.tar.xz -C extracted
```

该归档包含十个完整公开成员，其中两个压缩 JSONL 分别保存全部 3,072 对标量和成本恒等式，TRIAL_METRICS.json 保存六次实际 bias 字值、步长、四门、全部负行。各成员身份见 [PUBLIC_ARCHIVE_VERIFICATION.json](PUBLIC_ARCHIVE_VERIFICATION.json)。重组程序使用 exclusive-create，已有输出会拒绝覆盖。

原始 260 件科学输出共 716,760,290 字节，以及新重检 103 件输出共 842,064 字节，均保留完整身份清单。公开归档提供声明的完整标量投影，未内嵌全部大数组和 Pstar_history；其原件仍保留。私有控制回包和私有核心归档未加入 Git。

原科学父过程退出 1 保留，新独立检查器实际退出 0。结果只覆盖固定训练域；USPS 复测、成本硬约束和真实多模态部署仍分别验收。上游 4,608 次 reverse API 调用继续计入训练来源。
