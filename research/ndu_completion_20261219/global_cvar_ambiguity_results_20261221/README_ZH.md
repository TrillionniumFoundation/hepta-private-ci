# CVaR 核与 critic 区间：77 个有限案例的实际资格

唯一科学执行已真实完成：**77 个案例、464 个检查通过；外部工具 0cc235 和科学 child 的 Popen.wait 均退出 0，九条所有权事件最终 ECHILD、observed=[]。** 无超时、锁存日志错误或科学 stderr。本目录只投影保存数据，没有重新求解、枚举、采样或运行模型。

科学三源及 freeze 先发布于 [0b55aedadef742f271d73dfc65b3038f33f4ee8e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0b55aedadef742f271d73dfc65b3038f33f4ee8e/research/ndu_completion_20261219/global_cvar_ambiguity_20261221)，外层发布于 [2c596d3ef820001bcab70c68cb7c14d42700c434](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2c596d3ef820001bcab70c68cb7c14d42700c434/research/ndu_completion_20261219/global_cvar_ambiguity_execution_20261221)。本次按照[固定协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b55aedadef742f271d73dfc65b3038f33f4ee8e/research/ndu_completion_20261219/global_cvar_ambiguity_20261221/PROTOCOL.md)运行；它是原 91/485 资格之外的独立后继执行。

## 全部结果与保守拒绝

| 组 | 案例 | 检查 |
| --- | ---: | ---: |
| 二结果核 support 与 TV 上界 | 30 | 150 |
| critic 区间与完整费用 | 36 | 252 |
| nominal 核遗漏风险 | 3 | 24 |
| 错用 NDU sensitivity 概率 | 3 | 15 |
| 自适应选择与单点 coverage | 1 | 4 |
| 遗漏新规划费用 | 3 | 15 |
| 真实核在声明区间外 | 1 | 4 |

36 个 critic/cost 案例中，保存的 robust gate 接受 12 个、保守拒绝 24 个；原检查同时保留全部 36 个真实有限 law 在各自风险预算下可行的事实。拒绝不能改写为发现了真实违约，接受也不证明 learned critic 已在真实数据上校准。全部案例、拒绝和反例都保留在 records.jsonl.gz 与 checks.jsonl.gz，没有按收益或保守程度删选。

核区间下的预算 supremum 与端点、有限 probes 和 critic box 角点对照；TV×预算振幅是充分上界，可能比实际 support 更保守。风险使用真实物理概率，不能把递归 NDU 的归一化 adjoint/sensitivity 当概率。nominal 例中保存的 naive cap 比实际 CVaR 小 1/8；遗漏新增规划费用同样能破坏旧根承诺。

自适应反例中两个固定报告各有 1/2 coverage，选择最乐观报告后 coverage 为 0；不能把单点覆盖事后移给自适应选择。最后一个反例的真实概率 3/4 位于声明 [1/8,1/4] 外，完整风险保证的前提本身失效。上述检查通过表示反例被真实保留，不表示这些错误策略安全。

## 真实终态与来源

科学 freeze 为 436953b76e098f60d87b92aae12aa2f5222ba4995d8fe4d7bef864e551186c79，外层 freeze 为 b440985c462043b7fa3e0335c5bd04aa9b803cf6079f252866c1098e29abec9e。保存的源码/运行时身份前后相同；原执行收据记录了 96 项核验输入。外部真实退出、内部实际 wait 和保存的 passed 字段分开保留，未用内部 JSON 代替操作系统退出。

根私有清单 SHA256：8c5ada05377a131b107628e2bfbb73f4477cf1db1773420553e270607cc280a4。实际执行收据 SHA256：9c08cadb4701f6f71165e241e680dff5a832d8f1daa02d3b3bfcf0329e32d093。公共 ACTUAL_EXIT_RECEIPT.json 仅移除了 publication receipt 的私有文件路径，其余值与原件相同。

科学 main 内 0.04894605699519161 秒、外层到结果 0.45340368199686054 秒、真实工具 0.648519452 秒范围重叠，不能相加，也不是模型推理性能。这里有理费用为合成模型的明确输入，不是这些进程时间。

一次准备阶段元数据检查曾把已有 collector 源目录误当成待创建运行根，真实退出 1，发生在写入/候选 import 之前。修正后的准备和唯一科学执行分别保留；PREPARATION_HISTORY.json 没有抹掉这次失败。旧 private spec 把实际七个顶级 freeze 字段写成八个的笔误也按原 note 保留，未修改封存源。

## 完整投影及适用边界

project_saved.py 从已审的 91 结果投影器派生，按本次实际 schema 核全部 19 个根 payload、两级运行清单、工具/Popen/ECHILD、source identities、77 case 与 464 check 标识和七组计数。它不导入原科学模块或重算数学；两个 gzip 解压后逐字节等于原 JSONL，RAW_ROOT_MANIFEST.json 保留原大小和 SHA。

首次数据投影真实退出 1，发生在输出目录创建前：通用隐私检查把数学 endpoints 字段误认为连接端点。修正只允许该字段为严格两对有理数字符串，其他 endpoint、nonce 和私有路径拒绝规则仍保留。原投影源和工具回包留在私有历史；这次投影错误不是新的科学运行或数学失败，没有改变任何原 case/check。

本次验证的是已知有限概率/critic 区间与完整合成费用下的接线。它没有训练 risk critic、估计真实模型罕见尾部或证明统计同时覆盖；四模态后端的联合核、全域误差、未知费用/延迟和实际备用政策仍须另行验证。不能把这组 77/464 合并成对所有部署场景的风险保证。
