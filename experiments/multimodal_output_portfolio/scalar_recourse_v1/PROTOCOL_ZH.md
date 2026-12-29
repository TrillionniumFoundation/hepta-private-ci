# 标量直接控制器的独立数值资格（SOURCE_ONLY）

## 目标和固定来源

本入口只资格化新的 stdlib `scalar_control.py`，不运行训练、Torch、神经 forward/backward、自然数据或媒体 codec。旧目标保持为 main `31d260c8bfb49391f11be8cf73d928e331c7e391` 的同质四过程、两日期、完整七维创新、非 entropic driver 的连续份额问题。

旧 `finite_control.py`（11199 B / `640a638a72815344d269f831420de1b4478f845ce7db7c0d6d4269e7b4c25261`）与 `policy_residual.py`（8008 B / `7d9d13a68ce5cc53572066d752fd32c399b3987ad4450f4219ee3e44629ba140`）均从该确切提交 GET，并连完整原响应保存。部署时只改变外层私有包名为 `qualified_31d`，文件正文与两个原 `__init__.py` 不改。旧 `qualify.py` 和 `assess.py` 仅作算法出处保留，不调用其历史入口，不重跑旧随机菜单或 K12/K24 网格。

Root 已采用最终 `scalar_control.py`：11850 B / `1275ec18a835694e23a1108ae8acc595fad50be01bc327fb7f4b4f0ce3884d34`，按原字进入 SOURCE_FREEZE；草稿目录里的 `lineage/CANDIDATE_BEFORE_*` 不作为运行代码。资格程序不改 solver 的公式、准入域、40 次二分或默认 H 根容差 `4e-14`。`reduced` 未传外来 threshold，它从同一 Profile 构造并校验 alpha/price 绑定。

## 80 个固定 case

1. **12 个 generic scalar helper case。** 原 8 例的 alpha 固定为 1/8 和 51/80；各自价格为 M(0) 乘以 0、1−2^-20、1、1+2^-20，原顺序不变。另加 4 例：alpha=2^-40、2^-600，各自 price/M(0)=.5、1−2^-20，专门覆盖 exp(-alpha) 舍入到 1 与 A² 下溢。独立 Brent 使用 A=-expm1(-alpha)、g=-expm1(-alpha*s)/A、M=2(1-g)(alpha/A)exp(-alpha*s)，不沿旧 A² 除法。等于/超过 M(0) 及极小 alpha 分支均只属于通用标量 helper，不传入原 Profile，也不放宽其 B≤2、service_cost≤1。原 Profile 实际 d/M(0)<40/51。
2. **3 个活动集合/接缝 case。** 默认 profile 的内部目标→余额接缝；B=2、service_cost=1 的内部目标→不服务接缝；B=2、价格预先定义为独立 M(1/4) 的端点接缝。两侧距离固定为 2^-22。每个点的价值与完整 20 坐标梯度链同时比较；只把这些差分当有限 F64 连续性观察。u=1/4 使用左导数；s_d>1/4 时检查 v'=-4。没有要求不可达的右端最优 case。
3. **62 个完整 Profile case。** 原协议 24 个训练配置＋36 个已公开开发配置＋1 个 known regression，另加 B=2/delta=.35/service_cost=1 的合法高价边界。它们沿用 dt=.5、rho=.4、curvature=.15、risk=.3、complete innovation。旧 heldout 已公开，本轮不能重新叫新持出。
4. **3 个小网格 case。** 只在 known regression 上调用原 DP 的 K=1、2、4，记录全部 root_values、选择和原诊断；独立重算返回整数策略的原价值。网格最优是相应离散可行子集的值，在实数理论中低于连续最优；F64 结果只作有容差的数值下界对照，绝不当作连续真值。

## 独立交叉路径

每个完整 Profile 仅调用新候选 solve 一次。返回完整 (5,4) 的20个动作份额，不仅比较(u,v)。所有 late 行都是观察目标 J 后的新增份额；预算是每个 j 的 sum(x)+sum(y_j)≤1。

独立 value oracle 使用四个 deadline、四个 continuation 的原 terminal、原费用、一般八事件概率和完整方差，再用 SciPy Brent 解五个 H 根。它不调用候选 threshold/reduced/implicit_root，不使用候选 Newton 步或对称化。其通用目标公式来自原冻结 `qualify.py` 的 `independent_value`，新增封装只提供有限次数、首错和诊断。候选自己的 quadratic residual 不是唯一 reference。

原 PolicyBatch 在同一个候选完整策略上报告 value、20维 gradient、Z、Gamma 及原 exact-aggregation 根预算。Gamma 另外穷举4个纯 early 顶点与5^4个 late-product 顶点求 support；不复刻原 support 的简短 max 公式。后者覆盖完整策略多面体：任意0<sum(x)<1点可分解为一个纯 early 单纯形点和按剩余额缩放的 late-product 点的凸组合。

