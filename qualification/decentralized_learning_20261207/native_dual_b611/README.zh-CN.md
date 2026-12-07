# 原生高维 Cell 双空间岭回归

本层新增显式 action-only dual ridge API。原 CellHead 推理支持 4096维/16动作，而旧 primal 训练限制64维；旧入口保持原限制。新入口把求解规模变为样本数 n（1..256），保留真实 feature-owner binding、generation、预算、数值拒绝和 Q24 artifact 检查。只改 action 权重与 bias，value/uncertainty/abstention 保持；所有回执 DENY_ALL。

基准 a711531c6e21b4cd26a236daed011b9db1dd206f 的 codex-rs tree adefc1f9d82b446e4b77fa27bfa2916069b471d6 等于已发布 #8093 的 d15fcc8df8e74ce363ef34378a3eef0b84d0b3c5。未包含 #8106 的后续 deadline 修改。

令 Z=[X,1]，父体B0，one-hot目标Y。SUM目标 J(B)=||ZB-Y||²+λ||B-B0||²（含bias），λ>0。唯一实数解为 U=(ZZᵀ+λI)⁻¹(Y-ZB0)，B*=B0+ZᵀU。代入 (ZᵀZ+λI)ZᵀU=Zᵀ(ZZᵀ+λI)U 即证明与同一 primal 目标等价。这是标准线性代数；浮点/Q24路径不保证逐位相同，也不证明深层非线性学习可全面替代BP。

新增训练没有自动接入 strict ModelUpdate journal，不提供新授权、独立评测、采纳、统计证书、PoUW或foundation model能力。

## 预算和数值边界

设 p=d+1、k为动作数。分配前检查 FP64 payload=8(2n²+2kn+4n) bytes，logical dot terms=n²p+2knp+(n³-n)/6+(n+k)n(2n-1)。payload覆盖Gram、factor、RHS、解和scratch，不含Q24输入/artifact/哈希/allocator/RSS；不复制n×d FP64特征。terms不是完整FLOPs或耗时。类型允许的最大尺寸组合仍需显式预算。

复用原solver有限值、inverse residual、relative residual、condition拒绝。回执condition描述n×n dual系统，不是primal condition，也不是区间最优性证书。参数按Rust f64.round的ties-away规则Q24舍入，重新核验参数幅度、更新上限、generation和canonical digest。训练/计划digest使用新profile domain，不自动转为旧全通道统计/证书。

## 真实测试

| 阶段 | 观察 |
|---|---|
| test-01 | 新测试继承assert_eq宏有歧义，构建exit101，0测试进入；保留原源和stderr。 |
| test-02 | 显式导入pretty_assertions后450 tests run、450 passed、0 skipped；nextest测试阶段16.485秒。生产算法未改。 |
| just fix/fmt | 均exit0。fix只删除新测试一个多余的Copy字段struct-update clone，四个旧测试警告保留。 |
| style-review-01 | 五个测试源码经该明确test-only修正与同一rustfmt后，逐字节等于最终源码。不是重跑测试。 |

新增8项测试涵盖1024维独立解析解；四种维数、两种λ、非零父体与bias的primal/dual对照（Q24参数差至多1）；65/1024/4096维与2/6/16动作；预算恰好通过及少1拒绝；非法计划/标签/身份/generation；重命名训练输入不得当holdout；父体零残差保持参数；病态tiny-regularization真实拒绝。解析例在首尾坐标取±1，λ=2，动作权重±1/6、bias=1/4，无需调用solver手算即得。

命令在独立worktree的codex-rs执行：

    just test --locked --offline -p codex-hepta-neuron --test-threads 2 --retries 0
    just fix --locked --offline -p codex-hepta-neuron
    just fmt

依AGENTS顺序，fix/fmt后未重跑测试。16.485秒不是完整构建或模型任务成本，不据此宣称BP加速倍数。高维数值/协议夹具不是语言模型泛化或独立用户数据。

## 尚需分别验证

真实语言模型特征、真实teacher动作、独立新任务质量与完整训练/评估成本另行冻结和执行。teacher错误必须保留；合法但错误标签不能被oracle静默替换；格式无效会按预先合同拒绝拟合。训练和已揭示验证样本不能再称fresh。Cell训练API通过不自动推出多来源持续授权、Circuit路由学习、跨用户网络或foundation model目标通过。
