# 显式 η=1 与一字 READ bias：同源续行及 native 资格

在旧 η 的固定终端解码不可达见证之后，本轮另立并冻结 η=1 控制合同。原 H48、父续行 Q、posterior 输入、合法 mask、目标策略及来源 law 保持绑定；η 改变解析风险特征和终端分数。所选续行编辑只把 159 维第 101 个字（READ 行 1、bias 列 48）设为 `13987603566343/2^48`，其余 158 字为正零。

同一组八个正概率续行状态中，原 F64 actor、独立精确仿射约束、半径与 Q96 准入全部通过。后续真实 HIA 资格也验证该 selected 臂 8/8；完整四臂、零编辑与最小格点邻点失败均保存。旧 η 的不可达结论仍对应原合同；η 控制是独立变更，根随机 K32 也仍独立。

## 四臂与失败保留

| 控制臂 | 与八行目标一致 | native 与该臂精确预期一致 | 失败状态 |
| --- | ---: | ---: | --- |
| 原 η + 零 bias | 6/8 | 8/8 | 66、389 |
| η=1 + 零 bias | 7/8 | 8/8 | 66 |
| 原 η + selected READ bias | 7/8 | 8/8 | 389 |
| η=1 + selected READ bias | 8/8 | 8/8 | 无 |

无 reserve 的最小 READ-only Q48 格点为 `13987603500807`；其 k−1 真实 actor 仍选择 WAIT、精确严格裕量为负，k+1 通过。selected 使用预定 reserve 对应格点 `13987603566343`。另一个双 bias 候选 L2 更小但改两个字，按预先冻结的稀疏优先规则未选。它在 Q48 舍入后仍通过实际动作，但不声称保留全部连续 reserve。

科学详细结果见 [RESULTS.zh.md](RESULTS.zh.md)、[PUBLIC_RESULT.json](PUBLIC_RESULT.json) 与 `results/`。原报告写于 native 阶段之前，其“还需真实 HIA”状态由后续相邻 [native/REVIEW.zh.md](native/REVIEW.zh.md) 补充，原报告没有被改写。两份 `PUBLIC_RESULT.json` 分别属于科学和 native 阶段，计数不能混用。

## Native 阶段和独立核对

冻结 driver 实际经过 Core import、verify、emit、encoding check、evaluate 和隔离 slot adopt，再通过正式 owned lease 调用 32 行及三项拒绝测试。35 是 owned ledger 的调用数；formal evaluation 还有额外 native 工作，不包含在这 35 次内。evaluation 比较同一个 artifact，结果 unchanged；它不是性能改善声明。

输出长 232 bytes，前 200 bytes 的六路 Q192 分数、动作和 tie mask 与保存预期完全一致，末 32 bytes 工作区只保留。三项 native 负例分别返回 10、11、12，输出未改写。原 driver 检查重复完成响应重放、owner close 和 active leases=0，terminal 退出码 0。成功后隔离数据库被原 driver 删除，所以独立审阅没有声称再查过该数据库。

[INDEPENDENT_AUDIT.json](native/INDEPENDENT_AUDIT.json) 与 [audit_saved_evidence.py](native/audit_saved_evidence.py) 记录保存字节和收据的独立核对：32 份完整输出、218 输入字/行、35 native receipts、14 个 formal tool responses、冻结源与协议。核对没有重新调用 native、模型、编码器、LP、DP、PMF 或 backward。

## 合同与质量范围

八行是两个已暴露来源 law 下从根 WAIT 分支沿目标策略可达支持的并集。只有在相同转移、费用、特征与原独立 `K32=427465620` 根门条件下，动作一致才允许通过路径归纳继承原 coin PMF。primary 的 J 相对 support_safe 提高，secondary 的 J 仍降低；原始负面结果未移除。

η=1 是 source LP 已选择的固定值，没有新增 η 搜索。该研究在旧结构性失败暴露后设计，不能称为未见数据上的确认实验。它不覆盖域外状态、新世界、完整 resident provider、生产 encoder/Belief/First-Passage/Reset、RNG 条件独立、联合 K/η/权重原子发布或额外物理成本。Pocket4 live checkpoint 没有被该实验修改。后续同 η、同一 READ 坐标 BP 对照另立协议，本目录不预先宣称优于训练。

## 源码与归档

- `SOURCE.py`、`PROTOCOL.json`、`FREEZE.json` 和原科学 JSON 按原字节发布；大整数没有经 JavaScript Number 重序列化。
- `native/qualify.py`、`native/PROTOCOL.json` 是这次 32+3 资格的冻结代码和协议。`native/reference/` 保留原 kernel、codec 及其出处；历史 reference contract 的 396 行/旧候选范围不是本次执行范围。
- `preparation/` 保留初次失败 serializer 和修正 V2。最初 200/232-byte 断言错误、之后的 Python 名称遮蔽错误均发生在 fixture 写入之前，没有科学重跑。
- 原 `results/PROTOCOL.json` 是科学程序写出的序列化快照；顶层 `PROTOCOL.json` 是其绑定的 5418-byte 冻结输入，两者表示同一协议但字节格式不同。
- 完整私有数据、native 原结果、terminal、主机日志、二进制 image、32 输出和 fixture 在私有 `NATIVE_EVIDENCE.private.zip`，246589 bytes，SHA256 `6a7e1e32abd994f50085b959c2bf8a4bcf0415922baec5312c7a4541ea4cb6cd`。151 个成员已逐一核 SHA。
- 原科学结果包为 64552 bytes，SHA256 `c3b330ea60a0bf51d8cd7682207dfeca201ad0002ae592e9dd55eedd8b57bdcc`。公开目录不包含私有主机绝对路径、完整大日志或二进制库。

执行 qualification 需要原私有 fixture 和协议指定的 Hepta/reference 源码；只具备公开摘要不构成新的执行授权或生产准入。全部发布文件身份见 [PUBLICATION_FILES.json](PUBLICATION_FILES.json)。
