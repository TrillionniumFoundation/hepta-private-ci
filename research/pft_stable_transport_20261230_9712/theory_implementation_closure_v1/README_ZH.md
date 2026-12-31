# 保持性、分布式迭代与 Q/K 实现：独立审阅合并

本目录补齐三个已有研究对象的数学/实现接口，并保留两路独立审阅原文。

| 对象 | 本次接受的结论 | 仍须实际证据 |
| --- | --- | --- |
| LayerNorm结构保持 | 原结构域精确振幅，保护约束下凸最优值与对偶；序列界加入共同初始分布条件 | 真实结构参数、native统一误差、实际候选/未见任务 |
| 物理坐标分块PDHG | 共同对偶投影、严格步长、精确同步迭代收敛、三次collective账本 | binary64误差条件、多机通信和端到端速度 |
| 固定X/完整P的单头Q/K | 双range和centered-rank充要条件，规范乘积及最小绝对因子能量 | 父checkpoint最小编辑、RoPE/多头、最终输出识别内部P、F32/native |

## 阅读顺序

STRUCTURAL_RETENTION_ROOT_SUPPLEMENT_ZH.md 给出原稿补充，structural_minimax_peer/ 与 structural_pdhg_peer/ 保存完整独立审阅及身份。

attention_qk/ 中 V1R1 主稿是本目录的现行全文。Root只按独立终审修改两句总结：非零目标的最低费用因子仍非唯一；零目标的最低绝对费用只由两个零因子达到。全部公式、证明及反例不变。ROOT_EXACT_AMENDMENT_V1.json保留逐字修改；原V1仍由原Git blob保全。attention_qk_peer/ 审阅的是原V1，Root已核对其建议与实际修订完全一致。

对于单头问题，写 \(J=I-\mathbf1\mathbf1^\top/n\)、\(C=(\log P)J\)、\(Z=JX\)，原生乘积满足
\[
XMZ^\top=\alpha C,\quad \operatorname{rank}M\le r.
\]
已知X与完整正P时，两个不同的range条件及\(\operatorname{rank}C\le r\)精确刻画可行性，规范乘积是
\[
M_*=\alpha X^\dagger C(Z^\dagger)^\top.
\]
它唯一最小化乘积核范数，且该值等于零原点的两因子最小能量。真实父相对编辑费用含双线性交叉项，不能被该核范数公式替代。给定最终输出不等于给定P：非零常量values可使任意正P得到同一输出。

## 已有实现证据与未闭合项

本次推导/审阅没有新增科学执行。固定真实头部精确仿射求解结果已另推到a70d423807d68f5ef85ccedc47e8e273e2614922；其F32转换另行推进。结构PDHG的三维有限实现由同期d5062be761f0bda6b30b779f6c601c5d957ef37d提供，不把模拟owner称为实测去中心化训练。

已曝光新32点上的保持性失败、HIA旧性能负结果、历史UNKNOWN及原生完整模型缺口均按各自记录保留。数学子问题闭合与整个训练系统闭合分别计数。

