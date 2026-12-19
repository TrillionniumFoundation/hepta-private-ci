# 有限 public-history quality-floor oracle 独立静审
结论：PASS_STATIC_PREPARED_SCOPE_ONLY。固定源码和正常请求在本范围没有发现静态阻断；无候选执行、AST、H、模型或 ref 修改。
## 固定全文范围
- core `35475f747f53b325c85425244e430ba74952095a`：370 行、17,285 B、SHA256 `dfdc7f019a57442a589389b03b7c6194b252cb27d5329999134f2f258cb06cb2`，全文读取。
- 最终 wrapper `4458418206594461094eb13905c97971161d3a7d`：321 行、91,430 B、SHA256 `e614e3f73e5cd057c2a6069a6cfafc9cb63385234f61e800fc79fc811115b661`，全文读取；旧 c502 wrapper 不获本次替代执行身份。
- 原 interval `e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40`：242 行、8,862 B，完整嵌入原字已核；两模块全文、fixtures 39,957 B、expectations 3,823 B 均独立 SHA/Git 核。
- 合同 `38de3d23de8048cf455be331acc6a5f9b739382f` 105 行、PLAN `3db513b57dda897dd20245a94d31be0b2f191536`、CREATE `dd8268a9069afb6ea577ea28744eb569252314a5` 与四个正常请求全文核对。
- 正常 PLAN/EXECUTE/INSPECT/COLLECT 分别 `4fbca11cb7c251a583b2fea0d7238bade8d2bdbc` / `88d27b84d259fca3a5b5374d6b6019558f9bf367` / `f3964765594a2fd5463ddc02e60b2884b6263c94` / `0bd5cb5947ceb5bd40a435d25f2761af54675904`。来源总包 `82c4f0fca244950e0d083ddf4f29b2beaa5c0a01`。
## 数学与接口
1. 输入是有限完整 latent forest；root/chance 权重严格正且和为一，合法动作的全部分支必须存在，拒绝循环、共享 latent node 和不可达节点。这里没有从节点散列推断公开状态相同。
2. actor key 是初始公开字节及完整 action/observation 历史。相同公开历史的不同 latent 节点必须共用一个计数向量，并核相同合法菜单、剩余步数及完成状态；私有节点身份不进入策略 key。
3. 每个非空合法菜单严格枚举正整数计数、总数 16、非法动作计数 0；随后枚举所有公开历史的联合策略表，没有按 hidden root 分别优化或使用 pruning。
4. 同一 joint law 同时积分四个 exact quality、失败质量和 shifted partition。floor 是该输入的固定初态/总体混合约束；不在每个后继历史重新要求初始 floor。
5. 正概率 horizon/budget failure 保留且净 reward 为 −1；不删叶后归一、不再扣第二次费用。所有 reward 位于 [−1,1]，所以 Z=E exp[−(1+R)] 位于 [exp(−2),1]。
6. 完全遍历才能返回 infeasible_exact。截断返回 unknown，可保已经完整核过的 feasible witness；不能把没有找到见证解释为不可行。
7. 有可行策略时，min lower 与 min upper 确实包住最小 partition；按最小 upper 选择的 witness 不被宣称精确唯一 argmin。CE=−1−log Z 的端点方向正确。
8. 未完成枚举使用通用正下界 1/16：exp(−2)>1/9>1/16。该界不依赖未来未枚举策略，不以已见策略的最小 lower 代替全域下界。
9. interval 的 directed bounds 与 wrapper 独立 32/33 次 exact Taylor 检验分开。u=0,1,2 时奇数阶下界、偶数阶上界由 Lagrange 余项符号成立，不要求从首项起单调。
## 九例手工解析（未运行枚举器）
| 例 | 总策略 | 可行 | 手算关键式 |
| --- | ---: | ---: | --- |
| interior_floor | 15 | 8 | n∈1..15，(16−n)/16≥1/2 iff n≤8；最优 n=8，Z=(e⁻¹+e⁻²)/2。 |
| positive_counts_make_floor_one_infeasible | 15 | 0 | floor=1 需要 n=0，违反所有合法动作正计数。 |
| hidden_aliases_share_one_policy | 15 | 0 | 两隐状态同一 n，平均质量恒 1/2<3/4。 |
| observed_separation_allows_distinct_policies | 225 | 28 | 质量=1/2+(n−m)/32，要求 n−m≥8；1+…+7=28；最优 (15,1)，质量15/16。 |
| population_floor_is_not_every_initial_floor | 225 | 225 | 两可观测初态质量恒0/1，等权总体为1/2；不能加每初态 floor。 |
| fixed_low_initial_is_infeasible | 15 | 0 | 固定低质量初态所有叶质量0，不达1/2。 |
| observable_quality_promises_do_not_reset_floor | 225 | 225 | 初始动作被迫计数16，再等权 L/R，各15菜单；总体1/2，不向 L 复制初始 floor。 |
| failure_probability_and_net_payoff_remain | 1 | 1 | 完成/失败各1/2，四质量均1/2，失败质量1/2，Z=(1+e⁻²)/2。 |
| all_five_legal_count_menus | 1365 | 1365 | C(15,4)=1365；所有叶 quality1/reward0，Z=e⁻¹。 |
总策略 15+15+15+225+225+15+225+1+1365=2101。两强制 unknown 和十二 domain rejection 逐源码检查；其运行结果仍为空。
## 有界资源与完整原件
- 输入≤4 MiB、root≤16、nodes≤1024、公开 groups≤128、chance fanout≤16、horizon≤2；输入分数128 bits、保留分数4096 bits、策略4096、工作2,000,000 上限均明确。
- 工作计数与协作截止不是 WCET 证明；有限 native/整数操作仍可能跨过下一检查点。wrapper 的45秒是从同 START 计算的共享窗，Taylor、checks、rejection 都接同一预算，没有重置各例时钟。
- 原 Colab wrapper 严格 Linux CPython 3.13.18；AS256 MiB、CPU55/56、FSIZE1 MiB、NOFILE32、CORE0，55秒 alarm。最终 publication 入口要求 START+58 内；fsync 本身不保证58秒前完成，仍需正常外层60秒。
- 只创建独占新 out；每次 xb 写前把字节计入累计，≤16项/1 MiB；普通文件≤65,536 B、两 final≤16,384 B，各自预留合32,768 B。成功预期14文件，manifest 明确不包含自身。
- 保存的 SHA/bytes 来自写入原字，不是独立磁盘回读。部分写入/出版错误、硬 kill 可能缺 final metadata；receipt 自报 passed 不能替代正常终态及完整原件核验。
- 正常管理请求为 rog 上已知 hepta-compute 入口；90/600/90/300秒是管理等待，不替代科学60秒。collect 1,114,112 B 是1 MiB科学产物加64 KiB运输余量。
- CREATE 四支持字段逐一核；完整 canonical base64 解码等 wrapper 原字；正常 PLAN 的14目标与源码 success 文件名相符。
## 复核记录与结论边界
52项独立纯文本/JSON/字节检查全真；另有上述九例手推。检查程序未 import/exec/AST 任何候选，也未调用候选 solve、interval 或科学评分。
本结论只覆盖已声明的有限输入域与这套解析验证，不认证输入 provenance、自然数据质量、shared neural-network 最优性、部署权限或真实训练树可准入。
Colab 未执行、现有别任务 runtime 与 Kaggle HTTP_ERROR 观察均不变；桌面3.12.3适配须使用独立源码/新路径/正常请求，不能把原 Colab profile 当已满足。
