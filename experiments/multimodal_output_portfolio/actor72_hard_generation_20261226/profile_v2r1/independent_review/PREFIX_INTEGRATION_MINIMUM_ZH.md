# Selected-prefix 与 actor72 G/C 的最小有效接入

## 当前可复用接口及数据边界

独立 prefix 候选位于 `repo_audit_generation_control_gap_v1/source/prefix_output_control.py`，SHA256 `18d75cee29bdf9ae6af0c3d1163c8dd60c5452314322d95a3932acd10ff9d5d2`。候选未运行。其实际输入是同 actor24 Owner、N1 embedding/ObservedPacket、FrozenInnovationKernel、明确 uniform tuples 和 source MF；不接受 path、Tree、目标或 score。它逐次选择当前动作与创新分支，只执行所选16tick边；非终止不算四头，真正终止才由实际终端 state→learned readout→原 composed/head→四模态 hard compose。

actor72 的 G 则是 N2 全部21路径的硬缓存生产者，C 只重新求 actor 与外部 CE。两条路线应共用同一冻结 actor24/core/参数合同，不能另造第三个 hard-cache producer。G/C 的输入是旧银行8、9；GenV3 新视频16行是另一组已暴露开发输入。没有新输入或新目标的授权事实，不得把两者合称新留出。

当前 prefix 可提前做源码接线和验收设计，但 G 实际硬缓存尚未成功，不能填写其实际 owner/Tree/M/normal/ZIP pin。未来绑定要来自实际完成 G，不能按代码重新初始化一个看似相同的 owner 再称为原字恢复。

## 必须保留的 N1/N2 与 law 区别

不能把 G 的 N2 某行直接作为 prefix N1 的逐字运行参考。NumPy/BLAS 的 batch形状可能改变舍入，进而影响 actor阈值或整数硬输出。最小的精确等价验收必须把相同一行原输入送进**独立同 N1 reference forward**，比较同形状、同运算次序的 state/feature/head/bytes。

G/C 保存的是原 logπ 和 event-log 图；prefix 的运行采样规则明确使用 F64 fsum 归一化 CDF、左闭右开桶、相等落右桶、最后正桶收尾。即使二者理想实数概率一致，也不能把 raw log-law、保存π词和 CDF运行law称为机器字级同一分布。验证应保存每个实际 raw π、归一化质量、CDF、uniform、chosen index与使用计数。

## 建议的最小有限验收，不自动扩大为全路径资格

以下仅是未来需另行冻结/授权的源级协议建议，本次没有生成测试输入、调用模型或新增资格。

1. 固定旧 N2 中一行（事前指定 bank8），恢复同一实际 owner/kernel，运行一个同N1完整动态参考图和一个同N1独立静态参考。所有参考计算和硬输出全计费、保全；先不开放任何目标。
2. 事前固定三个结构案例：根 Emit；A−后 Emit；B+、A−后 depth2强制Emit。这里的历史只用于资格夹具规定覆盖范围，不作为 prefix API 输入。由已保存参考的实际 CDF中点产生并封存 uniform tuples，随后只能把uniform传给真实controller。任何中点不能表示、归一化失败或桶不匹配直接失败，不换路径找成功案例。
3. 每案核 used_uniforms 恰等于预封存长度、实际 visits/history、每一步 state四数组/段输入/完整16tick、boundary与learned mass feature、有效actor词、event概率词及终端四头/硬bytes与同N1参考对应项相同。深度2强制Emit明确省actor；不能用参考的强制actor调用数冒充prefix真实成本。
4. 核 prefix 源在开始前没有构造21树或调用 G缓存挑结果；仅验证器可以持有已付费参考图。模型执行参数没有目标、score、隐藏path ID或参考叶输出。目标保持关闭，验收只比较真正生成的输出。
5. 声明结论仅覆盖上述三条实际轨迹的接线等价、0/1/2深度停止和相关边。它不是所有21路径、全部合法owner、所有float边界或完整连续采样分布的证明。若以后要求全路径资格，应另冻范围，不能在这次结果后悄悄扩张。

该最小方案共用一次同N1完整参考，不重造 N2 hard目标生产者。它不会凭空赋予新全树缓存FD资格，也不会证明 continuation 有正质量价值。参数导数资格与路径执行等价是不同的问题。

## 接入成功后的有用性比较

同一固定输入、owner和target law下，先比较实际 terminal hard质量与完整费用，不以state变化、readout rank增加或actor参数非零代替效用。保留以下对象：

- 同 owner static：独立原根生成，费用匹配新 profile。
- 真 state-prefix：终端输出依赖实际 continuation 终端state；记录真实计算量及单路径声明费用。
- 同信息 Direct：若存在可直接产生相同决策、同 hard payload/law 的便宜实现，应作为强对照。省掉无贡献16tick的路线不能被排除。
- 固定 repair 和收费可观察 selector：如果 selector 每行都选 repair且输出相同，多出的正router费就是严格劣势，保留负结果。

新actor72只控制 E/A/B；A/B是两种物理driver方向，并不自动代表文本、图像、音频、视频之间的四模态资源分配。当前终端仍发射四个head。要做模态portfolio，需要另明确动作、资源价格、联合效用及跨模态一致性，不能给旧动作改名后就声称完成。

同law逐点支配的条件是：共同context质量与条件law、同硬输出或被比较净值有逐点不等式、同η及相同费用解释。若 X_fixed=X_router+P 每个有正质量的点都成立，则任何固定正有限共同质量下 CE_fixed=CE_router+P；概率精确归一不是这一同mass平移性质的必要条件。不同CDF归一化规则或不同law时必须先处理mass差，不能直接套平移式。

## 不把受控变换当新泛化

`repo_audit_generation_control_gap_v1` 已预列有修复需求、无需求及成本异质性的受控变换。该候选使用已暴露开发context并主动规定目标变换，不能称新IID holdout，不得按结果挑删负样本。改变 observed 视频后必须重新生成对应embedding，旧embedding不能继续冒称同输入。额外价格必须是明确的公开可见输入；当前actor没有独立价格槽，不得用隐藏context编号或target选择行动。

在新控制协议、完整前向与强Direct对照冻结前，不执行上述变换、编码、目标读取或评分。
