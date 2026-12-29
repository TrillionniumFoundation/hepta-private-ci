# Dense完整初值接native C0：最小源更改定位

这是只读源码定位与下一实现合同；本包没有实施连接，没有运行Dense、native或目标。原Dense V4只通过9 dynamic+1 static、2 VJP、4 FD的固定线性critic。旧work拒绝和已发布425/427/439文件均不改。

## 1. 实际可复用源

Dense根为：

/workspace/scratch/29c21622cfa1/runtime_hia_dense_group_v4/dense_profile_v4/frozen_source/

发布commit为70d061b24a41567eb1bb2c2b94b40e8885810463；SOURCE_MANIFEST SHA为fedcd604913fc049c46798d27f309a798cb1a8aaab8da5a1dd1e02a423c4293e。

| 模块 | 实际身份 | 直接复用范围 |
|---|---|---|
| initial_field.py | 10,387 B / f6f1c3cd47ef3e2ebb41c26ea74afd169ebd858a4f57e2bb525b54bbe53b7968 | Owner、Tape、forward、pullback、work；5初值块 |
| initial_field_core.py | 19,243 B / 56d2981a7b0e4e01995645bb8ae673bce4c2c16b77a133727c4e5137304effad | 独立Owner/Tree、21节点、真实输入/状态/trace身份 |
| initial_field_adjoint.py | 4,758 B / ea9c35df90785184f93650e187160e932b1c92ccb120c4548b16b35079c318bd | proposal_pullback完整四组外部cotangent入口、唯一根initial条 |
| ift_parameters.py | 5,474 B / 431c0985644952719ecb4cc48cf6fa6f42fad3d25019db4833fc2f35f83de835 | NAMES/SHAPES/admit_words/owner/flatten_gradient；22块2,056,135词 |

427共同参考来源：

/workspace/scratch/29c21622cfa1/root_published_walsh_context/STAGE_427_SOURCE.json

其中research/natural400_objective_walsh_native.py为24,327 B / 9190d807fbf31d48a98150d7cef11ff684f954d4beacd8ec917e30b0b844cea5；vendor_c0/research/native_weighted_adapter.py为11,039 B / 8915865b13d071c65e08ba0b0fd895ef4b2593bb0fed2538508496cf50edb8f6。

## 2. 不能只改import的实际缺口

427 objective导入natural400_walsh_core，_evaluate中还有下列依赖：

- 检查旧CAP/INIT_UNITS/EMIT_UNITS/REFINE_UNITS/ETA；
- 读取tree.qualification_initial_fee；
- 调用core.reference_path_units；
- 根据旧6/7、9、18及terminal.fees组合row_fixed和path账；
- external_moments已包含旧完整path费，另只减qualification_initial_fee；
- metrics和identity保存上述成本语义。

Dense Tree没有qualification_initial_fee，Dense core没有reference_path_units；其work明确拒绝未标定tariff。因此“替换import后已能评价相同NDU/CE”是错误结论。必须先有新的费用/资源合同，不能给Tree临时塞0字段或借用旧15/16/34/52来绕过拒绝。

## 3. 最小新增范围

### 3.1 一个独立的费用/预算输入对象

建议单独定义DenseCostBudgetTape，绑定tree.identity、owner/source、节点path、时钟与下列原字：

- row入口费，包括已声明的初始化/编码/复制成本，且仅根扣一次；
- 每节点Emit费与每继续动作的当前可见标量费；
- full-path外部moment的明确收费范围；
- 资源预算、实际工作/预留/后继余额；规范价格lambda_work与实际时间测量分列。

它不改变已资格Dense Tree/Owner。固定参考数值接线可以先用明确规范费用；它不代表部署tariff标定，旧B不能自动迁移。当前费若依赖未观察后继，必须拆入对应child而不是均值后放在cubic外。

### 3.2 一个显式新objective模块

以427 objective为对照，新建natural400_objective_dense_native.py：

