# 独立 witness 已确认后才准入当前训练数据

## 固定范围

本补丁以 main `430f7da79585611adc14e192c1c349aa822f37ee` 的完整源码审阅为起点。
研究分支 `d790c921820f2159f2a92381e8def1abbab408ef` 上两旧文件的实际 Git blob 与该 main 相同；
两个新模块路径在这一研究提交的正常 contents API 均返回 404。
现有根 AGENTS 全文已读；codex-rs、crate、src 三处没有额外 AGENTS；不新增依赖。

## 正常失败状态与缺口

`LedgerWriter::new` 允许 ledger 比独立 witness 领先一条，以保留提交后丢失确认的正常恢复入口。
`commit` 对这种状态只准最后一条完全相同的已认证事件重试，确认后返回原幂等回执；
witness 更新失败保留 `IndeterminateAfterLedgerCommit`，并非撤销已经落账的事件。
原 `freeze_dataset`、`revalidate_dataset_snapshot` 未检查该独立确认状态。
因此“历史事件仍可诊断读取”和“训练数据已可作为当前输入”在原入口没有分开。
本结论来自源码控制流审阅；没有执行异常状态重现、原候选或测试。

## 最小行为变化

新增 23 行私有模块，复用原 `validate_witness_state`：
先分别读取当前 ledger 与 witness frontier，保留原 binding、segment、sealed frontier 校验；
只有返回 lag 0 才继续 freeze 或当前 revalidation。
lag 1 返回现有 `WitnessLag`；backend/witness 已有错误原样通过 `?` 返回。
`read_dataset_records` 仍经原 revalidation 入口，因而自动取得相同保护。
整个改动为四个 Rust 文件 +234/-0；原大文件只有模块声明、两处调用及相应说明。

本检查不追加事件，不写 witness，不修复、截断、重放或自动确认。
原 constructor、authenticated append/idempotent replay、恢复与原错误类型保持不变。
`snapshot`、`records` 等诊断和历史读接口不加这项门，恢复所需原始状态仍可访问。
当 witness 落后于任何当前尾事件时，即使旧 dataset 的选中事件较早，也暂拒当前训练使用；
这是一致的当前 frontier 门，不把历史 receipt 改写成另一份数据。

调用次序有明确变化：未确认 frontier 的拒绝先于 receipt 或 freeze evidence 的后续校验。
frontier 已确认时，原签名、目标、源事件活跃性、纠正、撤销和 unlearning 校验继续执行。
本补丁不把 `revalidate_dataset_snapshot` 升级成对原 Evaluator freeze 签名的重新验证；
也不改变 caller 应保存真实签名 freeze evidence 的现有约束。

## 必要回归候选

新增两个测试复用现有真实签名 fixture、durable ledger/witness 与正式恢复构造器：
1. 一条未确认尾事件时 freeze/revalidate/materialize 均拒绝且不写状态；
   精确已认证重试后完整 `AppendReceipt` 是幂等回执，ledger 不重追加，
   witness 与正常成功源完全相同，随后 freeze 与原完整 dataset 相同且原 records 可读。
2. 对真实已认证 correction 的同样恢复，只解除确认等待；
   旧 dataset 在恢复后仍因原源失活而被 revalidate/materialize 拒绝。

这两个测试保护新门与原恢复路径的组合，不宣称已执行。
没有删除 cfg(test)、跳过原测试、放宽权限、改变 `DENY_ALL`、导入新的 public capability 或将 metadata 充当签名。

## 工程验收与其余未闭合项

本交付只做完整文本阅读、字节/hash/差分核对；AST、编译、测试和 formatter 均未运行。
应在固定实际源码提交及完整 workspace 下执行 crate 的正常 `just test --locked -p codex-hepta-learning-ledger`，
随后按根规则执行相应 `just fix -p codex-hepta-learning-ledger` 与 `just fmt --base <实际前像提交>`。
测试与后处理身份要分开保留，不能把测试前通过外推到修正后字节。

这关闭的是当前数据准入的源码缺口；尚未关闭其实际工程门。
它不新增训练失败成本 journal，不把 inference 的持久成本事件改称 learner 成本，
不证明多模态状态充分性、全局 NDU 最优性、自然任务收益或通用 credit/参数授权。
