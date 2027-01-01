# B49 匹配一阶梯度对偶：完整执行封套审阅

状态：**SOURCE REVIEW ONLY，尚未授权或执行。** 当前只生成源码、逐字复制八份既有执行元数据并解析 AST；未打开五份真实参数/矩阵载荷，没有导入目标模块、运行微型资格、梯度、模型、LP、BFS、DP 或 PMF。初稿方法保留在 `METHOD_AND_COST_DRAFT_ZH.md`；本文件取代其中“runner 与输入索引尚未完成”的进度描述。方法、两臂及超参数不变。

## 1. 匹配问题与信息域

模型仍只改变49个B49字（正文144..191、195），其余147字保持原父。目标仍是原1977行约束下的 `min 1/2 ||β−β₀||²`，原严格 `2^-40` margin、1236个固定教师正支持状态及原球验收均不变。原变量目标强凸；负对偶是一般凸问题，不能因原变量强凸而称其强凸。

两臂固定各8192步，从λ=y=0、t=1开始，步长使用 `nextafter(1/96873,0)`，执行时再核其整数比满足该上界。保留原b与b+g两个提案子问题，最终原b验收相同；不读取旧active集、旧乘子、旧proposal或修复候选，不选中间点、不择优、不增步、不换学习率。

共同g为 `2 Σ(2^-53(|β₀j|+1)+2^-1075)`，只从原父和原单位坐标域生成，与直接修复已审最终源774a7d16ee3713ffaa5251430f41f1f82e956104a65d710507eec7b39a84c811的定义一致。该源仅供审阅，运行时不打开它。全部1977行统一加g，原验收b不动。guard是参数序列化保护，不是BLAS前向舍入界。

新的 `saved_inputs.bind` 只开放七份原执行元数据，核对原H `1a29e8e91f9-d253-b7bd` 的请求、启动、完整双日志、durable终态、原协议与prepare seal。原顶层结果只用于来源联结；不使用其solve/actual结论选择超参数。

随后才允许五份旧prepare工件，共1,773,894字节：hidden、scores、axis、parent、system。各引用必须与原prepare result及seal的path/size/SHA完全相同。没有开放旧reference body、rank、proposal、candidate或修复目录。来源元数据中提及其他文件名，不构成打开该文件的许可。

加载后重新核每个H48/Q6块的SHA、1236状态轴、全部177世界、mask/teacher、父正文、系统对原角色的绑定及全部1977行。矩阵转换使用保存H的精确F64值，原有理b与提案F64 b分别保存，不以提案残差替代原行判定。

## 2. 五阶段与验收顺序

| 阶段 | 固定工作 | 放行后续条件 |
|---|---|---|
| prepare | 原profile；十项小资格；来源绑定；读取五工件；生成共享A、父、两RHS | 资格先于载荷开放；全部输出完整seal |
| gradient_original | 原b，8192步，完整轨迹，唯一终点 | 独立fresh数值进程，完整或明确numerical-incomplete |
| gradient_guarded | b+g，8192步，完整轨迹，唯一终点 | 不读取前一臂点/轨迹/结果，只共享prepare |
| exact | 原精确A/b、两终点/乘子、全行/球/保护、原与guard对偶值 | 两固定臂均记录；完整候选轴先封存 |
| actual | 共用父最多1236，再各geometry-eligible候选最多1236 | 父全Q6原字和动作复现；两候选先绑定，后前向 |

每阶段在parent完整SHA读回全部输出、取得exit0与完整双日志后，才向下一阶段发唯一stdin release。五个child在parent降低自身CPU hard limit前创建；尚未release的进程只等控制行，不加载数值模块或科学输入。每child绑定parent-death SIGKILL；清理仅处理本次创建且仍存活的自有进程组，不扫全机或删除旧事件。

资格同一事件内仅一次：四个已写定解析投影小例各256步；再核零编辑、受保护signed-zero、原球、guard、载荷白名单与真实入口拒绝错误轴，共十项。1024个tiny梯度与真实两臂16384个梯度分列。tests、tiny ledger、进入/返回标记与外层共享；中途失败保留已有成本。`propose`返回标志紧跟函数返回设置，早于trace.close；close失败不会抹去已返回的优化器调用。

## 3. 终点、精确审计与实际前向

每臂只序列化8192步后λ对应的β=β₀+Aᵀλ；1977个λ是优化器状态，不进入部署模型。保存完整196正文和终末λ原字。无径向缩回、active精修或额外候选。

