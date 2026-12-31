# 38 个提交的全路径增量与联合律边界

承接[先前的整树重建](./route_delta_ZH.md)，从 `190ee3510770dfcc8a4cbb990c3b9193215584cc` 到主线 `5373573ab37386da3967b650334ffb94bc0515f1`。比较返回 250 个新增和两个修改，无删除或重命名。对中间提交 eb3ca3fd 的全部 241 条路径逐一取得原始字节，再取最后三次提交涉及的 13 个文件，两个文件有新版本。一次候选 .bin 文件取回失败，按同一提交重取成功。最后的 [252 条清单](./route_inventory.tsv) 每条含状态、Git blob、大小、SHA-256 和相对路径，目标文件共 5685149 字节。

用仓库原始 gzip 跟踪清单重建 63013c、190ee351、当前三个快照。前两次归一化摘要与[原记录](./route_delta.json)一致。目标有 36443 个路径、792578282 字节，tools/hcsn 下有 2046 个路径及 123 个子目录。按路径排序后的整树摘要是 `5699b388a8fd6a32d51ba285e787a4052663ec3e9b84fb8c7da7ef495d1ddb3f`。全路径及内容标识的覆盖不等于逐行语义验证。

## 本次新增证据

* [窗口编辑](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5373573ab37386da3967b650334ffb94bc0515f1/tools/hcsn/window_task_edit_20261230_r3/QUALIFICATION_ZH.md>) 在原四个可见控制输入上先复核旧反例，再做一次目标对齐编辑。旧 +.002 方案数值命中，但四个损失区间均严格变坏，守卫退回原值。新方案将上层 h 从 0.2 改到 0.21429950475692755，四个区间均严格改善，均值从 0.0232822525 到 0.0228474324。主线共 13 项通过。本分支把 8 个新旧变化端点还原成整数比核对相减及符号，并将采用的 NPY 按小端 20 个 F64 读回。字段摘要 `58fd95f3510607bb42d7745c55ebfd721668d55447257de65062901eddf7788a`。没有复跑 oracle，也没有新留出。
* [48 列主线协议](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5373573ab37386da3967b650334ffb94bc0515f1/tools/hcsn/task_margin_edit_20261230_r3/POSTERIOR_REACHABILITY_PROTOCOL_ZH.md>) 规定两个真实 TRAIN LP。主线此快照包含输入检查和两次替身故障测试，未发现两个真实 LP 的已归档结果。故障回执对应原阶段源摘要，后续发布修改了求解程序及协议。不可把故障测试归为真实 LP。独立[联合读出](./route_joint_ZH.md)、[价格配平](./route_match_ZH.md)和[跨长度失败](./route_transfer_ZH.md)另有自己的字段和证据。
* [完整测度](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5373573ab37386da3967b650334ffb94bc0515f1/tools/hcsn/free_boundary_renewal_network_20261230_r2/STATE_FLOW_ZH.md>) 与[固定网格近似](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5373573ab37386da3967b650334ffb94bc0515f1/tools/hcsn/free_boundary_renewal_network_20261230_r2/STATE_APPROXIMATION_ZH.md>) 已给出固定系数的状态及累计事件误差推导。新主线方法取固定位置网格、年龄格和一个吸收尾点，尚未实现其计划中的区间原语和科学资格。本分支[分位近似](./route_quant_ZH.md)与[正漂移潜能保留](./route_pot_ZH.md)采用状态依赖的支持点，给出独立数值面板。它们没有验证主线固定网格法。两条线均未证明任意移动边界的闭合。

## NDU 的实际执行范围

[发布目录](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5373573ab37386da3967b650334ffb94bc0515f1/research/ndu_portfolio_continuation_20261229/dyadic32_actual_v1/README.md>) 有 219 项。除清单本身外，218 个成员的 Git blob、字节及 SHA-256 均和发布清单相符。其中 199 个原归档成员共 4337452 字节。[正式接收记录](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5373573ab37386da3967b650334ffb94bc0515f1/research/ndu_portfolio_continuation_20261229/dyadic32_actual_v1/reviews/ROOT_ACTUAL_ACCEPTANCE_V1.json>) 对应 24 个合成候选，8 个正常返回、16 个预期拒绝，另有 8 次封存后 backend.validate。directional_moments 调用为 0。首个运输失败保留，后续科学执行一次。再次读取归档不增加执行次数。

[联合律原件](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5373573ab37386da3967b650334ffb94bc0515f1/research/ndu_portfolio_continuation_20261229/dyadic32_actual_v1/originals/science_source/core/basis/HCSN_JOINT_LAW_CHAIN_V1_ZH.md>) 要求保留实际联合观察和完整动作语义。[encoder 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4aa4c1411d19313149cc4f67e4ec3a8383fe1ce8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md) 的 SHA-256 独立核对为 `f1b0de9c4d9dc09a1f89f07854eda9c7af5f63252ac7a0bb0249aa2ce6ffb6f6`。若两个历史共享抽象状态，至少要在目标合同中有相同的时钟、合法动作、费用、终止及评分语义，并对每个动作保持可见观察、后继状态、失败、付费及停止的联合条件律。单个计数期望或多个模态边际不能推出这些性质。

主线明确保留自然多模态校准、物理费用及总主机成本未定，原生联合计数律和 q 下限未获资格。合成端点投影的合法性没有给任意真实生成器提供这一绑定。[本分支的有限后继律协议](./route_law_protocol_ZH.md) 将借原六机制检查哪些聚合保留完整任务。

## 校验

[标准库脚本](./route_inventory.py) 依赖同目录 route_delta.py、route_delta.tsv、route_delta.json。第一种模式检查增量文件内部一致性，第二种再重建三个快照，第三种需含目标提交的完整 Git 对象库，另核查 diff、逐件字节、NDU 原清单、精确区间符号、采用参数和 ls-tree。

```sh
python -B route_inventory.py
python -B route_inventory.py --manifest /path/to/TRACKED_BLOBS_63013c.tsv.gz
python -B route_inventory.py --git /path/to/checkout
```
