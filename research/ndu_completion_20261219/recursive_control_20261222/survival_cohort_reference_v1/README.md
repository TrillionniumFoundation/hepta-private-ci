# 同源 survival-cohort：联合耗时、结果、费用与公开信息

日期：2026-12-22（America/New_York）。

本参考已按冻结请求执行一次：**585 项通过、0 失败、首错为空**。随后独立审阅对37个原成员、89项元数据/结构条件和全部585个保留断言完成接合；没有重跑原数学入口。

## 已实现和验证

同一完整联合来源先生成各年龄的 at-risk cohort，再按 Done/StillPending 分支逆推。独立 oracle 从原世界逐个构造完整公开历史树。两者共享有界有理算术，但使用不同的事件结构和运输表达式；全部条件值还与冻结的手算分数核对。

等待中的公开信息只有初始 history 与完成/未完成事件。完成键保留 tick、mark、累计费用、后继状态和 law，隐藏终值及 evidence ID 不成为可用控制信息。同一公开键里的多个隐藏样本共用一个动作。

## 真实结果

| 项目 | 本次实际 |
|---|---:|
| 来源编译尝试 / 完整 law | 11 / 8 |
| 条件查询 / 正质量根 / 不可达历史 | 10 / 9 / 1 |
| 明确拒绝的来源 | 3 |
| cohort flow / 历史树逐 tick 运输 | 26 / 27 |
| 正质量条件除法 / 历史树节点 | 37 / 36 |
| 规范分数构造 / 比较 / GCD步 / 结构单位 | 1675 / 504 / 3016 / 4996 |
| 最大约分分数位数 / 中间整数位数 | 12 / 21 |

原固定预算未提高。两算法的运输次数差1，来自同一个两 tick 后继段分别按 semigroup 合成与逐 tick 计算。

| 同一持续时间例的估值方式 | 值 |
|---|---:|
| 正确联合 law 与真实生存披露 | −488/165 |
| 平均持续时间替代 | −16/5 |
| 开始就知道完成时间 | −68/25 |
| 错误拆开持续时间与最终结果 | −104/33 |

因此，与价值为−3的候选比较，平均持续时间会翻转选择。费用例还显示：在明确的公开后继段下，同样的 gross/cost 边际不能识别递归值。完整结果、其他根值及其限定见 ACTUAL_RAW.json、CONTRACT_AND_PROOF_ZH.md 和 PEER_REVIEW_ZH.md。

三类不完整来源分别保留 right_censored、unknown completion、重复 evidence 的拒绝与验证前缀。零质量历史的条件值保持 null；只把未归一质量贡献置零。

## 复现与原件

五个计算模块、PIN helper、FIXTURES 和 REQUEST 在本目录可直接阅读。SOURCE_BUNDLE.json 保留执行前33个完整成员，包括11份固定输入原文；成员哈希见其中 MANIFEST.json。SOURCE_FREEZE.json 固定18个执行成员。

ENTRY_BODY.js 导出 runCohortReferenceV1。按原 README_ZH.md 的加载协议，从 SOURCE_BUNDLE.json 取同一成员原文和输入 map，再在原10秒、次数与位宽帽内调用一次。本文未加入其他执行入口，也没有为发表重跑旧结果。

ROOT_SOURCE_REVIEW.json 是执行前的独立源审；EXECUTION_RECEIPT.json 与 ACTUAL_RAW.json 是唯一原执行。PEER_BUNDLE.json 保留完整同行检查器和逐项表。SOURCE_BUNDLE 中 source-only/actual=null 字段属于执行前冻结状态，不能被覆盖成事后成功。

## 适用范围

这是固定有限 tick、固定每 tick E=2、完整联合数学 law、公开完成键和终端费用口径的参考。E=2 不冒充 canonical P 的实际一 tick 参数。没有 RNG、真实观测、模型训练、Rust 或 HIA 调用。

它关闭了这一有限构造的条件化与原件核对问题。自然服务的联合律识别、连续生存信号、生产 pending 回执、真实时间/费用、四模态 decoder 和模型训练收益仍须在各自合同下实现和验证。桌面原生接合与正常 Rust 门禁有独立记录。
