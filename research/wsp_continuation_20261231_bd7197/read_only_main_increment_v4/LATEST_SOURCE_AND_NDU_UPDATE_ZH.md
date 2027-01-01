# 当前源码、NDU 误差桥接与原生接线

这是 2027-01-01 的定域源码审查。PFT/FBSDE 固定 hepta-private-ci@e9f798dd2d6d34872a6d1df0789c98d080e9c5a8；完整收益 L2 补充固定 e367716b6b1edc02d3670bcdc9f52dfe51c1003d。准确读取范围见 SOURCE_BINDINGS.json，没有重跑上游全部实验。

## 参数坐标变化必须保留原目标

最新 parameter-field metric transport 要求数据项和先验惩罚同时变换。B=TQ 时，原目标 ||RB-G||²+||L(B-B0)||² 对应堆叠系统 [RT; LT]Q≈[G; LB0]，并保留 QR 压缩的正交残差常数。在 Q 上另加各向同性 λI 一般改变目标。矩形映射的 null-space 锚、奇异 Gramian 的可达约束，以及 cell 合并后共享先验只计一次，也必须保留。坐标改写本身不增加表示能力或真实收益。

这直接约束 scorer3：原 parent 的有效 F32 权重预算才是可行域；A 的理想球、当前 child 到候选的距离或 r5 提案域都不能冒充整个实际允许域。正在推整个 A 域的决策外包络，只有有效上界排除翻转，才能停止整个输出头的分类搜索。

## First-Passage/Reset 必须保持物理问题

最新 HCSN FBSDE 文档保留物理时钟、first-passage、age 与 reset 边界。已知滤过中的可预测 hitting 不能改成平滑 Poisson hazard；action clock 步长不能冒充物理时间。事件奖励进入 backward value 跳跃 ΔY=-r，边界为 V_A(t,0)=r+V_R(t,0)。同一问题的精确改写保持原值，可以降低求解成本和误差，不会凭表示变换提高真实最优收益。

因此要先判明缺陷来自丢失状态、错误边界还是改变了 law/费用/目标。权重修复必须对照实际消费者与原任务语义，不能以算子内部恒等式代替端到端收益比较。

## 完整收益 L2 误差进入 NDU 接受门

新增独立数学审查通过的证明使用仓内标量目标 F(X)=E[X]-beta*Delta*(sqrt(1+Var(X)/Delta)-1)，beta≥0、Delta>0。若 X、Y 是同一概率空间的完整净收益，D=X-Y，则

|F(X)-F(Y)| ≤ |E[D]|+beta*sqrt(Delta)*||D-E[D]||₂ ≤ sqrt(1+beta²*Delta)*||D||₂。

均值和中心化误差正交给出紧系数；在非平凡 L2 空间上它是锐的上确界。若完整收益在宽度 R 的共同区间，系数收紧为 sqrt(1+beta²*Delta*R²/(4*Delta+R²))。主文保留退化空间、R=0 和固定策略类的例外。

代理改善下界 L_proxy 必须扣候选和原点两侧完整误差：严格接受要求 L_proxy>margin+epsilon_c+epsilon_b。一对候选的界不等于全类最优性；统一误差与代理求解差 eta 才给 eta+2*epsilon。

实际 Rust 单步输出还经过 H^-1，不直接返回 F。绝对误差传播需要 H 的正导数下界；正改善量的下界需要导数上界。多期递归 NDU 不自动等价于对累计收益计算一次 F。当前 Pocket 的 Brier、logits、ACT 与参数范数尚未提供完整金融收益耦合。费用、停止、动作依赖转移、两侧真实边际 law 都要绑定；相同 seed/行号不足。配套合同是 source-only，默认 NOT_COVERED，未安装实际任务语义签发器。

## 最新 count kernel 已有固定域原生实证

原结果提交06bd3a6b356f5027329b050ea0a1c2a24da4f2c6记录2次编译/链接、48 VM、48 admission native加24 owned native，共72 native、26进程；24 owned请求完成、0 pending。完整缓冲区3,201,789 B；8个正例覆盖66,560 u64槽，16个负例检查全缓冲区不变。

本次独立复核是116项源码/结果/元数据一致性检查，未重跑原实验，也未全读私有ZIP。T63是独立fixture，不是已运行64次连续更新。T64两平面各2^63、合计2^64，必须保持整数串或二进制精度。旧b187快照下native=0只能作为历史状态。

原实验固定Hepta4959d90065628ef211531e7272e74d4f980d11b3，不替代本任务329f2fa161091262ae6f24bff91256a66047e4f5的SDK资格。该实证不闭合真实PRED/Agentd、posterior、Reset/CallPut/Q/NDU收益、任意历史、并发或崩溃恢复。

## 解析剪枝与 Pocket SDK

已证明的已知对称HMM阈值h≥p(1-p)给出所有有限历史MAP=最后观察的充要边界。新增HIA u64源与可信适用入口只覆盖均匀初态、固定终点纯误判收益；NLL/Brier、累计费用、停止、未知先验不受该剪枝支配。源码尚未新增编译/VM/native资格。

Pocket768字SDK最终source freeze为62bc4b06deb99c17f67647af1e9910e0c440fc05d48817a54abd04a3dd23ca61，独审通过。原SDK service.call、store、SQLite、acquire/invoke/release保留。资格固定4 VM、4 native、4编译/链接；事务固定10 native、2原parent norm，总是拒绝采用并恢复完整9988 B。六因子中固定的五个非A包括B。

metadata构造含内置discovery验证与assembly round-trip，不能说所有HIA parse/verifier为零；target emit/encoding/VM/native/lease为零。固定compiler492源已物化。最终SDK source stager启动响应超时无job id，仍UNKNOWN；未据此启动metadata/native。只读恢复原身份，不把控制面超时记为源码或模型失败。

## 官方 WeightCode SCAN 单次重放准备

代码固定401fe225f9553156a6f34bfa723dc965ee33a096，公开HF数据固定4c27541829737b8a4c438634d12792043409706d。ROG metadata job1a2d05794c9-17916-cc2已核验242源、19数据文件；模型导入、参数解码、程序应用与模型评估均为零。实际重放需核对canonical child SHA、257个改变参数、2568新命令及1000旧命令。作者公布的新命令提升99.8053个百分点、旧命令变化0，仍是作者记录。

独立源码审发现replay_session的child SHA不匹配仅设置exact=false，module.run仍继续评估；官方CLI最终根据matches_paper返回0或1。自写wrapper必须显式验收exact/matches_paper。scan_experience还会评父模型primitive/old经验，不能漏计这些前向。CLI内部runner固定4线程、8GiB地址空间；顶层--threads=1不改变子程序设置。原程序限时不覆盖拆分重建和最终测试，须另绑全流程预算。最终保留程序内部调用数仍待其全文检查。

已优先查正常HeptaRuntime：Colab qiqian账户身份请求失败；Kaggle qiqian/sunfo/tomas均401。没有科学分配、plan/execute或修改资源/账号合同。ROG作为既有绑定回退；当前H同步及异步读取超时单列控制面阻塞。

## 状态

新增证明、独审和源码定位已保存；新Pocket原生资格、官方SCAN科学重放、整个A域决策可达性、未暴露市场样本、实际完整收益及全局NDU比较继续推进。生产采用0、真实下单0；尚不声明全部blocker或连续20小时研究完成。
