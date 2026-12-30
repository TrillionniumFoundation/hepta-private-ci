# 显式严格 Q24 原目标下降门

源码提交：`b09e6528f9118ffd1ba03789f522b75cfc1d391a`，基底 `cbb3af528ec0bba8b62988fe08da9ab83ae01b73`。
状态：8 个源文件已远端全文/blob 核对；本后继 Rust 测试、Clippy、fmt 尚未执行。原 cbb3 真实资格的 Native fixture InvalidConfig 失败不因此消失，须另合最小合法宽度修复。
本切口保留原 ridge candidate / payload，只增加可核验的候选接纳条件，没有安装权重、授权来源或发放收益。

## 目标和整数单位

原目标由 `anchored_head_ridge_objective_v1` 定义：同一批单位权重样本的平方误差，加一次固定 source-head prior 的 L2 正则，包括 bias。令 Q=2^24，x 是追加 bias=Q 的 raw feature，y 是 raw target，a 是原 source 参数，z 是候选 raw 参数，lambda 是原 lambda_q24，则：

`Q^4 L(z) = sum_rows,actions (x*z - Q*y)^2 + lambda*Q*sum(z-a)^2`。

使用原 exact Gram G 和 RHS B，且 d=z-a：

`Q^4 [L(z)-L(a)] = d'G(z+a) - 2Q*d'B + lambda*Q*d'd`。

共同的 target-square 常数严格抵消，不需要制造缺失统计。计算不使用 binary64 residual 判断符号；逐样本独立 primal oracle 用原 rows 验证。这里是“Q24 表示参数在原 ridge 目标中的差”，在 head inference 另一次整数除法截断之前；不是实际任务正确率或量化输出后另一个损失的证明。

函数 `cell_head_ridge_q24_objective_change_v1` 同时核 declaration、原 semantic/prior/objective、完整统计与来源 digest、source/current generation、candidate generation+1、encoder、action geometry、固定 value/uncertainty 行及 bias、abstention，以及原 L2 预算。
所有中间和累计 i128 算术都检查溢出。超出检查容量时返回 ArithmeticOverflow，不给出猜测符号；部分合法大范围统计因此可能被拒绝，这不是数值可行域的全面覆盖。

## 真实端口和调用路径

`CellHeadRidgeUpdatePortV1::new_strict_q24` 实际求原候选，再检查上述完整目标差：

- 负值：可返回原格式 Candidate，并在 Prepared 中保留封闭构造的精确报告。
- 零或正值：NoUpdate；保留一次 solver 和一次 objective check 的已发生成本。
- 绑定或算术无法核验：明确拒绝；检查错误同时保留在 last_attempt_cost.objective_check。
- 数据、steps、working bytes、elapsed 预算仍走原检查；检查时间计入原准备/编码计时。该计时不冒充整个 host 调用的 wall time 或硬抢占截止。

`CellHeadObservationHostV1::new_strict_q24` 组合原实际 artifact / semantic / bundle / writable Cell owners 和 Replay 权限路径，在它内部选择该严格端口。原默认构造函数行为保持。实际 `native_replay_cell_head` fixture 改为显式严格 host，核真实观察、当前头、source/statistics 绑定和严格报告；这仍是显式夹具，不是生产默认 CLI 自动装配。

Prepared lineage 增加独立 strict 域和报告 digest，完整原 request / 参数映射 / 候选仍由原 binding digest 绑定。精确重放保留原收据和报告，但 solver_invocations=0、objective_checks=0，不能把旧负损失再计一次训练收益。旧 payload 不声称携带独立可验证的 strict 证书；冷载者不能只凭数值 payload 推断收益或奖励授权。

## 与 polish 的兼容边界

`solve_anchored_head_polished_v1` 证明相对初始舍入 ridge 解的精确 unit-step 下降，其新 words 不符合旧候选/codec 身份。因此本实现不调用它后把新 words 塞回旧 payload，也不改变跨代 anchored campaign 原目标或 prior。Polished payload、跨代 strict 接纳和生产部署仍是后续独立工作。

新单步回归保留明确反例：source a=(0,0)，features=(0,Q,2Q)，targets=(-1,0,1)，lambda=Q。连续 raw 解为 (8/15,-2/5)，表示解为 (1,0)。原目标从 2Q² 增至 4Q²；旧端口可产生该数值候选，严格端口必须 NoUpdate。原跨代量化反例和原 polish 回归不改。
另包含改变参数但恰好同损失的 tie、真实正收益/旧 payload 兼容、完整请求重放冲突、24 组多 action/分数 feature primal 对照（原 prior、solver 与独立损失同步使用 lambda_q24=Q/2、Q、3Q）、prior/generation/source 绑定、预算前置拒绝，以及合法大统计导致检查容量失败的真实成本回归。24 组是一个测试内数据，不伪造 24 个测试通过数。

## 待运行资格

新增 7 个 Neuron 测试，过滤路径 `cell_head_update_port::tests::strict_q24`；实际 Native 集成 target 仍为 `native_replay_cell_head` 的一个测试函数。
由根代理固定与合法 sparse fixture 合并后的 SHA 后，以项目原 `just test` 做受影响 crate / 集成验证；通过后 scoped `just fix`、原 `just fmt`，不在 fix/fmt 后重新测试。
没有改 Cargo、Bazel lock、测试 timeout/retry、授予策略或共识奖励。
