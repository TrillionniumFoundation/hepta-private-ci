# 两项最小 corrigendum 要求（不修改原包）

被审原件：`repo_audit_b2_discrete_gaussian_law_bridge_v1/THEORY_ZH.md`，23,503 B，SHA256 `fccc80fd78d21abbb223e3c0be47037c3c69ca3f0e1f85eca1876ed3d6e57548`。

## C01：同 law entropic 小节须显式固定 τ > 0

定位：THEORY §3.4 首句及式 (3.10)。这一新小节定义 `E_tau,P`，随后写 `0≤Q−E_tau,P≤Δ²/(8τ)`，但没有在该小节或前文全局声明 τ 的正域。G01 自己明确限定 `0<τ_min≤τ`，其条件正确；新同-law 路线应明确继承这一必要域。

必要性是解析的：τ=0 时定义含除零；若 τ<0 且两个孩子不同，严格 Jensen 给 `E_tau,P>Q`，所以 `Q−E_tau,P<0`，与式 (3.10) 冲突。这里没有执行数值反例。

最小修订：小节首句改为“固定 `τ>0`，在原支持和原权重上可以定义……”。同时将含糊的“它正”写成“它单调”更清楚，避免误读成值非负。无需改变任何公式、门限或原 actual。

## C02：`C03 Action.epsilon` 是不存在的接口

定位：THEORY §9，原句“已有 value epsilon 则直接给 C03 `Action.epsilon`”。

已全文核对：

- F01 `ndu_positive_kernel_finite_horizon_v1/error_bounds.py` 定义 `Action` dataclass 和 `action_error`。
- C03 `repo_audit_b2_action_ce_finite_horizon_v1/source/action_ce_error_bounds.py` 没有 `Action`；它定义 `action_errors`、`node_envelope`、`uniform_envelope`。

最小修订必须将 F01 与 C03 两条入口分开：value 层局部 epsilon 直接填 F01 `Action.epsilon`，或者填 C03 `action_errors(local_errors=...)` 后再由其 `node_envelope` 消费对应两组五动作误差。不再经过 `action_error` 做第二次 inverse。

接口表中裸写 `Action.epsilon` 的一行可同步加 F01 名称，并指出 C03 的正确参数入口。本目录提供的 patch 只包含这三个文档位置，不改源函数或既有清单。

## 影响与不受影响范围

这两项分别是必要定义域遗漏和准确 ABI 指向错误。补齐后，不要求修改中央正核表示、47/120、17/120、pre-fee/post-fee 证明、W2 常数或 native/Gaussian 尺度公式。原文不能在未加条件的意义下标为全文无保留通过；本轮未发现新的源码执行器阻断，因为这个包没有已实现的新执行器。

原文件保持不动；`CORRIGENDUM.minimal.patch` 是待 root／作者采用的独立建议，没有应用到原十件。未运行候选、数值、Rust、H、Git、模型或目标读取。
