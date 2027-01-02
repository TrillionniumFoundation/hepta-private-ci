# Cell 辅助值真实决策接合 — 独立源码审阅与参数注释窄修

## 结论与实际范围

本次对原包 5cafb6a0d79f035b7e5eb0fe5defd4a853e3b35b 的生产接线未发现新的确定语义阻断。原包 555899 B / 4b3c3cddc008226bf740ede815e04b0e650906f1f2f99f8e4d363d85e84a622b，51 件、源基线 1dcf16b1e5c05787ab189c563d4bf74d0392bbef。当前 root 指定机械修正父头为 a4f0139e37dc70127054dc79ed1d9767103c1aef；应用前仍须确认该文件是原 12431 B / 31945225a526cca5edbf459fbf3b4cd8caa77a3cad7f1fb40aad7eaa1fe3c9a0 后像。

只修改新回归文件中的 39 个 positional numeric 实参，补真实参数名注释。删除这 39 个确切注释及其紧跟空格，逐字得到原文件；五测试名称、全部表达式、数值、断言与调用顺序保持原字。没有执行 Rust parser、compiler、tests、just fix/fmt、H、CI、模型、solver 或 native。正常测试和格式门仍待 root 的真实完整 checkout 执行。不能把本审阅称为 Rust PASS 或已格式化。

## 已全文阅读的实际路径

完整阅读新 cell_auxiliary.rs 与五个 cell_auxiliary_journal_tests.rs 回归，全部生产差分，以及完整 cell.rs、cell_binding.rs、cell_kernel.rs、cell_owner.rs、cell_role.rs、cell_journal_transition.rs。为核可达路径，全文读原 cell_journal.rs、cell_journal_codec.rs、cell_types.rs、cell_inference.rs；另读原 runtime_types.rs 的实际 calibration 分支、Cargo features、BUILD、test hook 和 API_AND_SCOPE/NORMAL_REGRESSION_PLAN。51 成员的本地全文与包内字节逐件核对不等于对所有支持文件均完成语义审读；未审无关的整个仓库、全部 caller 或所有 journal 辅助模块。

## 真实闭合的接线

1. bind_declared_auxiliary 先验证原 definition，再拒绝二次 auxiliary、零 rate/关键 digest、不符 scope/frontier、输入界、缺失/乱序表、反向区间或禁止 Abstain 的 mask。candidate 数量仍由原定义限为 1..=256，原 observation 上限仍 65536。AuxiliarySeal 自身字段不可由 crate 外构造，封装后的原 kernel 也不可由调用者直接替换。
2. 新 definition digest 依次连接原 definition、完整 semantic_request、原 checkpoint、continuation/payoff identities、center/rate 和每行 lower/upper。semantic_request 原编码含 scope、operation、objective、NDU model、observation identity、时间/截止、全 candidate mask。role seal 先接、aux seal 后接，改变原运行参数仍触发原像 digest 拒绝。upper-only 修改也改变身份。
3. prepare_from_snapshot 在 encoder 调用前比较完整 input 与实际 owner checkpoint；实际 decide_cell 在原 calibration/resource/deadline gate 允许时按 signed i64 lower 最大值选合法候选，严格大于比较保原序 tie。Abstain 是真实表项，未虚构零值。原 activation policy 保留为没有 aux seal 的分支。
4. commit_cell_step 仍进入原 owner；settle_at 在交付截止后强制 Abstain 且保实际模型费用字段。durable CellOwnerJournalV1::commit 在 persist 前调用同一 validate_commit、比较重新生成的 checkpoint；aux check_commit 重核冻结请求/时间/模型/原 checkpoint/mask、原 calibration 和实际所选候选。所有检查完成后才写日志/见证，再发布内存状态。
5. cold replay 经 apply_record 解码原 tick、恢复 DENY_ALL receipt，并调用同一 validate_commit，然后才 owner.commit。因此不是只核日志摘要而跳过辅助选择。header 使用完整 definition digest；换表不能把旧日志当新定义恢复。原 log framing/receipt 编码没有扩大。
6. CellPartitionOwnerV1 内存实现仍依赖不可由 crate 外构造的 Prepared/Inferred/Proposal 类型及原 CAS，新增独立重算明确位于 durable append/cold replay。不得把这层差别抹成“所有 owner 均独立重算”。
7. role_evidence_digest/check_role_metrics 泛型化后仍要求实际 sealed role；无 role 返回 InvalidDefinition，不从任意泛型 kernel 伪造角色。它只从原 owner lookup 获取已提交同请求 receipt；proposal 本身不足。原 role→aux 包装透传 checkpoint 类型、encoder 和 role seal，role-after-aux 拒绝。

## 五个回归的辨别力

原 fixture 先确认 activation 选 a，而全负 auxiliary 表让真实决定选择 b。人为改回 a 并同步 policy 的 proposal 经过真实 durable commit 必须拒绝，journal bytes、witness 和 pending 均保持。正确 b 随后提交并冷重放；upper-only 换表拒绝旧 journal header。其余回归覆盖编码前的 observation/mask/checkpoint 冲突、完整表/区间/零 rate/重复 seal、合法 mask/原序 tie/实际 Abstain、晚期 readback 不二次执行且保 cost，以及 role 下已提交证据冷重放稳定。这些均是控制特征端口和真实本地 owner/journal/witness 的测试定义；没有声称本轮实际执行了这些测试或重新运行神经模型。

## 已修的唯一仓规则问题

support/AGENTS.md 要求对新增 positional numeric/boolean/None 实参标注真实参数名。补丁只包含 now_micros、max_records、max_partitions、max_receipts_per_partition、writer_epoch、Vec::push 的 value 及 Vec::truncate 的 len。项目函数名来自本包完整原函数定义；Vec 两参数名另核官方 https://doc.rust-lang.org/std/vec/struct.Vec.html （返回页显示 1.101.0，引用仅用于参数名称，不声明当前构建工具链已验证）。字段初始化、数组/元组元素、索引、算式和 assert 宏中的预期值不是这批函数实参，不作无关改动。

## 保留的目标缺口

这是真实、可选、单个冻结上下文的辅助值 consumer，不是自动求 joint law 或费用结算的 producer，也不是可重新绑定的多步全局控制器。Q32 区间由调用者声明；consumer 不认证统计覆盖、净现金费用、所有物理终值或全策略改进。条件性的 max legal upper - selected lower 界仍需同一声明问题与有效区间前件。physical-owner cost/完整 action→AuthBus operation 接合等旧缺口不因此关闭。原 pending/UNKNOWN 恢复语义、权重/模型操作和 effect authority 均未新增绕行。

## 下一正常门

应用这个单文件机械差分后，在 root 冻结的完整实际源码上运行既有 just test --locked -p codex-hepta-neuron，然后正常 just fix、just fmt；保原标准 retries/feature/fixture/完整双流与前后源码，不将 FIX/FMT 后像冒称 TEST 已覆盖。此 peer 没有派发任何门。
