# 自然 full400 目标、终端与原始 bank：有限接口资格 v1

## 1. 范围与原字闭包

本包只准备一次新的有限资格，不训练参数，不调用 foundation encoder，不改变已发表的 core v3、objective、terminal r2、bank 或 C0 算术。核心来源为 commit 7a4855fda5dbbcac2c9019c47ff605f8e46afb7f；core v3 的完整 owner、节点、trace 和输入身份沿用。原 25/28/10 与 fullchain 39 矩阵均不重放。本包中的 47 组是新的目标/数据流检查，另有共享 framed/Fraction 存储资格。所有计划数只在实际返回和保存后才能记为完成。

A、B 使用旧合格 synthetic Memory 的原字恢复：两份不同的合成单位 embedding 配同一个观察 packet。这不是声称同一 raw 在真实 foundation 下产生两个不同 embedding。C 使用原 16 条完整 bank；8 train 和已经暴露的 8 eval 只作开发输入资格，任何数值不能自动成为自然质量或样本外收益结论。

## 2. A：独立连续叶 G/M 与两套目标

设节点可见 actor 为 pi，内部 innovation 为 p；它不是 Y 的 posterior。输入 G[path,row] 是独立连续 gross leaf 值，M[path,row]>0 是独立连续 external conditional exponential moment。二者在资格中是分别给定的变量。NDU 用 G 和 C0；external CE 用 M 与真实物理路径概率。不能把 C0 风险后验作为物理 reach。

每个非末节点的两个 Continue 分别使用已保存完整 400 状态和两个 child NDU 值调用原 C0。当前 Continue fee 在该非线性输出后按原合同支付；费用结构不得移入 child 代替。根静态基费 6、动态 7，Emit 9、每段 Continue 18，单价 1/2000，setup/copy 在根只扣一次。静态 path15，动态16/34/52 只是声明的抽象收费，不是硬件时间。

NDU 反向以真实 CE tilt 分配 credit。C0 pullback 提供 child、p、local full400 和当前 fee 的 cotangent；其中当前 profile 的 local preference 只读前8 boundary，另392坐标为零。actor logit 梯度包含 floor actor 的 softmax 导数；第二层 forced Emit 没有 actor/control cotangent。external CE 独立对物理路径 log mass 及 M 反向，local C0-state 分支为零。G/M 交叉 bar 必须为零，两个独立目标的 head bar 都为零；这不冒充硬 codec 的总梯度。

五个方向各对两目标作中心差分，共10次：G、M、actor_w、frozen kernel.weight、body76。各加减值和解析预测先完整保全，后比较。G/M 变体复用原合法 Tree；actor/body/kernel 变体用真实构造器并实际 forward，绝不修改 Tree 后重做 seal。body 的解析量用完整 physical adjoint，包括 carry、actor/kernel 依赖及 C0 的 local-state 项。两个完整 VJP 分别用于 NDU 和 external CE，均沿20边逆传，initial_pullback 恰好一次。

另加1个 isolated preference-state 检查：冻结根 incoming action credit、两个 continuation、p 与 fee，仅对 C0 的 boundary 输入作固定方向扰动。用原 root 的 local cotangent 与方向内积比较。这里是独立的状态输入偏导，不是伪造一个改动了 root state 的 Tree，也不能用它代替 body 全链检查。

全部 h=2^-13，判定为
abs(FD-analytic) <= 1e-8 + 2e-5*max(abs(FD),abs(analytic))。
这是预注册 F64 工程资格，不是严格外向舍入误差界。所有17方向/39树的旧 fullchain 资格不因这里通过而被重标成功。

同状态冲突负例通过合法 owner 的前20 body input weights 置零后实际生成新 Tree；先保存并检查 sibling 的全部400 F64字确实相同，再要求不同 G continuation 被拒绝。其余负例修改的是显式独立叶输入或 Objective 返回身份，不改 Tree 核心字段或 seal。

C0 每次 request 与完整 returned callback 都保留；故意 request callback 失败计0新 C0，故意 returned callback 失败计已完成1 batch=2 scalar。该失败是受控接口 fixture，真实返回和费用不能丢弃。

## 3. B：实际 hard 输出与有限 antithetic 代数

复用 A 已产生的 N2 static Tree。先 core.emit_all 完整返回，再用显式 synthetic decoded targets 评分；targets 的 valid/values 是固定合法夹具，绝不标成一次未执行的 target decoder 返回。两份目标只在 packet.missing 坐标取固定填充值，其余 visible words 保持。

