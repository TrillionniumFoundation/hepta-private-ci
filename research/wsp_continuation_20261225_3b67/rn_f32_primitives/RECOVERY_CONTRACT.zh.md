# RN-F32 q2 最小恢复合同

## 原失败与身份

q1 的任务 `1a2aed4b2d6-d253-2950a` 已可信终止为 failed / exit 1。它构造了 481 个 Fraction 参考案例，然后在官方 `Session.freeze` 的 workload 工件提交前被输入 schema 拒绝。完整 journal 只有 describe、read、cost artifact 三个完成调用；只读 SQLite 的 contexts、execution_budgets、slots、leases 均为 0，requests 为 1，costs 为 3。不能把三条服务成本写成零，也不能仅按 wall 推断 native 零调用。

q1 canonical workload 为 71,662 个 UTF-8 字符，超过官方 `source.kind=utf8` 的 65,536 字符限制。q1 的原源、原 RESULT/ORACLE/WORKLOAD/JOURNAL/SQLite、独立诊断以及完整失败 ZIP 保持原字。封存时第一次只读归档器错误地断言 costs=0，其失败也保留；修正归档器没有修改科学来源。

## 唯一执行修复

只在此新目录的 QUALIFY.py 内派生一个局部 Session 类。当传入的是本次冻结 workload 对象时，先核实际 WORKLOAD.json 的普通文件及完整 SHA，再使用官方已有 `hia_artifact` path 分支，显式指定文件绝对路径、expected_sha256 和精确 max_bytes=125523。服务仍只授权新 output 目录为 artifact_roots。只允许一次 workload handoff，返回 artifact SHA 必须等于实际文件 SHA。其他内容仍走原 Session.artifact，freeze/import/verify/emit/encoding/evaluate 全部继承原官方实现。

提交的是 q1 已保存的同一个 pretty-JSON 文件身份；其语义对象与原 intended canonical-JSON 一致。q1 从未创建 workload artifact，所以不声称存在可复用的旧 workload artifact ID。没有放宽 65,536 字符 UTF8 分支、8 MiB path 分支、provider、目录权限、语言、类型或 ABI。

q2 仍用原 CASES 与 REFERENCE 构造恰好 481 个 oracle，新增 oracle 构造计数如实为 481。构造后、任何 HIA service/context 开始前要求 ORACLE.json 和 WORKLOAD.json 的全部字节 SHA 分别等于 q1。q1+q2 的 oracle 总数若完成为 962；这不是 Core 或 native 调用数。原 PRIMITIVES.hia、证明、参考算法和全部案例逐字不变。

## 不变的接受门与成本

每个标量仍要求状态与原 F32 字全部一致；dot 仍要求状态、完整 input/output SHA 一致，失败输出仍保留原 sentinel。保留原四观察比较、962 个 Core / 962 个 native 顶层案例、零 warmup、固定 repetition 1，以及独立记录 compile/admission/encoding、内部 dot add/mul、服务 I/O 和 cleanup。只在实际测量全齐时报告这些完成计数，未知不得补零。

新 operation_key 和 run_q2 只用于已终止 q1 的明确恢复；不自动重试任何未明终态。主 alarm 300 秒只覆盖主体，取消 alarm 后的 cleanup 单列，外层 supervisor 600 秒包含 cleanup。资源、64 MiB artifact 接受上限、Hepta 源包、121 个依赖和 linker pins 不变。完成后复核原证据和新源全部不变。

这是数值原语资格，0 模型 forward、0 BP、0 owned 调用、0 交易调用。它尚不证明 Torch BLAS、ACT2、F64 softmax 或全模型等价。此前真实语义 q2 继续只称 native patch + Torch evaluator。

## 准备与执行分离

本恢复的准备仅复制/哈希/AST parse/写差异，不导入 CASES、REFERENCE、Hepta 编译器或 service，不执行数值案例。新 FREEZE 和完整差异经 root 独立审阅后才允许唯一 q2 资格。旧 q1 及其原静态审批不覆盖这个新执行身份。
