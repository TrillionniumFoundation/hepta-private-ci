# 分支源码复核与 HIA 构建条件

[分支树](ARTIFACTS_ZH.md)给出历史差异中不在基线任何路径下的 44,762 个对象。对其中的系统语言与 HIA 源码，按扩展名取 C、C++、CUDA、头文件、Rust、Java、JS、MJS、HIA、HIAASM 和 HEPTA。每个 [索引项](system_sources_index.json)记录 Git 对象、路径、一个精确提交及该路径和对象组合出现的分支头数。逐个从 GitHub 取字节，并用 Git 对象头与实际长度重新验证身份。

| 复核层级 | 数量 | 能够说明什么 |
|---|---:|---|
| 路径与对象组合 | 723 | 部分相同源码存于多个目录 |
| 唯一对象 | 695 | 6,871,859 字节，按字节换行计 151,751 行。其余 44,067 个历史对象未在这一步逐个读入 |
| HIA 源文件 | 117 | 107 份 .hepta、5 份 .hia、5 份 .hiaasm |
| 直接通过 Core 解析 | 115 | 仅两份需要拼接 |
| 默认导出生成目标文件 | 54 | 固定编译器和 Linux x86-64 |
| 额外给定借用缓冲区导出规则 | 60 | 对所有带读写缓冲参数的函数试给 1 MiB 上限。只证明存在可编译配置 |
| 按原构建关系单独复核 | 3 | 包括两个源码片段和一个内部函数不可导出的模块 |

**三项逐一解决。** [transition.hepta 的构建](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_temporal_20261229/temporal.py)需要先放置 q48.hepta，再导出五个 8192 字节上限的入口。[continuous.hepta 的构建](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/tools/hcsn/native24_mapping_20261228/continuous.py)从 binary32_edit.hepta 取 add32 段放入模块头后。稀疏闭包只导出 sparse_closure，内部 sparse_threshold 不符合外部入口返回类型。[原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/fused_v1/build_attempt2/build.json)的目标文件摘要与本次产物一致。初次失败均保留。

最终 117 份都有对应的目标文件构建记录，其中包含组合模块。没有在本次批审中链接或运行历史产物，也没有对其余 578 份系统语言对象做整套编译。[历史 Q38 源文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/precision_v2/native_v1/core.hepta)与本轮使用的 [Q38](hia_q38.hepta) 逐字节一致，Core、目标对象和编译器实现摘要也与[之前的联合实验](hia_joint.json)相同。该核来自已有研究。新贡献包括将它接入三档手填骨干、终态分离实验和受约束的反馈控制。

[动作与后备选择的独立复算](role_comparison_ZH.md)给出运行意义的反例。即使 HIA 能编译，缺少真实首路失败和后备结果，仍不能发出执行指令。另有完整计数因定点量化跨界而暂缓的情况。

## 复现

使用含索引内对象的完整仓库。固定 [Hepta 编译器](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675)作为 PYTHONPATH。也可用按 Git 对象名放置的只读原始字节目录替换 --checkout 为 --cache。

~~~sh
PYTHONPATH="$HEPTA_SRC" python system_sources.py --checkout "$ROOT" --out "$OUT/system_sources.json"
cmp "$OUT/system_sources.json" results/system_sources.json
~~~

[复核脚本](system_sources.py) · [编译与失败分类](results/system_sources.json) · [后备动作算术结果](results/role_comparison.json)
