# R349 有限时域 / paired 保存界：独立数学与 V1 源码审阅

## 状态

本报告对应不可变 V1 源件 93eca6b6ed32d1d11beaf95f2bc926274e745601，230,770 B，SHA256 677c3af643ed95917e0a04e414d2c47d84e62f5c0b6a876deb5edf968e40933a。

数学 L5–L11 及 paired_bounds.py 未发现确定错误；未来 L12/逐层独立校准也明确没有冒作旧事件的自动推论。V1 的输入首错/后验读取合同发现两处确定源码缺口，已交 Root 与作者，Root 尚未执行 V1 并要求独立最小维护后继。不能把“数学路径通过”写成“V1 owner 已无缺口”。后继审阅另见 SUCCESSOR_REVIEW_ZH.md（待实际取得后填写），V1 原件保持不变。

本 agent 没有导入或执行三个新模块，没有重构样本矩、执行新界、PRNG、平方根、超越函数、inverse、求根、NN、H、普通 Git ref。唯一运行是 IDENTITY_AUDIT.py 的原件身份/AST 核对：1,130 项全部通过，exit 0，内部耗时 0.10263400900294073 秒。

## 来源和覆盖

完整阅读新 THEORY_ZH.md、PROTOCOL_ZH.md、三个 Python 模块、SAVED_SCOPE 与 LOCAL_INVOCATION。旧 calibration 的半径/矩部分、decision 的 C9/C10/固定 baseline 路径和 simulator 的全支持/费用定义作回源对照；旧全部科学源的先前语义审阅来自 immutable peer 4560cf182d1c556faee4cfd96c21b981524996b7，本次不重复执行。

21 个 V1 成员的嵌入 pins 和作者本地全文一致。CONFIG 的三个模块 pin 与 AST 语法核对通过。原 R349 archive 401,397 B / 9d915f4099672a9bd8f7ab3c74d96ecbc902c8298c8749c99b22d5f47f37f501 再作只读 whole hash 和 500 成员逐件 hash；全部与 CONFIG 对应。原 PROTOCOL、THEORY_REVISED、calibration/decision/reference/simulator 六份父文逐字相同。输入及本地源的 23 个实际路径前后 metadata/hash 均一致。

本次这些检查不等于执行新统计分析。旧 archive 的 500 原件及其先前实际审计与新方法身份分开；并不把“已读到所有原字节”解释为新均值或新 paired 下界已算出。

## 1. 新界依赖的是 E0，不是任意 C4 标签

应保留准确前提：E0 是原两个训练冻结 critic、全部合法 state/action、全部原组合的均值和原二阶矩共同有效事件。原 C3 方差界与 C4 backup 区间由它导出。如果仅给某个 backup 外区间，不能反推二阶矩约束，也不能无依据识别概率集合。

paired_bounds.probability_box 使用的量恰为：

- 原 frozen critic 在两个完整后继的值 v0、v1；
- 保存 mean、mean_error；
- exact_sum_squares/n；
- 原 radius，二阶矩误差 min(1,radius)。

它没有用 LAW counts、真实概率或 true-policy value 缩小概率区间。保存的根 law 有且只有按固定顺序给出的两个 after 后继，故均值和二阶矩对 child0 概率 p 都是线性函数。一个函数为常量时，只核其常量是否落在旧矩区间，不虚构 p 信息。两个 critic、两个矩约束与 [0,1] 求交包含真实 p；空集显式拒绝。

LAW.json 在 Saved 构造阶段会作为完整 JSON 解码，包括随后丢弃的 counts 字段。因此正确表述是“counts 不进入新界、P 的计算及选择”，不是历史或物理意义上从未接触含真值的字节。原 true-comparison JSON 在四份 BOUND 与冻结清单写完后才解析作审核；研究者早已观察旧结果，仍须标 post-observation。

## 2. 有符号传播与 H 逆

固定任务为 h=rho=M=1，lambda=beta=1/4，I=[−1,0]。完整支持的 F 单调且常数保持，所以 F(Y) 处于 Y 的完整最小/最大之间。原费用在 [0,3/4]；H(−1)=−2+(1/4)logcosh(1)<−7/4，H(0)=0，因此该盒确实闭合。

