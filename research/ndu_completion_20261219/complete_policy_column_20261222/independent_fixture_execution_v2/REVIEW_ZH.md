# 完整策略列 40 例薄入口：独立只读复核

## 结论与范围

在本次限定源码范围内未发现确定阻断。该结论是 SOURCE ONLY 独审，不是 40 例已经执行通过，也不是实际 producer、decoder、NDU 更新或 Rust 集成已闭合。Root 仍须用冻结请求取得真实进程退出、持久终态与双 EOF；源码中的 pre_finalization_ok 或 stdout 的 pre_stdout_ok 不能单独替代这些事实。

本次完整读取 fixture_execution_v2 的 13 件 100838 B，并对直接父源、candidate_v3、fixture overlay 与五份既存 Rust 文本作来源复核；共 42 件 330689 B，末次全文、SHA、大小、version 均与首读相同。逐文件读取不构成跨文件原子快照。输入清单另存 READ_IDENTITIES.json；没有重新计算 fixture、policy tree、Fraction、模型或求解器。

## 精确改动与调用闭包

1. ENTRY_V1_DRAFT_TO_V2.patch 的 10 hunks、增加 63 行、删除 21 行，按原未执行 draft 的完整字节逐项重建，所得结果精确等于新 472 行入口。旧 draft 仍不是已冻结或已执行的成功来源。
2. FIXTURE_PROGRESS.patch 的 4 hunks、增加 16 行、删除 5 行，精确重建 observed fixture；固定案例、断言和返回 oracle 未变，只增加 start/return 进度接口。
3. CASE_ORACLE 的全部 40 条记录，与 candidate_v3 和最终 overlay 的原 32 条加新 8 条逐字段相等，预期为 5 正常返回、35 指定拒绝。生产信息核沿用此前独审，原 v2 的非预见信息反例与失败结论保留。
4. 七模块按固定顺序从已完整核验的 raw bytes 编译载入；信息案例明确选择 overlay 04087db66e2ee80bb2c5323fe5108884579596ac17563cd3f1541435b8c817f3，而非未修正的旧 helper。五 Rust 文本仅核字节，不编译，也不把 Unsupported capability 改为真实 producer。

完整历史与索引反例没有退化成只验当前观测。新增正例允许已揭示观测不同后采取不同动作；隐藏 atom、context 字符串或同一公开历史不能分开信息集。perfect-recall 正例保留早先观测，末次观测相同不强迫不同历史共用动作。所有结论仍相对独立冻结 observation/action catalog；不能从任意字符串标签证明现实可观测性。

action_index_frozen_identity_mismatch 先将 node 和全部 trace 同时设为 index 1，catalog 中 index 1 对应另一 action，action_id 仍为原 a0。三个原 verify_path 调用位于 expected-rejection catch 之外，必须各自正常返回，之后才要求新 frozen_action_index_binding 拒绝。若旧轨迹不自洽，不能把它误记为新目录门的成功反例。该三次预检不增加案例数，工作声明明确另列。

## 来源与运行时边界

入口实际准入并末次重读 36 项：固定解释器 1、entry freeze 及其 7 payload 共 8、v3 manifest 加 13 payload 共 14、旧 v2 manifest 加 5 Rust 文本共 6、overlay manifest 加 6 payload 共 7。相对路径、重复项、manifest 身份、父子 overlay 关系、原 Rust pin 映射、40 条 oracle 逐项核对。不存在候选模块经隐式源码重读而绕过已核 raw bytes 的加载路径。

SOURCE_FREEZE 的 SHA 由实际请求 CLI 锁定，精确请求使用 /usr/bin/python3.14 与 -I -S -B、版本 3.14.4、optimize=0，并拒绝 -O。本次没有读取或执行解释器；未来入口才实际前后核 7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。新声明范围是解释器字节与 Python 模块路径归属，不是 158 个标准库全身份或全部 native 映射身份认证。协议没有把这一区别隐藏成完整 runtime epoch 相等。

源码清单枚举的是明确业务输入，不打开工具控制侧件。本入口不声称整个目录所有额外文件均已扫描；其他发布辅助文件由 Root 的源发布审查绑定。后续真实执行仍须核固定请求、freeze 与结果身份，不能凭本报告填未来 H 字段。

## 失败保存、收尾与预算

read 在实际读取前预约 size+1，强制 regular、single-link、O_NOFOLLOW、完整 EOF、字节数与 SHA，并检查 fd/lstat 的首末自然 metadata。实际返回字节与 read 调用逐次计数。close 错误独立记录，已存在 primary 不被 close 替换。source-before/source-after 的完整相等、固定 36 项和末次模块归属是成功的必要条件。

每个案例按固定顺序 start 后才执行，return 必须与精确 oracle 相等。原 fixture 只捕获相应 ColumnError；TimeoutError、断言错误、回调失败或其他异常不被当成预期拒绝。普通异常与 cleanup 都能使整体失败，剩余案例保持 not_run；某个语义返回已经保存也不会覆盖后续全局 timeout。

put 使用 create-only/O_EXCL/O_NOFOLLOW、写前预约、实际 write 计数和 fsync；原首错与清理错误分列。正常产物为 FIXTURE_RESULT、RESULT、OUTPUT_MANIFEST，随后将三件完整读回并核 SHA、文件集合与总字节。最后 stdout flush 后仍检查 deadline，晚失败返回非零并尝试另存 FINALIZATION_FAILED，不回写先前 RESULT 伪造成功。磁盘故障可使失败产物无法全部保存，入口如实记录缺件；不承诺不可实现的无条件持久性。

固定 work/final/H 为 20/27/30 秒，内存 512 MiB、CPU 100%。完整输入前后各 7751920 B，共 15503840 B；即使按全部 4 MiB 输出回读并把 75 次 EOF 探针各按 1 B 预约，合计上界 19698219 B，低于 32 MiB。正常完整读取 75 次，低于 128 次帽；每次块上限 65536 B，独立总 read 调用帽 2048。输出 4 MiB 内保留 512 KiB 失败额度，最多 6 次 put、4096 次 write、capture 65536 B，均为有限上限，失败不得追加无限恢复。

算术仍由原每次 exporter 的 Work 管理；该 IO wrapper 明确不报告不存在的全局 Fraction 累计。成功案例来源和所有指定负例的条件已作手核，不把手核计作 40 次运行。新入口不调用模型、decoder、网络、subprocess、Rust build、LP 或 exp/log。

## producer 合同的未闭合部分

PRODUCER_EVENT_CONTRACT_ZH 是后继方案：被动记录既有 begin/observe/stop，不能另造调度 owner；model/action catalog、实际揭示事件、真实 MAC、decoder 内容和全部正质量分支仍需真实来源。单一成功 rollout 不足以认证完整策略列，缺分支、unknown、未闭 decoder、数值误差未界定或目录不实均不能补成功。 modeled units 与真实 MAC、期望预算与逐路径预算分列，费用失败照记。

此次通过静审只能支持固定合成案例入口可进入 Root 的有限实际资格审查。它不证明外部 catalog 的语义真实性、全策略总体支持、共享参数可实现性、原五门或固定 ε 的真实可行性，也不把 Python fixture 资格替代真实 Rust producer 或部署验收。

## 操作记录

本独审仅使用已授权的完整源码读取、JS 字节/SHA/JSON 相等及逐字 diff 重建、create-only 报告写入。候选 import、AST、fixture、Fraction 运算、模型、AD、LP、SMT、H 作业、安装、Git 写入均为 0。源文件没有修改。后续实际唯一 dispatcher 与 publisher 均为 Root。