每个配置还在同一个预声明、所有坐标为正且有预算余量的非对称策略上，对20坐标做±2e-6中心差分，独立 value oracle每侧各一次。两侧必须仍可行。保存每个原 plus/minus 值、原 PolicyBatch 梯度和差分向量；有限差分只是数值核对，不是全域舍入误差证书。

SLSQP 独立优化全部20坐标。每个配置始终使用两个固定非对称可行起点，各 maxiter=100、ftol=1e-13、最多384次objective调用；不是第一次失败后再挑一个起点。objective与analytic gradient来自原未改的 PolicyBatch。明确允许优化器试探不可行点的光滑延拓，但最终策略必须通过原约束；不 clip、不投影或悄悄修正返回策略。记录所有函数值/输入摘要、每次迭代完整策略、终止原因与最终完整梯度/价值/独立Brent重算。旧20维梯度自身另由中心差分交叉核对。

## 预声明接受口径

所有阈值在 config.py 固定：价值3e-12；20维差分梯度4e-8；独立Gamma与原Gamma差3e-11；候选完整Gamma≤3e-9；late share差3e-11；完整梯度链3e-10；有限接缝变化2e-4；SLSQP价值差3e-8、Gamma绝对值8e-6；最终约束3e-10；网格顺序4e-11。不根据结果改这些数值。

同时保留新控制器的 actual trace、实际二分更新数、根残差、observed bracket以及 formal_derivative_enclosure=false / formal_bracket_guarantee=false。上游 PolicyBatch 的根预算只覆盖其已声明 exact-aggregation 贡献，不会使整个 F64 求解器自动变成经过舍入认证的区间算法。

失败的数值检查不删除、不重新抽样、不筛选配置；继续消费其余预声明 case，最终 all_passed=false。异常、超时、资源帽或未知行为立即停止后继 case，保存已完成文件和 current_case / active_optimizer / last_Brent 前缀；不重放候选或参考。Evidence.error 在登记首因后 clean 保存 error.diagnostics，保留失败 solve 的真实计数、已完成 trace 和观测 bracket；后继清理错误单列。没有返回的字段不补造，完整返回候选的累计统计与异常 diagnostics 分开。

每个 candidate.solve 和每个固定 SLSQP minimize 调用均在 try/finally 内记录 monotonic_ns 单次 wall。失败也保留已观察时间；它们不参与通过判定，不把冷启动、共享资源或不同算法工作量包装成硬件基准。

## 运行和输出

未来一次入口为 `python -B -s -m scalar_qualification.run --source-freeze-sha256 <冻结SHA> --output-dir <新的独占目录>`。除输出位置与冻结身份外无科学调参参数。必须先冻结最终候选代码、全部源和实际执行环境，然后由 Root 唯一启动。

所有运行源/输入在入口前后逐字核 pin 和真实 metadata；核 imported candidate/两原模块的实际路径。只设置四个明确数值线程变量为1，记录已加载 NumPy/SciPy/Python版本与有关实现文件身份；不安装或修改依赖。若运行环境缺少 NumPy/SciPy或不满足原函数签名，保留失败，不换库或静默 fallback。

成功科学目录有83份文件：PLAN、80case JSON、TRACE.jsonl、QUALIFICATION。全部 create-only；异常保留完整已有前缀和首因，清理错误单列。最终报告写入前计数边界显式记录，stdout另给最终报告完整 pin/size，避免自引用伪计数。

单源云程序嵌入全部冻结运行源、协议、资源表、原菜单和 SOURCE_FREEZE，总程序≤262144 B。它只在独占新目录部署并核原字，再以同一解释器 `-B -s` 启动一次 fresh child。父程序不 import candidate/reference。480秒为从云程序起点计的观察截止；child 尚活时先记录 CHILD_UNFINISHED，继续监督到真实终态或平台600秒硬帽，不手动 kill、不退出遗留进程、不重派。child 已终止后按原固定 allowlist 打包全部成功或失败前缀，570秒为归档收口线，余下时间留给摘要及平台退出。平台硬终止前若未能完成ZIP，明确没有完整归档资格。

对外只声明3件：`ndu_scalar_qualification_r339_v1/artifacts/QUALIFICATION_COMPLETE.zip`、同目录 `MANIFEST.json` 和 `RESULT.json`。ZIP含全部实际科学输出、child双流、父审计与SOURCE_FREEZE；每件保完整size/SHA，另存ZIP entry的CRC、压缩size、原size和整ZIP身份，逐件回读核对。失败记录不会因 all_passed=false 被筛除。最多3件低于平台32件声明帽，三件合计≤32 MiB；平台1 GiB是工作文件帽，不是已测RAM。

此包不猜测 hepta-compute 的CLI路径/argv，不探测、分配或接管任何已有runtime，也不提供新的H请求。父调度器另计 allocation/upload、execute600、collect 和收口时间；这些不从科学观察线挪用，也不隐含已经授权执行。