在真实非正区间，H′=2+(1/4)tanh(v) 位于 [7/4,2]。给风险 RHS 差的下端 l、上端 u，安全逆斜率门为：

- 下端 l≥0 用 l/2，l<0 用 l/(7/4)；
- 上端 u≥0 用 u/(7/4)，u<0 用 u/2。

inverse_slope 完全按此实现。不能用统一 4/7 同时缩放正下界和负上界；当前实现没有这一错误。

对每个固定策略、每个 anchor，correction 保存 V_child−g_child 的有符号范围，并把 V_child 与 anchor 的共同值域纳入 R。有限拓扑顺序是四个 after 状态在前、两个 root 在后，因此后继区间先完成。STOP 和已到终端的动作没有下一层 critic 误差传播。

## 3. 风险权重和概率线性极值

沿固定共同 law 的路径 Y_t，有

    DF(Y_t)[D] = sum_j p_j b_j(t) D_j,
    b_j(t)=1−beta (Y_t,j−E Y_t)/sqrt(1+Var(Y_t)/h).

完整取值跨度 R 给 |Y_t,j−E Y_t|≤R，分母≥1，故 b 位于 [1−beta R,1+beta R]。本任务 beta R≤1/4，边际非负，且 sum p b=1。这同时支持极值传播与带 p 约束的有符号逐项外包围。

propagate 对下端为负时使用较大权重、下端为正时使用较小权重；上端反之。p*m0+(1−p)*m1 的极值在区间 p 的两个端点上取得，代码没有把某个经验频率点估计当成真实概率。weighted 与 extreme 两种区间都包住同一真实差，求交仍有效；不要求它们可同时由独立 b_j 实现，也没有声称是最紧界。

R 来自全部真实可达后继的合法外区间，以及该次 correction 使用的 frozen g。它不是样本极值，也不遗漏低频后继。R 的数据依赖没有额外引入一次“条件 IID”论证：在 E0 上区间逐点包住真值，后续代数是确定性的。

## 4. 同动作没有错误取消后继策略差

同动作只在同一 state、law、cost、clock、driver、终端评价的意义下成立。这些条件在固定同任务的原 archive/source 接合中成立，不能推广到其他同名 action 或不同模型。

实现分清三种情况：

1. 两方 STOP，差精确 0。
2. after 层两方同一终端动作，差精确 0。
3. root 层同一非终端动作，用先前已得到的 children differences 继续传播。

第三项不是归零。已保存四菜单的 root.1 均为同一 quality 动作，但后继策略不同；新实现保留该差异。root.0 的动作不同时，两个 anchor 分别形成“同 critic 的即时 Qg 差 + candidate correction − baseline correction”，最后求交，没有跨 critic 擅自抵消。

同动作下 cost 从两边 RHS 差中取消；H 非线性仍由斜率区间处理。不同动作分别使用各自 law 与 cost 的原 backup，没有重复扣费或把 cost 删去。

## 5. C9 交集、旧 C10 和不一致

每个策略都相对两个原 anchor 重新形成完整六状态 residual：

    r(policy,anchor)=max_state max(|L_selected−g|,|U_selected−g|).

这不是只用 candidate 自己的 selected action，也没有调用已撤回的单侧 actor residual 推论。原本“本策略/本 critic”的 residual 半径还与原 frame.selected_policy_value_error 作精确接合。q=4/7 后的 r/(1−q) 与局部传播、I=[−1,0] 相交，仍然包住同一 V_policy。

old_C10 再和原两个同策略/同 anchor 的全局半径接合。combined=max(old,local,paired) 是三个对同一差的有效下界取大值，所以不小于 old；不保证严格变好、更不保证变正。paired 自身还与 independent value difference 相交。各处 meet 空集都会抛 BoundInconsistency，没有扩大区间、填零、改半径或读取真值补界。