baseline 每 row 一次 compose；两个 row 各构造一个固定 epsilon/sigma pair，同一 state/node 的实验条目使用相同噪声。epsilon 是确定性代数夹具，不从 RNG 抽样。四个模态的 sigma 固定为 (1/8,1/2,1/2,1/2)；只扰动消费的 missing 坐标，其中 text 每个 missing 字符仅 ASCII 33..126 的94 logits。每 pair 消费15,288坐标。两个符号的 preclip 数组、实际 clip 后全 head 输出、真实 UTF8/PNG/WAV/AVI payload 和解码值全部保存；硬输出不作固定 epsilon 的中心差分。

每个实际 proposal emission 对同一两个目标按精确 (1/3,2/3) law 评分。令 G+、G- 为精确加权 gross；M+、M- 为原函数保存的 F64 exponential moment。保存的输出 bar 必须逐字符合
b_G = ((G+ - G-)/2) * epsilon/sigma，
b_M = ((M+ - M-)/2) * epsilon/sigma，
仅写入消费的 missing 坐标；可见坐标及 text 未消费 logits 为零。
参考检查只重新组合已保存指数项，不再算 exp 来冒称独立区间证明。

这些是有限固定噪声的 score-algebra fixture。没有声称一次 pair、非线性 C0 或 CE 插值的无偏全目标梯度；Rao–Blackwell 新方法不在本包。objective.proposal consumer 应正确将 terminal_quality_bar 与 terminal_moment_bar 组合到对应四个 head 输出，再通过原 adjoint 做一次 static physical VJP。真实 hard objective 一律保持 head bar=0。

B 的13拒绝覆盖 noise shape、scale、内容变化、sign、概率质量、目标顺序、费率、head mean、K、跨节点 scale、proposal 不能冒充 actual、actual Tree binding 与 actual fee。为了分别触发 mean/scale gate，另构造两个合法但属于负例的 pair，原始返回和成本也保留。因此 make_proposal_pair 总6尝试/4返回/2拒绝；compose_proposal 总6尝试/4返回/2拒绝。并非只有两个总 pair 调用。

## 4. C：原始16条观察、生成、然后 targets

bank 模块与固定 BANK_MANIFEST SHA 原字绑定。只接受完整 train8..15 与 eval0..7；保留全部 raw、原 encoder JSON、6144B raw/unit vectors、F32 embedding 与来源绑定。F32->F64 是精确数值提升，不重归一化 embedding、不重算 encoder。另以每一个原F32 word独立 struct.unpack/pack 验证，49,152 attempted/returned scalar checks 单独计数。

先读两个观察 batch，实际各做一次 N8 static full400/tree/head，再完整保全两个 emit_all 的所有16×4模态返回，之后才打开 target 读取门。空 emissions、另一个合法 split 的 Tree、缺一个模态的 emission 都应在首个 target read 前拒绝；外层 callback 还有独立的全局顺序 guard。原 bank target API 是普通来源/内容身份检查，不是对恶意调用者的认证协议。

每个 split 的32个 targets读取/解码后分别 score_tree/evaluate_actual；两个 split 合计64个。输出值只说明该固定初始模型、已暴露开发输入上的接口运行；没有训练、选择、样本外检验或自然收益声明。最后重读 manifest 与全部已使用唯一原文件确认没变。

源文件读取计数：
- 首 manifest 1；
- observed raw64 + embedding16 + encoder JSON64 + vectors64 =208；
- targets64；
- postcheck manifest1 + U个实际唯一使用文件。
所以总读取为274+U；U取真实返回，不猜成272。每个 read 的 request、完整 raw return 与对应解析返回按原 callback 保全。

## 5. 成本与返回边界

计划47科学组：A19、B20、C8。8动态+3静态=11 Tree；160 rollout=2,560 batched forward ticks=5,120 example ticks；3 complete physical VJP=40 reverse segments、3 initial reverse、3 input reverse。forward 的171 complete head batch含354 examples，实际离线所有分支计算成本不等于16/34/52的部署路径价格。

C0：113 forward batch/226 scalar（含一个已返回后故意失败的前缀）；10 reverse batch/20 scalar。26 score_leaf；22 compose；88 serialize；320 decode。normal proposal2，加2个合法负例 pair；0 RNG。terminal.conditional_actual 完成26个显式 exp 项，actual objective另18项；44只覆盖这两个明确源码路径，不是全部 NumPy/C0 算术。所有独立参考代数、检查、序列化和 I/O 也进入实际 CPU/wall，不能用 wrapper 调用数说成所有机器指令数。

attempted、returned、retained 分开。调用已返回但写帧失败，仍保留 returned 计数；完整未确认帧只能作为审计候选，不能自动当作成功 retained。最终 source/环境/PROCESS/外层 exit/完整ZIP均是验收条件；一个内层 passed 不覆盖后续 close、fsync、归档、deadline 失败。