1. core导入改为initial_field_core，明确验证其真实Tree/Owner/profile；不伪造Walsh类型。
2. _binding/Objective/_identity追加独立费用/预算对象身份，防止同一树换成本后复用旧目标。
3. _evaluate以明确contract读取费用，替代旧硬编码及qualification_initial_fee/reference_path_units依赖。原反解、节点CE、context CE、固定rho/kappa/A映射和当前费外扣时点不变。
4. 保留NativeWeightedAdapter的同一个qvi模块身份、raw质量、increment单位、秩、分解/残差和完整返回准入，不改409/414数值算法或重新构造ConditionalMoments。
5. 先仅开放evaluate_independent_inputs的明确连续G/M接线范围。原evaluate_actual/evaluate_proposal的拒绝继续保留，直到新的hard生成/目标law/费用合同另被审定。
6. external_moments必须明示“未收费条件moment”还是“已含指定全路径费”。只选一个固定ABI，按它处理根费；不能把旧已收费M再次收费，也不能将旧M当新Dense硬质量。
7. cotangents仍只沿recursive_ndu的native路径；外部CE支路不因接入native而自动成为已支持的native梯度。

全新费用可能改变共同值域映回条件。须重新检查whole-box单调、正raw质量、rank与费用后的不变区间；原I与L只在其实际前提下复用。不要因为psi代码相同就假设新状态树满足全部旧比较门。

### 3.3 Dense adjoint本身可保持数学原字

initial_field_adjoint.proposal_pullback已有完整入口：

head_bars、actor_logit_bars、signal_probability_bars、state_bars。

由新objective.cotangents提供四图后直接调用它即可。其现有顺序为：

- 每node的head/actor/kernel bar先进入feature/state与共享encoded bar；
- 20条边逆深度执行物理pullback，完整四数组carry回父；
- 根initial.pullback恰一次；
- body/adapter与5个initial_weights合并；
- input.pullback恰一次，输入为共享xbar加initial encoded条；
- 直接embedding/missing条最后各相加一次。

C0的state_bars不得另走一次初值反传，也不能在objective外再加一次已进入carry的边界梯度。22块flatten使用ift_parameters.flatten_gradient，不能沿用Walsh的20块/gain-bias-mix布局。无需重跑旧Dense线性资格来替代新目标资格。

还有一个实际接线点：objective在独立叶fixture范围默认返回零head_bars；这不能被误读为完整生成参数的NDU梯度。427的walsh_tree_study.run在native.recursive_cotangents之后，显式调用walsh_tree_math.attach_leaf_bars，再交给物理adjoint。Dense连续目标资格若覆盖所有22块，应同样保留冻结连续叶扩展及其一次链式条：terminal_quality_bars乘扩展系数并注入head_bars一次；若M也随头变化，再单独加入terminal_external_moment_bars对应条。真实hard codec不因此可微，连续扩展通过仍不是硬质量改善。

该符号由research/integration_math.py重导出，原定义10,538 B / f6cd261e4724195ff31af78890e681a0e2b11ddc5ee3482270d491124fd3294d。它固定paths()的21节点和reshape中的N=2；可原字复用于相同动态N2范围。若新合同包括static或其他batch，必须显式按实际tree.paths/n重写并另审，不能假装原helper已经泛化。

## 4. 两个资源账不能混为一个

目前Dense core.forward是完整21节点/20边的离线展开，ledger在forward时真实累计这些工作。它不是只走一条路径的在线budget consumer。

接线资格必须完整报告这次离线计算的实际工作。控制问题中的逐路径b与规范路径费用是另外一份声明；不能只按期望执行深度收费，就声称真实资格只计算了该路径。若以后实现部署时按b准入的在线控制，应在实际选动作后、开始edge/head计算前检查reserve；本映射没有实现那个运行consumer。

strong static和Direct必须同信息、同总资源定义和同风险/费用范围，支付各自初始化、读出与生成；旧checkpoint或B仅作为已绑定不同合同的历史事实。线性critic或新连续NDU方向资格都不推出硬质量提高。

## 5. 下一实现明确不需要的改动

不新增RunStart/调度器，不放开DENY_ALL，不改native Σ/B/JVP/VJP，不改旧25/10测试，不重新抽样N2，不读取eval，不调整原hard输出或targets，不绕过旧work拒绝。尚未实现的新objective与成本对象必须另行源审/发布后，才可能进行新的有界接线资格。