精确审计对两臂分别计算全部原行、guard行、球、保护字和对偶值。原dual `λᵀb−β₀ᵀAᵀλ−||Aᵀλ||²/2` 与guard dual `D+gΣλ` 分开。只有相应primal feasible、λ≥0、原字几何通过时，才把差值称为该子问题最优性差距上界；否则只是保存目标/对偶/残差。若可行点出现精确负gap，先写盘见证再失败。

实际阶段沿原合同：finite/147字/原球通过才可前向，原理想行是否通过另列；不把内向充分约束当所有实际F64参数的必要刻画。两臂终点先完整封存，再在一个新数值进程中先复现共同父1236行的原Q6/动作；父不匹配则零候选调用。随后按固定顺序检查所有eligible臂，不因前一臂结果选择另一臂。

原AST保留48项`@`、独立bias、clip/sigmoid和first-legal `>`；只替换已保存内层H。最多3708次缓存head，没有encoder、BFS、LP、DP、PMF生成、Torch/GPU或全网BP。每臂核固定Q0..3原字和全部教师正支持动作；只有完整动作等价且固定OwnTableLaw/初始状态/mask/费用/终止/支付不变，才可引用既存教师PMF。

有限步数失败不能证明梯度方法普遍失败；成功也不是NDU最优、泛化或生产准入。177世界均已曝光。既有直接方法及精修成本保留，不声称等CPU比较。

## 4. 资源与计数口径

| 进程 | CPU soft/hard秒 | 单阶段wall秒 | 写前总量 | 科研读取预扣 |
|---|---:|---:|---:|---:|
| prepare | 10/11 | 25 | 4MiB | 5MiB |
| gradient_original | 30/31 | 50 | 8MiB | 2MiB |
| gradient_guarded | 30/31 | 50 | 8MiB | 2MiB |
| exact | 20/21 | 35 | 4MiB | 4MiB |
| actual | 25/26 | 45 | 4MiB | 3MiB |
| parent | 4/5 | 全部170 | control≤3MiB，含日志分区≤4MiB | 输出读回另≤64MiB |

单CPU、nice15；每进程AS768MiB，整个H cgroup MemoryMax960MiB。五阶段科研读取分区16MiB；parent完整输出读回64MiB另列。四个数值进程各自前后profile的运行库哈希预扣≤256MiB，不并入科研输入16MiB；动态导入本身的库I/O不冒充已由该哈希计数覆盖。exact阶段纯stdlib。

CPU soft总和119秒是完成验收门；各进程hard之和125秒是分区上界，不是实时聚合CPU计数器。parent在prefork期间hard31，但soft4默认致命；五child建立后降hard5。全程parent alarm170秒，外层GNU timeout180秒再5秒kill grace，H190秒。wall总帽比各阶段wall之和更紧；任何预算触发保留失败，不能换key补执行。

32MiB输出按4+8+8+4+4+4分区；每child留512KiB终末余量、单文件8MiB，双日志合计64KiB。每条梯度轨迹≤512B、每臂≤4MiB，8192条全部保留。parent控制写入≤3MiB加五份日志≤320KiB，预留在4MiB分区内；终末再核整个real_once目录≤32MiB。最多512路径，不从失败中删减证据。

真实两臂共16384梯度、32,391,168行访问；各臂A与Aᵀ各8193次（含终末一次），两臂系数乘积计数3,174,721,956，轨迹范数点积另计802,816项。tiny资格成本独立。记录started/returned/validated，不能把发起的矩阵运算都算已完成。

确切Fraction守卫方法上限按阶段250000/1000/1000/1500000/100000分区；这不是每个Python比较计数。每值16384bit、预操作32770bit。子进程ru_maxrss是该子峰值；parent的reaped CPU是累加量，不把RSS解释为全树同时峰值。

## 5. 审阅、冻结与交付

REAL_PROTOCOL_DRAFT.json与H_REQUEST_DRAFT.json当前只是可审提案，authorization=false。运行源20件、七份原执行元数据+原profile、输入索引逐字固定。ROOT及同行完成审核后，仅按明确授权冻结身份/状态与审阅记录；stage须全SHA读回。任何UNKNOWN只读原身份，不换key重派。

当前preparation receipt只记录36,226字节旧执行元数据及源文本；真实五payload仅保存引用，零读取。最终交付需原H durable exit0、完整stdout/stderr、parent+每阶段seal、全部原字输出与终末资源共同成立；仅complete或proposal有限不够。公开源/方法/汇总，H、参数、H48、完整轨迹和状态级内容留私有归档。
