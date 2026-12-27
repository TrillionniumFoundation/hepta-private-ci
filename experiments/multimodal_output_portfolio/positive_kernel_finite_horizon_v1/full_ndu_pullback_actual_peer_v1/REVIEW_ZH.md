# Full NDU pullback 纯标量资格：保存原件独立回读

## 结论

在本报告限定范围内，未发现实际计数、原始返回、P06/P07 链式合并或保存端点差分不一致。原唯一科学作业的成功保持；本次只有标准库读取和已保存有理端点的四则运算，没有导入或执行候选，没有重新计算 exp/log/C0/CE，没有新增 forward、VJP 或 FD。

原源码 MF 为 `9418cd0e759feff6ca87ee32eacedd28d0c78715d483e46ea8076376e3f3e113`。原归档为 `ACTUAL.original.zip`，2,955,183 字节，SHA `634431c9a4a5bd48213db6bdae48a8cdee2e835ecc552d41fae798283867aa31`。

## 实际覆盖

独立读取全部 2,619 个 ZIP 成员至 EOF，逐个比较完整 SHA、字节数和 CRC，与原 ARCHIVE_REPORT 一致；13 份归档源码与冻结 MF、当前原源码全文一致。全部导出的 normal/进程控制、两流、RESULT 与归档原件相同，SOURCE_BEFORE/SOURCE_AFTER 原字相同。

完整解码 2,592 份 record 图，包括 61,740 个 Fraction、11,191 个 Interval、17,936 个 tuple 和 22 个 list。P06/P07 的 1,659 份原件均纳入解码和身份索引。89 个 named request 逐条核实际请求/返回/异常 pin、顺序 ID 和标签；80 个正常返回全部 retained，9 个预期拒绝都有完整失败原件且未被记为 returned。各 case 计数和 inner label 计数与 RESULT 一致。

原 133 个检查记录全部存在且 passed=true。本审没有重新运行这 133 项候选检查；8,477 是本审独立的字节、表示、保存计数和端点关系检查数，不是 8,477 次科学实验。原 22 个 FD 比较均由其保存 low/high/step 重算有理差商区间，并核原 FD 外包、原距离、原阈值 1/262144。P06/P07 的四项还逐字绑定相应实际 ±h 请求、完整 primal 返回及实际 reverse，冻结图和其他输入不变。

## P06 的结果含义

该例的 eta=4。实际共享 Q 同时进入值和 logits 时，两条导数路径均已保存并合并。

| 预声明 inverse temperature | 保存 q0 bar（近似展示） | 保存 q1 bar（近似展示） | 有效结论 |
| --- | ---: | ---: | --- |
| 4 | 0.11920292202211756 | 0.8807970779778824 | 导数与 prior 区间相交，和包含 1 |
| 8 | -0.08323050209793444 | 1.0832305020979345 | 原严格区间证 q0 bar<0、q1 bar>1，局部 sup-norm 导数范数>1 |

alpha=8 的保存 FD 区间距离为约 8.941683425394733e-9 与 2.2354202166167894e-9（h=1/4096、1/8192）。这是特定合成耦合的单调性/非扩张反例，不是当前实际 critic 的温度，也不意味着所有可微策略均失去单调性。alpha=eta 且 logits 确为 eta 乘同一真实 Q 时，负 CE 合成等于特定 smoothmax；不能因此把一般策略写成已解的风险规避控制最优化。

## P07 的结果含义

完整 27 节点图的 forward order 无重复，reverse 标记恰为 27。共享叶值经两个值分支与另一个 policy-logit 分支汇总一次：直接值路径约 0.6513728675082021，logit 路径约 -0.04952077585124097，总 bar 约 0.6018520916569612。已保存端点独立相加与返回区间相交；遗漏 logit 路会改变结果。

两项共享叶 FD 距离约 9.35409362561358e-9、2.3385235007338037e-9，均低于原阈值。current/root fee 的保存 bar 约 -0.9090134215814117，按其位于 C0 inverse 之后的位置核相应 action/context 权重，未额外乘 inverse 因子；terminal fee bar 约 -0.8951849623820906，经过其全部 child 路径。小数仅为阅读投影，精确分数端点及 capture 身份在 ACTUAL_READBACK.json。

## 普通审阅器首次失败与修复

本审 v1 在 P10 特意保存的“双层 typed 投影”处失败：它把作为普通 map 保存的投影描述误当成已恢复的活类型。该只读工具失败、原脚本和最小差分均保留。v2 只以实际 raw-list 形状识别 Fraction/Interval/tuple/list 描述符，否则保留普通 map，再解码其经过转义的载荷。第二次只读执行完成；原科学源码、归档和唯一实际作业均未改、未重跑。

## 不覆盖的结论

本次确认的是有限、预声明的纯标量和图链式资格。它没有执行 MM4 live vector reverse、native worker、foundation encoder backward 或 hard codec 梯度，没有证明整个 IEEE 图的导数、参数空间一致误差界或训练增益。FD 两个步长对应同一固定切向，不是两个独立全空间证明。完整向量、真实 native fresh handle 和生成后硬评分仍需各自已声明的后续资格。
