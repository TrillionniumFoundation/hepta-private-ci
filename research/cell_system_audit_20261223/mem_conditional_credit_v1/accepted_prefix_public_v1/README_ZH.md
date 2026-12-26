# MEM 精确损失：真实保留前缀的有限功能闭环

本目录发布源码身份、tested→final 源码差分和派生结果。原执行资料、操作主机配置及私有归档保持各自原位置；本目录不含这些原件，也不以派生摘要冒称原件。

## 已完成

- Core A：9 源文件已推 [102190b01115d828a8b075a479f8a5fe4fd77313](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/102190b01115d828a8b075a479f8a5fe4fd77313)。完整普通门 600 通过（Neuron 403、Worker 197），1 ignored，0 retry。
- Caller B：4 源文件已推 [0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089)。完整普通 Worker 门 197 通过、2 ignored；随后从该次实际构建捕获的测试 ELF 单独执行一次指定前缀调用。
- 一个真实保留的 accepted use（read-first-a）在完整父参数及候选解码后进入原 HIA exact-loss 核。N=1，人工 outcome 为 0；原 14 个非 bias 字段完全不变。
- 原生结果有且仅有 1 BEGIN/1 RETURN，区间 [1,1]；原 owner 用量仍为 21/21，旧参数与 owner 树前后字节相同；原 21 次三核链及 14 项数值资格均未重跑。
- 独立 artifact-only 检查实际通过：完整读取 150 个输入文件，保全 658,059 B，重新计算同一整数结果。检查器不调用 native、Cargo 或训练，不重新实现 owner journal recovery。

## 精确数值

Q=2²⁴。本次 bias 从 Q/2 改为 15Q/32，对应条件 profile 的 m 从 Q/8 改为 15Q/128。

| 量 | 原参数 | 候选 |
|---|---:|---:|
| bias Q24 整数 | 8388608 | 7864320 |
| m Q24 整数 | 2097152 | 1966080 |
| 固定前缀损失 F | 1/64 | 225/16384 |
| Q²F | 4398046511104 | 3865470566400 |

ΔF=−31/16384，Q²ΔF=−532575944704。数值核允许 N≤256，当前 owner 在至少一次 WRITE 后的 accepted-use 结构上限为 254；该结构上限不保证其他预算准入。本次只消费 N=1。原始目标是明确的人工 outcome，因此这里没有独立未来任务、训练收益或 NDU 改善。

## 源码与测试身份

A 在测试后 scoped fix 零源码变化，fmt 改六文件；20 个完整 hunk 经静审。B 的 scoped fix 改四处方法指针：三处 ToString、一处 ExitStatus::code；随后 fmt 改三份 Rust，Python 不变。B 的 12 个 hunk 从 tested 原文完整重建到 final，39 个尾逗号及 16 个 json! 宏均复核，未发现行为差异。

两阶段均未在 fix/fmt 后重测。测试结果与原生资格继续绑定各自 tested 字节和实际 ELF；final 获得的是完整差分静审。Clippy exit 0 仍有 warning，其中 B 新测试的两处固定 ID/generation 辅助 expect 也被如实保留。不同阶段计数不能相加为一次新全仓测试。

- [DERIVED_RESULT.json](DERIVED_RESULT.json)：原作业、完整源映射、原件大小/摘要、数值及限定。
- [CORE_TESTED_TO_FINAL.diff](CORE_TESTED_TO_FINAL.diff)：A 的原始完整源码差分。
- [CALLER_TESTED_TO_FINAL.diff](CALLER_TESTED_TO_FINAL.diff)：B 的原始完整源码差分。
- [FINAL_SOURCE_REVIEW_ZH.md](FINAL_SOURCE_REVIEW_ZH.md)：最终静审的公开派生摘要。

## 成本与恢复边界

本次 f0 周围墙钟 13,185 ns；其 CPU 计时为 0，表示计时分辨率下的观测，不表示免费计算。child 到结果 56,826,832 ns，child process 209,891,765 ns，parent 到终态 3,174,448,132 ns；外层 started→exit 为 3,212 ms 实时时钟间隔。这些区间包含彼此，不相加。parent CPU 未取得，仍为 null；外层实时时间不是完整单调时钟成本证明。

B 在独立新进程冷开已完成旧 owner 的字节副本，取得有限的历史读取资格。原路径中断后的连续 WRITE/READ、pending 恢复、未来真实 macro-step 和参数采用尚未由本项测试覆盖。原 120 秒 parent、最多 30 秒 child 的绝对期限及不可清除 UNKNOWN 规则保持；旧结算窗口未续期。

## 下一实施出口

在独立评价与选择后，通过原参数发布路径采用候选，再由普通 Reader 的 next-use 实际消费；随后用未参与选择的未来任务评价。该出口目前未实现：candidate_adoptions=0、fresh CURRENT=false、future benefit=false、NDU=false、RSI=false。完整七谱系计划见 [HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md](../../HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md)。
