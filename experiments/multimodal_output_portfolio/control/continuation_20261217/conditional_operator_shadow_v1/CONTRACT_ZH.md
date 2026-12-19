# Conditional NDU operator shadow V1：数学、输入与验收合同

## 独立增量

固定前像 457e5fb502e5986ac32d3f219ea12863ba8fed63，tree a4522de7bf3d9493aa75f373e20bd3c0a35d4c58。新增 conditional_operator_shadow.rs 与独立 tests，lib 仅注册私有模块及六个 exports；原 recursive、information_action、graph、owner、WAL、生产 caller 和科学源均不改。实际算三种有限条件数值，不是一般 g 求解器、策略、测量器或认证。结果恒 DENY_ALL，不选择候选、不预留费用、不写盘、不加载模型。

## 数学与真正的 g_y 效应

同一已给定公开 history h 下，原子 (p_i,v_i,c_i) 的概率为 exact Q32、和精确为 ONE。v 是右端 continuation，c 是本步右端结算的非负费用，x=v−c。不隐式归一化、最优动作搜索或补零。
- AdditiveExpected：A_h(x)=Σ p_i x_i。
- EntropicFixedEta：E_h(x)=−η⁻¹ log Σ p_i exp(−ηx_i)，η 固定且正。
- LinearYDiscountedExpected：D_h(x)=exp(−βΔt)Σ p_i x_i，β 非负、单位秒⁻¹；Δt=duration_micros/10⁶。

在 dY=−gdt+ZdW 下，g=−βy 给 dY=βYdt+ZdW。e^(−βt)Y_t 的漂移消失，条件期望得 Y_t=e^(−βΔt)E_t[Y_(t+Δt)]。共同右端平移 c 因而只增加 e^(−βΔt)c；βΔt>0 时不 cash-additive。第三个 profile 的计算真实改变该平移律，绝非将固定 CE 改名。

Brownian filtration、相应鞅表示和可积条件下，前两者分别与 g=0、g=−η|Z|²/2 的固定政策条件解相符。本有限原子函数不构造 X、Z、σ 或一般 g；不由此声称处理控制改变 law、隐藏信息、跳跃或一般 g_y/g_z。

## 递归与收费时间

可把实际算出的后继 continuation 反向送入同入口。固定 η、同概率空间/滤过、真实条件核、同目标单位和不重复收费时，条件期望 tower 给 additive/entropic 的递归一致性；确定 β 的线性 Y profile 通过折现因子相乘组合。测试实际用两个半秒子节点再在根组合，对照同 law 的一秒 flat 四原子。

这些外部条件不由 hash 自动证明。代码不遍历真实 tree、不验证 latent 可观察性/联合分布，也不验证某 continuation 是另一真实 receipt。跨步改变 η、discount 或条件核不能仍声称是同一末值 CE。

左端已付 C_start 应在本步输出之外独立 −C_start。本版本没有左端费用参数，不得伪装为右端 fee 一同折现；右端费用也不得在下一步重复扣。资源预算、reserved upper、费用换算、完整历史 settlement 和净 utility 是不同事实。

## 输入与身份

- 1..128 原子、0..4096 B 完整 history、1..1,000,000 μs duration。尺寸门先于逐原子处理和 history hash；此前 caller 容器分配不在此限制内。
- v 必须有限且 |v|≤64；费用复用 InformationCostObservationV1，只有 Measured(Q32) 且 0≤c≤64 可数值使用。Pending/Unknown 全部拒绝，包括零概率原子；未知不代表未执行或零费用。
- Measured 只是原 caller 标签，本函数不亲自测量。accounting/complete-fee/units/law 的非零摘要只绑定声明，不认证真实性、当前性或完整覆盖；遗漏而未列的费用无法由本函数发现。
- exact Q32 参数 η∈[1/256,16]、β∈[0,16]；无随机 β、控制依赖 β、running cash 或自动单位换算。
- 原 InformationContextV1 七身份沿原 digest() 验证，并要求 information_state_digest 等于完整 history_bytes 的实际 SHA256。units/normalization、law、accounting、complete fee evidence 各身份均只作声明绑定。
- 原子 id 非零且唯一；所有权重的 raw 和精确等于 2³²，零概率行仍入摘要。不得借浮点容差补缺失质量。
- profile_digest 绑定版本/末端收费规则/种类/Q32 参数；input_digest 另绑 context、四身份、duration、history 长度与完整 bytes、每个 id/weight/continuation bits/fee raw。有序输入及 −0/+0 原字区别保留。
- evidence_digest 绑 input_digest 与实际输出 bits；receipt 不含完整原输入、签名或耐久存储，重放需 caller 保留原请求。

## 数值边界

本域内 Q32 概率/参数/费用转 f64 可精确表示；减法、乘加、exp、ln 仍是浮点运算。rounding_error_upper 恒 None，不提供严格区间、跨 libm 位级一致性、决策 margin 或全局近优界。

entropic 以正概率原子的最小 net 为 anchor，仅求非正指数加权和；至少一个概率≥2⁻³² 且该项 exp(0)=1，不因零概率极小值被选作 anchor 而令整和下溢。其它小项可下溢，不据此产生严格舍入界。最终拒绝非有限输出，不 clamp 回可用数值。没有运行 CPU/RSS 或一次通过声明。

## 七个有意义回归，尚未执行

1. 同两点 1/3 的值分别为 2、2−log cosh(1)、2/e；共同 +3 平移分别增加 3、3、3/e。
2. v=2、右端 fee=1、βΔt=1 时为 1/e；错放左端则 2/e−1。零概率 Pending/Unknown 仍拒绝。
3. 同 law 两级条件递归与 flat 四原子对照，三 profile 均真实调用新入口，不调用模型或训练。
4. 缺失 probability mass 不归一化；128 原子/4096 B history 接受，129/4097 拒绝，尺寸错误先于坏 context/重复行。
5. 同请求同 receipt；history 替换须重绑原字 digest；同值不同 profile/信息改变绑定，输出仍 DENY_ALL/无舍入界。
6. 非法 η/β、NaN/Inf/越界 continuation、负 fee 拒绝。
7. η 两端点下，零概率极低 payoff 不影响唯一正概率 64 的值，检验 anchor 排除不可能行。

## 兼容与正常后续门

旧 public 类型、函数、枚举不变，新入口独立导出。既有 Group Sum/Max/Min/Pareto、recursive 的 Q32 投影、information_backup 的未归一 raw-weight 语义和 CE 科学实验均不被替换。新原型不默认接任何生产 daemon，也不生成 owner 权限。

本次遵守 ROOT 静态限制，0 AST/import/编译/测试/fmt/H/ref。根 AGENTS 的正常 just test → scoped fix → fmt 留给 ROOT 应用后的 source-bound 门；最小测试为 whole codex-hepta-ndu，七新叶全部须出现成功，原叶不删，总数不预填，旧 CI 不能覆盖新字节。

真实生产接入尚须 owner 的同 clock/budget/条件状态、单位与完整成本结算、可观察来源、模型/continuation 身份及实际比较时刻的覆盖。原型的数值 receipt/hash 不代替这些事实。
