# NDU-only 共享投影单步对照：执行前固定登记 V1

## 1. 研究目标与独立性

本新 profile 服务于固定外部偏好与原费用下提高当前完整 NDU 标量 J 的目标。四项外部质量 H_T、H_I、H_A、H_V 是完整报告的结果；它们逐项不降不是本臂的接受条件。equal-five 与 J-priority 原四质量下限臂保持全部原字、原费用、原步长和原验收。质量下限是否必要由用户的规范目标决定；J 上升而某 H 下降本身不否定 NDU 框架。

本登记发生在此臂任何 W trial 之前。只使用既有已曝光的开发输入 02/03；不是新 holdout，也不把两行结果称泛化。当前新的 V5 F 成功是根线程报告的前置事实，本登记不代替其完整 normal、来源与字节准入。

## 2. 输入与唯一提案

固定同一次 N2、同一个共享投影矩阵 W 的五列条件伴随来源和归属。原 same_point 源 MF 58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353 不改。为复用完整已审接口和保留诊断，本臂仍消费两行乘五列的十个真实 R 及两行相加后的五个列原件；不再额外除以二。只有 J 列决定方向；H 列仅原字保全及方向诊断，不参与组合、筛选或接受。

原 F64 g_J 逐词作精确实数解释。使用原 word_direction.proxy_column 同字核：非零列取 k=ceil(log2(max_i |g_J,i|))，逐项 p_i=round_ties_even(g_J,i·2^(20-k))，零列返回全零。方向 d_i=p_i/2^20；固定共同归一因子 max(1,max|d|)=1，可按原显式 F64 归一调用保留返回。既有 J-priority 原 word_direction.py 与纯词资格作为来源，不把其资格扩大为本臂整体已执行。

只形成一次 W_trial = cast_F32(cast_F64(W_before) + (1/16)·d)，采用与原 proposal 相同的 NumPy 显式 F64 乘、加、再 F32 转换顺序。保持原偏好头、其余模型权重、费用、目标、事件定义和所有资源上限；状态依赖偏好随新实际状态按原源码计算，不能声称旧权重固定就使其系数值固定。

对实际 F32 before/trial 词，以原精确整数累加核计算五列 g_c·(W_trial−W_before)。只有 J 的原词点积严格大于零且确有词变化才进入新端点评估。H 的原词点积符号全部报告但不作门。零列、非有限词、无变化或 J 点积不正均保留完整原件并 HOLD；不追加候选、不缩步、不改 proxy 精度。

该正点积只筛选给定同点条件伴随下的线性提案；不证明变化生成器的硬 codec 目标可微，不构成完整硬 J 的上升定理，也不是实数或 IEEE 全图误差界。

## 3. 新投影、完整新图与唯一接受门

沿原可复用固定 tower 的方法，读取两份真实 F 的完整 hidden/mask/权重来源；只替换共享 W，执行八次新的投影 Linear 和八次 pool，生成新 profile 的缓存投影票据。旧 F ticket 不冒充新 F；没有额外 foundation forward，也不重置旧 live graph。

从新两行 4×768 embedding 重新运行完整原 N2 图，重新生成每行 Stop 与八个孩子，共 18 bundles、72 payload；所有实际输出先独立 seal 和完整回读，才读取三份既有已曝光终端导出并做真实四项硬评分。固定原 native、费用位置、routing raw-log J 和四项 gross normalized H 定义；不把 normalized 数字消费者 J 与 runtime raw J 混为同一标量。

唯一成功接受条件是同定义、同资源账本、同来源门下的 actual implemented J_trial > J_before；四 H 无论升降都完整报告。失败、资源超限、词不变、J 相等或下降均 HOLD，保留全部前缀和负结果。该机器标量验收不自动成为严格实数区间增益；若以后增加独立区间验收，须另立明确版本，不能追认本臂。

## 4. 固定执行界限和报告

源与完整执行外层另封新 MF/KEY/root，旧三臂不覆盖。此登记本身不含安装、模型、gradient、proxy、F32、native、target 或科学执行。

project 使用原上限：work 2400 s、close 600 s、absolute 3000 s、normal 3300 s、CPU 2700/3000 s、AS 16 GiB；trial 为 3600/900/4500/4800 s、CPU 4200/4500 s、AS 3 GiB。完整 evidence 24 GiB、raw 23 GiB、archive 25 GiB、free disk 64 GiB；所有成功实际须通过现场资源门，不能拿估计当容量准入。

报告至少包含两行与全局 J/四 H before/after、原 g_J/proxy/实际 W 词/精确点积、完整费用与各步骤成本、实际源身份与 normal、完整 output/target-release 顺序、所有失败。旧十 R 为共享已发生成本，分别披露，不伪称本臂新执行十 R 或免费获取梯度。

当前状态：PREREGISTERED_SOURCE_ONLY；模型/更新/新端点实际均 null。此后只允许为确定源码错误作独立修版并保留原件，不依据 trial 结果调整上述方向、步长、精度或验收。