V1 对一个 batch 的 BoundInconsistency 保留拒绝记录，继续其他独立 batch。此时流程 complete 可为 true，但 bound_rows_complete 为 false，新根比较数可能少于 8。必须按这些字段报告，不能把进程收口当成四 batch/八根全部有有效数值界。旧完整四份 policy、八个 root 原记录仍在原500件内，不能删除不一致或负记录。

## 6. 事后方法选择没有新增事件，但不成为历史预声明

正确的量词是：对每一份可能保存数据 D 和每一个真实 p，只要原 E0(D,p) 成立，新 P(D) 包含 p，且 local/paired 推导逐点成立。因此看过结果后使用这个已证明的确定性后处理、或把 old/local/paired 取 max，仍只可能在原 E0 不成立时出错，不需要给这三个代数表达式新增 delta。

这不意味着任何事后方法都可沿用旧概率声明。若添加新的 centered-Hoeffding 事件、未经覆盖的 critic、其他 law 或效用目标，必须另证共同事件。本稿 L12 中心化与逐层独立校准明确列为下一实验；源码未实现它们。原两层风险没有压成一次风险，未以平均时长替代 H。

“统计上仍是旧事件的推论”与“历史预声明/盲测”是不同事实。本稿如实承认方法在实际结果公开后提出，正确。

## 7. 尚未执行与收益边界

本次不产生任何新 local/paired 数值。历史八个 C10 负下界、七个正/一个负真律差仍按原实际审计保留；不能预先宣称 paired 会证明正收益。n4096 原样保留，但本次不研究新的 n 选择、额外采样成本或新校准事件。

即便某个后续真实下界为正，它也只比较原任务固定策略值；采样、计算、采用成本尚未标定成根效用，adopt 保持 false。不能推出 V* 提高、外部自然媒体质量改善或 production 采用闭合。

## 8. V1 首错和输入后验的两个缺口

### P1：tar/成员流缺少显式主错保持

saved_inputs.py::Saved.__init__ 使用 with tarfile.open(...)。循环中的 read、类型/pin 校验异常并未先存 primary。若随后 __exit__/close 又抛异常，主因会被 close 异常覆盖，main 只收到后者。extractfile(member).read(...) 创建的流也没有显式关闭/清理记录。

这是根据控制流可构造的双故障路径，不是已观察到本次实际读取失败。我们没有执行 mock 或修改原件。最小修复应给 BytesIO/tar/member stream 显式 primary+traceback 和独立 close，cleanup 单列，已存在 primary 不被替换。

### P2：构造未返回时最终 archive 复核被跳过

main 的 saved=Saved(...) 只有构造返回后才赋值。若 archive_read 已完成，而随后成员/形状/预算/信号检查失败，main.saved 仍为 None。finally 中 saved.verify_archive_after() if saved else None 直接跳过，也没有发布构造中已经成功取得的 archive_before。

这与“首末独立 archive 检查仍尝试”的协议表述不一致。最小修复应把已成功观察的 read identity 立即发布到 caller-owned progress，并让 finally 依据它/固定 config 独立读取，不依赖整个 Saved 构造成功。不能填造尚未取得的 before identity。

Root 与作者已收到两项并保留93eca原件，准备 V2 维护继任；paired数学、置信预算、菜单、原数据都无需为这两个 IO 修复改动。

## 9. 一处非数学文案差异

PROTOCOL 写36个 train raw仅核shape/hash、72个 calibration raw做直方图；实际 _raw_inventory 为全部108件都建立 histogram，train 的计数随后不参与新拟合。158976 index 计量已经覆盖这些循环，所以不是漏工作或新增训练；文案应改成全部108件计数/形状核验，其中只有72个 calibration histogram用于重建原矩。

## 10. 后继接受条件

V2 应只修上述资源所有权/首错路径及相应文案、pins；paired_bounds.py、THEORY、原500件、delta、四 batch、八根和所有容差保持原字。独立审阅将核精确 before/after、数学核不变、构造失败时已有 archive identity 可达、后验读取仍保主因及每个 close 独立记录。即使后继源码闭合，也仍不视作再分析已实际执行。

