# Encoder、联合生成过程与全局 NDU：历史研究状态 V7

当前进度入口为[CURRENT_RESEARCH_STATUS_ZH.md](CURRENT_RESEARCH_STATUS_ZH.md)。本页保存 V7 截面；以下各节的协议、原失败和负项保持，V7 数字只适用于其原范围。V7 原件见[V7实际控制记录](V7_CONTROL_OBSERVATIONS.json)。

## 1. 当前判断：建模与有限控制成立，严格成本候选尚未通过

目标仍是encoder初始化联合生成状态，HeptaNeuron/HCSN管理生成、反馈、完成与停止，并在完整费用和资源约束下优化全局NDU。已发布连续NDU/BSDE/HJB条件模型及共享参数误差分析；有限全局控制和Native core六例互操作均有实际证据。

新增硬MAC实验评价了6个真实候选：根CE、平均quality和参考Armijo均通过，但平均像素误差与平均路径MAC均上升，故三个seed全部拒绝。原LP两条约束落在零边界，正研究带严格余量的方向。完整Omni仍停在provider CUDA库来源接纳，尚未到checkpoint/READY；state/action构建触既定存储门，原失败已保留和发布。详见第11节。

此前四门接受点及旧外部验证保持原适用范围，不能继承为新五门或新候选成功。共享网络的可实现性、连续模型条件、真实四模态backend与整体训练收益继续分别闭合。

## 2. 建模对象、训练链和推理边界

公共状态须包含 encoder/生成状态、已完成模态、剩余预算、已付费用与耗时、偏好、必要的公开 belief 及模型版本。隐藏原子不能直接作为可用策略信息；规划、失败、codec和STOP结算均须有实际费用责任。
物理路径律由策略 μ 与真实条件转移 p 共同决定。训练的共享 θ/φ 同时影响 encoder、状态动力学、概率、物理噪声归一化、隐式续值和费用时，导数必须保留全部路径；递归子值伴随 λ 是价值敏感性，不能替代物理概率。
原仿射 NDU 是已落地子族，一般递归聚合器 A 不能无证明换成终端 CE。CE 特例必须固定完整净回报与风险单位：折扣 β 的局部风险系数为 γ_t=γ₀β^t，随机持时逐公开 receipt 更新；固定局部 γ 通常改变全局目标。[CE合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f16e86955fd1c8f355ce3796a2f23cfd3638a774/research/ndu_completion_20261219/h3_completion_oracle_20261222/global_ce_contract) · [递归/共享桥接](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/33558a107fd0fbd635f08b1ddf91d3d85705ec8a/research/ndu_completion_20261219/recursive_shared_policy_bridge_20261222/results_v1)
推理应只执行所选合法分支；训练可使用完整树、采样或条件展开，但反事实计算和来源检查都计费。全树评估的期望路径 MAC、实际执行 MAC 与墙钟/能耗分别报告，不互相替代。

### 已完成的有限控制与共享参数资格

| 资格 | 实际结果 | 结论范围 |
|---|---|---|
| 原仿射梯度 / 直接偏好适配 | 876 / 894 项差分通过 | 固定有限模型与完整链，不是任意大模型 |
| H3公开决策树 | 612检查、2,506记录；保留8不可行根、2负最优根 | 全正支持完成门与公开政策回放 |
| 全局CE | 75案例、381检查；4,448可行+22不可行，共4,470政策行 | 固定有限 CE profile；政策库存继承旧H3 |
| 一般递归/共享桥接 | 8案例、78严格检查 | 共享策略限制、完整导数与离散化反例 |
| 共享参数单步 | 8案例、93严格检查 | 有条件的一次可行更新，不是全局最优 |

来源：[原仿射](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4334f112020b7a75944df2f65aeb9f89c867a5f3/research/ndu_completion_20261219/affine_formation_portfolio_20261222/results)、[894项](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/be9af83764a2b5ed0b7cd686dae16fc0fa14fb70/research/ndu_completion_20261219/direct_preference_conditioning_20261222/results)、[H3](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ef68fcfa54e7464e588c804d6a7dfd0f26712d0f/research/ndu_completion_20261219/h3_completion_oracle_20261222/results)、[CE](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c484ddfa2aad3b4bf428aa17573b8f58817b6943/research/ndu_completion_20261219/h3_completion_oracle_20261222/global_ce_qualification/results)、[桥接](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/33558a107fd0fbd635f08b1ddf91d3d85705ec8a/research/ndu_completion_20261219/recursive_shared_policy_bridge_20261222/results_v1)、[单步](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fab93b3e60eaafb7fd705dcebf53cc451b6258e0/research/ndu_completion_20261219/global_parameter_trust_step_20261222/results_v1)。本轮新增CE、递归/共享桥接和单步资格没有模型训练、随机采样或优化器更新。

共享策略反例中，同特征共享政策值为0，逐历史oracle为1；新非线性递归例为0对4/3。完整共享梯度545/488，漏encoder得到33/488，漏概率相关噪声归一化得到68/61。隐式一步4/3与两半步64/49不同，不能把离散步称为精确连续半群。[完整八例](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/33558a107fd0fbd635f08b1ddf91d3d85705ec8a/research/ndu_completion_20261219/recursive_shared_policy_bridge_20261222/results_v1)
对固定正定度量 G、整段可完成且 C² 的共享目标，若 Hessian 下界为 −L G、梯度误差满足 ||ĝ−g||_{G⁻¹}≤ε，则
\[
J(w+s)-J(w)\ge \hat g^\top s-\varepsilon\lVert s\rVert_G-\tfrac L2\lVert s\rVert_G^2.
\]
这是实际共享参数空间内的局部一步充分门。严格正下界才支持严格改善；冻结线性 logit actor 子族已取得解析 L；包含共享encoder／状态的条件曲率与critic残差递推已补充，见§7.5；实际网络上的L、ε及整段完成域仍须建立，第十六节历史推导范围保持。critic 的值误差小不能替代导数误差；过大步长、漏encoder、漏噪声项及付不起STOP的反例均保留。[推导/冻结源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7c43fba455eed82aef89ec0ace618a7420909800/research/ndu_completion_20261219/global_parameter_trust_step_20261222) · [全部正负例](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fab93b3e60eaafb7fd705dcebf53cc451b6258e0/research/ndu_completion_20261219/global_parameter_trust_step_20261222/results_v1)

## 3. 已有训练负结果不被新资格覆盖

六fit direct−blind 的内部J平均 −5.049196257396934e−8，三个初始化均负；固定外部G变化约 +2.20e−11，扣同费回报平均 −5.16845e−8。新偏好参数确实更新，但没有形成有意义的任务收益结论。[六fit原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5aebe1007d16f4c2f9273525c77e5c678f1c8a39/research/ndu_completion_20261219/direct_preference_conditioning_20261222/training_results)
共享图像三fit将所计训练前向MAC减少约13.0066%；同旧IID600前向预算内的主CE差仍三对皆负，同600更新为一正两负。反向MAC未测定，旧参考不是同场计时，不能称墙钟加速。原512训练输入及所有端点、漂移与费用仍保留。[共享训练结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a14ceb11c2f26cedbab6d503b296e04e88a1a0e3/research/ndu_portfolio_risk_20261221/image_credit_shared_training_results_20261222)
原99个状态编辑候选的三个P赢家都是−32，但q不完整，三个原 c_accept 仍为0。后验可行规则从旧训练域保存表选出−10/−8/−8；后续新域验证使用这三个预先固定值，不回填旧接受，不自动改部署指针。[原99候选](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66602ae2a50438d7295c1610259fef0c427a3da2/research/ndu_portfolio_risk_20261221/state_flag_edit_20261222/results)

## 4. MNIST跨域评价：风险效用提高，平均质量略降

固定7103/8207/9301三个STEP600模型，分别比较 c=−10/−8/−8 与0，使用官方MNIST测试集全部10,000条的冻结适配输入。它是不同于原UCI的跨域评价，不能称同分布IID新holdout；三个编辑值在本轮读测试结果前固定。[协议/源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1bd6cd40ac4b806d381322673e2866a484a55ec1/research/ndu_portfolio_risk_20261221/state_flag_independent_validation_20261222) · [全部结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5ecbad9cef66a759f5ba276a24d049212247344b/research/ndu_portfolio_risk_20261221/state_flag_independent_validation_20261222/evaluation_v2/results_v1)

| seed | 平均P ΔCE5 | 平均ΔG | 平均Δ逻辑MAC |
|---|---:|---:|---:|
| 7103 | +0.0002492349823832749 | −0.0000023439291029576843 | −11.600606654564354 |
| 8207 | +0.00024170605244376602 | −0.000001622011495523663 | −9.558960309168793 |
| 9301 | +0.00029409441949363374 | −0.000002304109690708589 | −13.123619961412903 |
| 同输入先平均三seed | +0.000261678484773558 | −0.0000020900167630635464 | −11.427728975048685 |

pooled逻辑MAC少0.1486197708%。CE是逐输入320叶分布的CE5再平均；pooled先平均种子指标，不是种子混合律CE。回报始终 R=G−5×10⁻⁶C；G约0.1214746961→0.1214726061，输出类别概率质量不是argmax准确率。[评分口径](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8f89e313fa0fdaa76d245bbad00a99cad893e17/research/ndu_portfolio_risk_20261221/state_flag_independent_validation_20261222/evaluation_v2/saved_score_review_v1)
实际全树导出返回22,503,360,000 MAC，939批/960件文件；这次没有因逻辑路由便宜而跳过全树工作。导出H124aa与独立评分H12561真实0，原stdout分别50/49B、stderr0双EOF。记录窗口含核验/I/O，不能据期望路径MAC宣布推理墙钟提速。[实际退出与原清单](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5ecbad9cef66a759f5ba276a24d049212247344b/research/ndu_portfolio_risk_20261221/state_flag_independent_validation_20261222/evaluation_v2/results_v1)
7103 edited q52只覆盖9,904条，三个整批共96条缺失；该组及pooled主要q指标保持null，不以交集补平均。9301的ID2003276、标签1保留负ΔCE5=−1.7059788304241152e−10；不能把严格负号直接归因于舍入。全部正负逐输入/类别结果保存。[保存值独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8f89e313fa0fdaa76d245bbad00a99cad893e17/research/ndu_portfolio_risk_20261221/state_flag_independent_validation_20261222/evaluation_v2/saved_score_review_v1)
该复核实际1,958检查通过、264条表逐字段相同，只解码一次NPZ，0forward/评分器/更新；它核保存值自洽，不是第二次独立叶评分。后继故障定位另读9,600个保存节点，找到20个坏节点，仅归属ID2004327/2007695/2009294：均为j9/action I、概率约4.9e−17至1.1e−16被原F64 CDF吞掉。因此96缺失中93行不是自身触发；原缺失mask和null不变。该定位实际0、170项核对通过、三次原NPZ解码，未重算softmax/CDF、模型或评分。旧guard先于计数构造，不能把不存在的第四段counts或终端q分数补成已测的零。[固定诊断原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f38bbe57dec146bbc9bfe473cefdaa7ff3dd26ca/research/ndu_completion_20261219/mnist_q_failure_localization_results_20261222)
本结果支持固定编辑在这批已观察新域输入上的小幅风险效用增益，主要是费用/风险权衡；平均质量、逐输入回报、CVaR与未来泛化没有因此全部改善。此后再用这批输入调方法须标事后分析。

## 5. 可执行概率律：精确中点与保正支持是两个新profile

必须分别记录原P评分、旧F64 CDF/q52、精确binary64有理归一化P*和新q+。它们的边界、支持及批形合同不能互换。
精确整数中点资格实际6,337检查通过，保留93个正P*却零q的节点，其中7个在Q=2^52。消除浮点CDF构造误差不保证有限格点保留每个正概率；小TV也不保证重要性权重支持。[原精确中点结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ea7b5779c64319da8a261d158bdffc1d381bd18b/research/ndu_portfolio_risk_20261221/exact_midpoint_20261222/results)
新profile对K个正权重先各保留1格，再将Q−K格按P*的精确中点分配：
\[
n_i=\mathbf1_{p_i>0}+m_i(P^*,Q-K),\qquad q_i^+=n_i/Q.
\]
K>Q明确拒绝；K=Q为正支持均匀律；K<Q时 q+≥(1−K/Q)P*、TV≤K/Q。原零权重不激活，上游已下溢的0也不会被恢复。[新理论/组件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0b996bf016032dab4fb488fef1679d7703190d93/research/ndu_completion_20261219/positive_support_midpoint_20261222/source) · [独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/24f900a091ac7ffef3c7e75bb21ad10a6c1181bb/research/ndu_completion_20261219/positive_support_midpoint_20261222)
在同一公共历史、同一状态/费用核且每个条件节点界均成立时，10/3/10/3四次接口可给路径TV≤min(1,26/Q)。这是新保支持界，不能继承旧中点11/Q，也不能从单lane边际推广到LHS全batch或任意F64批程序。
支持修复可能增大TV：(15/16,1/16)、Q=4时，旧中点(4,0)的TV为1/16，新(3,1)为3/16。编译、RNG、缓存、失败和运行时费用须计入；未证明整体更快或训练质量改善。
本轮冻结源bbdfc9后，唯一资格实际H1a2a2b3d9ae-d253-12aca退出0、双EOF、durable/confirmed；315案例、4,548检查、4,863记录全部通过，21项工作计数等于PLAN，0模型/随机采样。RESULT SHA为cda64c8b505faf257ac24d14208a92c6a6f85d93c6d023430d8b1676b698470b，全部正负记录已发布。[实际资格结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/08190f03690f4d11077ca7d397142159d42157f5/research/ndu_completion_20261219/positive_support_midpoint_20261222/results_v1) · [固定资格源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bbdfc9f7ef086c02c5c8c3ac2a090397e0539082/research/ndu_completion_20261219/positive_support_midpoint_20261222)
0.091859994s wall /0.086215641s CPU是gate至末次身份核验窗口，不能写作模型性能。新q+已完成保存MNIST全路径重评，见下节；后继两输出小模型的真实selected功能资格见§7.4，生产部署仍待完成。原 c_accept=0 和旧 q 的全部失败保留。

### 5.1 已完成的新 P*／q+ 全路径评分

唯一实际运行 H1a2a302f616-d253-132f5 退出 0、5,071/0 字节双 EOF，939 批完整，P*／q+ 各 60,000 arm×input；0 新 forward／优化器／RNG。7,345,950 次实际 q+ 编译返回，484,050 次缓存命中；每律 19,200,000 个完整叶或路径对。固定树路径界为 25/Q。[完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1149d07bd53afb8066e9b2c488464fc2b6b488a4/research/ndu_completion_20261219/mnist_positive_support_full_path_20261222/v2/results)

| seed | 新 q+ 平均 ΔCE5 | 平均 ΔG | 平均 Δ逻辑 MAC |
|---|---:|---:|---:|
| 7103 | +0.0002492349823832878 | −0.000002343929102957976 | −11.600606654564944 |
| 8207 | +0.00024170605244378015 | −0.0000016220114955239627 | −9.558960309169313 |
| 9301 | +0.0002940944194936483 | −0.0000023041096907083977 | −13.123619961413523 |
| 同输入先平均三 seed | +0.00026167848477357225 | −0.0000020900167630632562 | −11.427728975049265 |

9301 输入 2003276 的新 q+ ΔCE5=−1.7059792467577495e−10 仍严格负；pooled 仍有 8,219 条质量下降和 26 条净回报下降。完整支持不等于质量全面改善；旧 q52 缺失和接受决定不回填。本轮是已观察数据上的事后新律评分。主窗口 625.995944004 s wall／612.458434525 s CPU，编译窗口与其重叠，不能称模型吞吐。[全部类别／负项／字节核验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d1deb0717bc9e3c4a81db98df93e746d06a09346/research/ndu_completion_20261219/mnist_positive_support_full_path_20261222/v2/results_byte_audit)

60,000 行和全部 1,889 件输出已作独立字节覆盖核验，四卷 174,733,674 字节完整归档在 ROG；Git 小件含完整表、清单和分卷索引。另一个 1 场景／15 检查／939 合成批的 q+ 首错测试实际通过，验证全部 P* 先持久化且失败后不继续编译；不计入 MNIST 科学样本。[故障控制实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/40eaeb58c7c3d2798f3e7c664f1cf5a962440a1f/research/ndu_completion_20261219/mnist_positive_support_full_path_20261222/v2/failure_control_results)

## 6. 真实Omni骨干：依赖链推进，仍无完整模型输出

R7实际首次imports来源门失败并释放，因未保存module/path，不能事后填原因。R8真imports-only失败定位sitecustomize：原路径/usr/lib/python3.13/sitecustomize.py解析到/etc/python3.13/sitecustomize.py；正文与完整链未采到，不授予来源准入。[R7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/482c77a989dfa9370f7d8bb969303f37c59b9ba6/research/ndu_completion_20261219/omni_fulltext_r7_model_results_20261222) · [R8实际定位](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e04ecb6ccf350ac3a31b22fd249052db287751e9/research/ndu_completion_20261219/omni_imports_diagnostic_r8_20261222/results)
R9有界启动观察因/usr/bin/python3指向/etc/alternatives/python3而触发原有限链门，failed/1后正常release；没有推出后续target或sitecustomize正文。V3观察器仅build，未分配GPU。[R9](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bb48bbb544ebfd4a2eddfea8dc5afa2f84e89ae9/research/ndu_completion_20261219/omni_startup_role_diagnostic_r9_20261222/results_v1) · [V3源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/18dac3c7a2522b978257ed0b30aa4eb3513074fc/research/ndu_completion_20261219/omni_startup_role_diagnostic_r10_20261222)
新no-site profile仅让科学worker以-I -S -B及新pycache启动，显式固定wheel路径；provider bootstrap/安装器仍各有原信任边界。官方whole-wheel/RECORD、已加载路径、ABI、四shard完整SHA、READY前禁forward和同一总预算都保留，没有泛放/etc或/tmp。[固定21科学源及freeze](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3f9500c32c5a3d5fa0a1924280291450c562d122/research/ndu_completion_20261219/omni_full_checkpoint_text_nosite_20261222)
176,221B payload（SHA前缀ae417cbd）已经53角色/45capsule/8资产独立核验。唯一provider9d0cf1fa-4af5-44e0-bb90-1bd826a1db6c实际failed/1；3artifact和双流verified采回，198成员/24,598,940B完整逐字核验；正常release H1a2a2ac772f实际0、phase=released。本次保存rejection已定位torch.ops：虚拟__file__="_ops.py"被当普通路径resolve至cwd下缺失文件；不回填旧R7原因。imports_closure未通过，ABI/模型构造/checkpoint/文本未到；actual_requests/actual_backbone_forwards保留null，pre_ready自有计数0，已有3次RapidFuzz native检查。两个严格虚拟别名修复已通过18项合成绑定测试（3接受、15拒绝），H1a2a2c10efc实际0、437/0B双EOF，7输入和解释器首末相同；没有导入Torch，完整真实closure仍待后继profile验证。[全部有限测试结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a6d9e140ff16a1bca18e60a4daa5c40cb1ae652a/research/ndu_completion_20261219/omni_virtual_module_repair_20261222/results_v2)。
本轮归档首次metadata核验误用manifest前缀的失败保留，改正为实际evidence前缀后只读核验0，没有重跑科学。该事实不构成完整checkpoint、ABI或forward通过。
完整4shard、1,260键、4文本请求及真实图像/音频codec闭环仍未完成；当前Omni原始支持是文本/图像/音频，原生视频还缺独立实现。首个真实文本增量也不能替四自然模态完成声明。模型算力优先官方HeptaRuntime Colab/Kaggle，不以反复toy资格替代真实骨干推进。

### 6.1 alias 后继的实际失败与已完成修复

真实 alias 运行已 failed/1 且 stopped；torch.ops／torch.classes 实际来源绑定均通过。新 HTTP 404 发生于 google/__init__.py 的发行包检查，历史失败 owner 名称／版本／URL 未记录，不能猜测。已保存成功 body 2,554,082,265 字节含 wheel 2,552,057,951 与元数据／索引 2,024,314；另有 Torch wire 554,620,639。模型字段仍 null，imports closure／ABI／checkpoint／文本尚未通过。[19 件完整公开原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9024377479cfea9bdea8bbc0f09e76185a5c2891/research/ndu_completion_20261219/omni_full_checkpoint_text_nosite_alias_20261222/results_failure_v1)

补丁提前记录失败请求与精确 owner，原来源规则保留。六项离线用例实际退出 0，78/0 字节双 EOF、四次合成 opener、0 网络／provider／模型；它验证记录能力，尚非云端整闭包通过。[六项结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8e1271cc5a5bdc5c50c5bea620a9f832b2e43d6a/research/ndu_completion_20261219/omni_distribution_failure_observer_20261222/v1/results)

原 metadata 仍 UNKNOWN，取消已请求而停止未确认；原 allocation release／reconcile 为 FIXED_RUNTIME_NOT_FOUND。只读 inventory 的可申请 T4 不等于预留，也不改写旧任务终态。[实际控制观察](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/40c9b2e73043fdc995053460e8e4bfe900768c9a/research/ndu_completion_20261219/omni_full_checkpoint_text_nosite_alias_20261222/control_reconciliation_v2/READONLY_RESULTS.json)

### 6.2 V5.8历史截面：该observer分配未知，未提交科学

完整37件后继在3411366b发布并回读，21源+30输入共51成员迁移及45成员capsule/8公有资产核对通过；payload180905B、SHA2566571b05d00641c4240c46398ad18c23651f314347f2285a175bf0ecde8609e49。原whole-wheel／RECORD／ABI／4shard完整SHA及READY前禁forward不变。[固定源码与计划](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3411366bf55db53ee5e4e7bcaff05eec9a18be63/research/ndu_completion_20261219/omni_full_checkpoint_distribution_observer_20261222)

第一份新分配的create H1a2a35b6604-d253-13aad和bind H1a2a35c0962-d253-13abd控制进程实际0，正文均allocation_unknown、runtime提交1/kernel提交0。额外全局--provision-key的reconcile H1a2a3623eb5-d253-13b4a实际2，正常launcher返回PROVISION_KEY_REQUIRES_BIND_OR_RUN，未观察provider。纠正公开语法后的第三次原身份观察H1a2a37a52a1-d253-13d7b实际0，确认当次allocation_absent；两次有效库存观察为原UTC15:10:59和15:17:21，历史outcome仍unknown，非原子、非未来不可能，原请求不得重放。

随后独立、已授权的after-absence-v2分配须另记：正常reconcile H1a2a39eee20-d253-14103实际0、942/0B双EOF，但正文仍allocation_unknown，error=ALLOCATION_NOT_OBSERVED_NO_RESUBMIT，absence_observation_error=ALLOCATION_ABSENCE_INVENTORY_CONFLICT，runtime提交1/kernel提交0。不能继承上一份分配的absence，也不能写已绑定、已运行模型或完整checkpoint通过。本段后继控制截面以对应原H收据为准，不把控制exit0当provider成功。

现有三个Kaggle配置的正常能力查询均得到真实H控制进程exit0与双EOF：sunfo／H1a2a3a55a2b-d253-141a6为1320/0B，qiqian／H1a2a3a6614c-d253-141c7为1258/0B，tomas／H1a2a3a66a88-d253-141c8为1260/0B。三者authorization.authenticated均false，OAuth refresh为HTTP401／UNAUTHENTICATED；没有科学submit。SDK还保留remote_effect_unknown=true，不能把认证维护失败推成所有远端状态已知。用户已收到正常OAuth恢复问题；研究工作继续，本草稿没有创建认证、换授权或绕过入口。[本截面保存记录投影](V58_CONTROL_OBSERVATIONS.json)

## 7. 主线新增Rust接线与HIA已证范围

本轮固定main17568f→d7b8b：9提交、56变更blob（52新、4改、0删），完整树与compare一致；两端根54/56项相同，整个research子树不变。全文审阅16件关键文本，不宣称56件全语义或全仓重跑。[固定主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3)
变化集中在bellman原语与新合成实验：保留(outcome,next_state)配对、count/N经验质量、固定continuation熵型估计和1–64动作完整表。模型仍synthetic=true/DENY_ALL，数值/总体误差界None；结构工作数不是MAC或延迟。[原生映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md)
本地一阶段四原子实验N=512的root CE均值joint−0.16192054、oracle−0.16095965、marginal−0.20995171、risk-neutral−0.24022901；后两者均差于STOP−0.2，阈值附近错误仍高。工程预跑/冻结fallback同种子同输出，不算两次独立重复。[全部正负结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/RESULTS.md)
该实验的Colab CPU job另为unknown/unavailable，无终态或释放确认；本地65测试日志不能改写云或CI状态。固定 main 的该实验仍将 MP1 adapter 列为待实现；本分支后继已有有限 MP1 接线及原包测试，见§7.1，尚未形成四模态端到端接线。[平台收据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/platform_receipt.json) · [待实现接线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)
旧HIA完整记录路径相对guarded NumPy快10.1231%，但比direct F64慢16.5656%、比static T慢44.9784%，不推广到无记录生产部署。原始整数/原始F64转换及保存点严格动作资格只覆盖其固定profile，未原生化完整生成器/encoder/伴随。[历史完整HIA范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbdfc9f7ef086c02c5c8c3ac2a090397e0539082/research/ndu_completion_20261219/OUTPUT_PORTFOLIO_AUDIT_ZH.md)
main Q30已有402案例+28,672原生回送，另有unsupported lowering边界；我方新selector原operation仍HIA_OPERATION_UNKNOWN、目录未找回。主机健康和其他原生任务不能补成该job成功，后继adopt未做。[Q30原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/hia_q30_boundary_20261222)
原HIA x230作业1a2a158bdfb-d253-1009c本轮仅按原host/job正常status和read各观察一次，两者均返回原job目录缺失；这是helper读取错误，原科学终态仍UNKNOWN，未replay、未新key、未adopt。[原身份观察投影](V58_CONTROL_OBSERVATIONS.json)
早期HCSN历史48维相对同维reservoir五对皆负、六fit偏好训练负结果及head拟合CE不利项仍留在总审计；新增联合律原语没有改变这些任务结果。

### 7.1 新共享 actor 推导与 MP1 原包实测

完整有限树固定物理核、回报、特征与合法动作，log-linear shared actor 有 \(\nabla CE=-E_{\widetilde P}S/\gamma\)、\(\nabla^2CE=(E_{\widetilde P}C-\operatorname{Cov}_{\widetilde P}S)/\gamma\)。路径特征直径给全族 Hessian 界 \(-B^2G/\gamma\preceq\nabla^2CE\preceq AG/(4\gamma)\)，可构造真实存入步长的一步改进下界；可选质量约束与非凹反例同时给出。[完整推导／独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5b16f2407dbe0186713f712c55db19ad783c5c78/research/ndu_completion_20261219/actor_vector_curvature_20261222/v1)

160-bit向外区间与真实两元素actor编辑已经过三次科学尝试。V1的NumPy标量JSON失败、V2的长整数记录失败均保留；V3在不改变六份提案/输入、数学或阈值的前提下完成三个seed，分别8/8接受。它验证固定STEP600、旧512训练输入、P*与q+下的一次连续提案；没有optimizer、新holdout或生产部署。[V3完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/52ff0646494b226835f3b42c4aae36e85ef307e4/research/ndu_completion_20261219/state_flag_single_step_proposal_20261222/v3/results_v3) · [V1失败](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f33b4f3bb37928a720e720803c32dff812c56021/research/ndu_completion_20261219/state_flag_single_step_proposal_20261222/v1/results_failure_v1) · [V2失败](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b2ec62453c6b524829e9a6a2ce6db81570c9e87d/research/ndu_completion_20261219/state_flag_single_step_proposal_20261222/v2/results_failure_v1)

MP1 六个 Rust 文件新增的注册成本分解、UNKNOWN 幂等保留、完整 MP1 状态 checkpoint 与新 owner 恢复，已在固定源码 71c95bc8 的原 `just test --locked --offline -p codex-hepta-ndu` 中实际通过：208/208、0 跳过、9 binaries；H1a2a3455e4e-d253-138fa 退出 0，stdout 0 B／stderr 30,350 B 双 EOF，原 JUnit 208 项零 failure/error。14 条 warning 全保留，实际无 retry；未裁剪为只跑 MP1 的 17 项。[原包门禁与完整日志](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/20ef25578c172e5b337b5fad6a6886c20f054326/research/ndu_completion_20261219/mp1_registered_cost_actual_20261222)
固定源码的完整 codex-rs 子树、justfile、AGENTS.md 与 .cargo 到 3832611a 的身份已核同；本次固定 3832611a→b2ec6245 比较只有 research 与 scripts/codespell_terms.json 变更，Rust 子树保持相同。这支持固定源码门禁的适用范围，不把后继 Git head 的 CI 或 main 合并算作已通过。[源身份](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/20ef25578c172e5b337b5fad6a6886c20f054326/research/ndu_completion_20261219/mp1_registered_cost_actual_20261222/CURRENT_SOURCE_EQUIVALENCE.json) · [后继固定比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/3832611a09b0b6e9feae10e876774279efa3583c...b2ec62453c6b524829e9a6a2ce6db81570c9e87d)
费用仍是接口注册单位；ACK 不自动成为外部真实执行费用凭据，digest 也不授予恢复权限。实际生成器 owner、operation ID、持久化防回退、采用／回滚和端到端成本仍需接通。

### 7.2 Scalar-c：两个真实记录失败保持独立

| 尝试 | 已完成工作 | 实际首错与接受状态 |
|---|---|---|
| V1，源 46f9c375 | 三提案；7103 首批32输入重放，首输入两条 P* 指标；q+ 尚未开始 | NumPy int64 无法 JSON 序列化；H／child 均 exit1；无 acceptance |
| V2，源 cae14c2d | 三提案与 V1 逐字相同；7103 全512输入、16批、2,048条指标和512条成对记录 | `exact_record` 将精确误差界分子转十进制文本超过4,300位；H／child 均 exit1；无 acceptance |

V2 的 q+ 编译尝试／返回均为 124,266，逻辑节点 133,632，缓存命中 9,366；body／actor／独立 actor 核验实际 MAC 为 313,278,464／35,389,440／35,389,440，合计 384,057,344。科学循环至最终文件前 38.104509769 s wall／36.715635166 s CPU，与 driver／outer 窗口重叠，不相加。反向、优化器与 RNG 调用均为 0。[全部工作账本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b2ec62453c6b524829e9a6a2ce6db81570c9e87d/research/ndu_completion_20261219/state_flag_single_step_proposal_20261222/v2/results_failure_v1/SUMMARY.json)

两个 seed 8207、9301 没有进入 V2 模型重放；没有根据结果删去它们。7103 全参数与 buffer 恢复、16批 restoration 全通过，source/input/runtime 首末相同，外层实际 wait1／ECHILD 且无日志 I/O 错误。57 件原 run 全保留，94 成员私有包 10,836,500 B 在 ROG；公开六件含完整索引与六份提案逐字对照。[实际退出和恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b2ec62453c6b524829e9a6a2ce6db81570c9e87d/research/ndu_completion_20261219/state_flag_single_step_proposal_20261222/v2/results_failure_v1)

上述V1/V2是旧512训练输入上的冻结模型单步提案，不是optimizer训练、新holdout或部署。两次记录失败均无最终接受字段，既不算接受也不算改善门判负；后继V3在保持原提案与数学的情况下完成全部三seed，见§7.3，原失败不改写。

### 7.3 V3：三个固定连续提案接受，质量略降仍保留

H1a2a37a7444-d253-13d80实际0，child wait0／ECHILD、双EOF，31例／71项边界检查通过。V3六份proposal/input与V1、V2各逐字核对，共12项相同；48批恢复、三个最终模型恢复及source/runtime/input首末均相同。[原执行与恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/52ff0646494b226835f3b42c4aae36e85ef307e4/research/ndu_completion_20261219/state_flag_single_step_proposal_20261222/v3/results_v3)

| seed | 事前固定c | q+平均配对ΔCE5 | q+质量变化 | 八项门 |
|---|---:|---:|---:|---|
| 7103 | −0.8233088301970304 | +0.0007696940726823719 | −9.506008280535383e−8 | 8/8，接受 |
| 8207 | −0.7955957663333324 | +0.0006449125417440744 | −1.3805812815181895e−7 | 8/8，接受 |
| 9301 | −0.8108193787016306 | +0.0007432004471846933 | −1.6006640091159596e−7 | 8/8，接受 |

ΔCE为原程序逐输入配对差再平均；质量差是保存端点均值之差，可能有末位舍入。三组质量全略降，预计路径MAC分别少4.318984533389994、3.593236718636035、4.459684905982613，不推出验证过程或部署墙钟提速。旧整数GRID、旧c_accept=0与旧q52缺失不回填；此处连续c也不能与下节的旧整数c混为同一实验。[完整正负指标](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/52ff0646494b226835f3b42c4aae36e85ef307e4/research/ndu_completion_20261219/state_flag_single_step_proposal_20261222/v3/results_v3/REPORT_ZH.md)

真实工作为48个body批、1536输入展开、6144指标行、983040完整路径对；body／actor／额外actor审计MAC合计1,152,172,032，372643次q+实际编译及28253次缓存命中。0backward／optimizer／RNG／GPU。科学loop窗口87.538363768s wall、84.077579001s CPU，driver91.041511618s、outer93.89083405095153s相互包含；不能把末次成功成本当包含V1/V2失败的总研究成本。完整174成员、36,589,212B私有归档仍在ROG。[费用与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/52ff0646494b226835f3b42c4aae36e85ef307e4/research/ndu_completion_20261219/state_flag_single_step_proposal_20261222/v3/results_v3/REPORT_ZH.md)

### 7.4 实际selected路径：功能闭合，96对自然差值全零

固定三个STEP600，每seed取已观察MNIST前32输入，比较旧整数c=−10/−8/−8与0。唯一H1a2a389c0c9-d253-13efd实际0，107/0B双EOF、child0／ECHILD。192条自然路径加30条定向见证，共222条完成；路径完成后才读取targets与旧全树保存值，执行时只走被选择的refinement。[全部原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f799b5859c9b46d357b9dc532c381b9a22e4baec/research/ndu_completion_20261219/selected_qplus_execution_20261222/results_v1)

自然路径仅STOP98、T94，没有自然I/TI/IT；96对quality、reward、pixel_error和MAC差值全部严格0。这不是CE估计，也没有证成这32输入上的编辑收益。见证五路线各6条仅补功能覆盖，不充当自然到达率。实际1,830,848MAC、674节点、572个自然raw-u64、340次actor，0完整树forward／critic／optimizer；解码14个NPZ的范围仍含未执行的优化器/critic数组。

资格与旧保存树的概率／image容差预声明为2e−13／2e−11；实际最大差4.107825191113079e−15／3.3306690738754696e−16，非逐位相同。914个整数count位置不同；两条baseline TI定向见证（8207、9301，input2000000）在同cell下实际actorT选择I、旧树选择STOP。未生成反事实STOP输出，不能用旧cache counts替代即时q+核。[两条完整边界差异](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f799b5859c9b46d357b9dc532c381b9a22e4baec/research/ndu_completion_20261219/selected_qplus_execution_20261222/results_v1/BOUNDARY_SELECTION_DIFFERENCES.json)

outer4.417921218s、driver3.262140975s、worker0.820309693s为重叠窗口，非匹配加速实验。此结果是两输出小生成器的功能路径，不是HIA native、Omni全权重或四模态部署。

### 7.5 一般critic误差与流式界：有限资格已完成

递归critic残差唯一H1a2a39a2c75-d253-14086实际0、87/0B双EOF、child0／ECHILD，8例／108检查／116记录全部完成。敏感性不可替代为物理概率、混合导数不可省、隐式分母和分支须满足域条件，相关负例全部保留。科学窗口0.30243617109954357s wall／0.093688357s CPU，包含来源门；0模型／RNG／优化器。它只验证scalar M=1的八个有限有理例，不自动给真实learned critic产生可用常数。[完整资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e217c01230c5be97631572aa789caa860bad90ea/research/ndu_completion_20261219/recursive_critic_residual_qualification_20261222/results_v1)

共享encoder／状态／参数曲率的条件递推已形成并经静态复核；固定定义域、所有参数复用路径和隐式混合项须保留。实际网络的全域导数常数、分支条件与算术误差仍需建立，不把条件定理写成具体大模型已验证。[曲率推导](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8ce9c517d40e038d1b3dc01d4ffd086b04ea5521/research/ndu_completion_20261219/shared_parameter_curvature_20261222)

流式向上聚合唯一H1a2a3a279bd-d253-1415f实际0、43/0B双EOF，6例／59检查通过。S6同一组已保存512行，原Fraction与160-bit网格聚合各一次，wall5.294604217s对0.003811709s、CPU5.283544728s对0.003812041s；只比较解析后的局部聚合。误差E的原分母1,511,801位降为保守170位，两转移门均true；S4原正裕量被新保守界拒绝的反例保留。不能据此宣称训练/推理加速或所有接受不变。[完整六例及原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ac0647e660296d478a47e2f81ef8f1f8a3199be2/research/ndu_completion_20261219/streaming_rounding_bound_qualification_20261222/results_v1/README_ZH.md)

### 7.6 V5.8历史ref身份与原函数映射边界

本次直接读取Git refs/heads/main得到8ff72549f6972c29fa4466e1b77be918ad353b83；同时PR8660返回head ac0647e660296d478a47e2f81ef8f1f8a3199be2、base名称main但base_sha仍为a7c6c37848ffaddba8f4addd808c4a97945b3975，open／mergeable=true／未merged，changed_files=5027。PR返回的base_sha不替代直接main ref；mergeable也不表示required CI全绿。[本次原记录的字段投影](V58_CONTROL_OBSERVATIONS.json)

本轮原函数定位仍固定e188958e6638321b17688c3ebb94f00f0c862fc9的九文件字节，不声称最新main全仓重审。新增main观察仅为元数据；与原已审快照的必要差量语义核对另列任务，尚不能把路径数量或PR文件数算作全语义覆盖。[原固定快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e188958e6638321b17688c3ebb94f00f0c862fc9)

## 8. V5.8历史工程门与验收出口

本节保留当时状态；当前科学结果与资源进展见第9节。

新两份 official_wheels.py 仅继承既有 ZIP 字段名 clen 的精确文件作用域，原规则和科学字节不改。[两行范围增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/40c9b2e73043fdc995053460e8e4bfe900768c9a/scripts/codespell_terms.json)

固定Codespell2.4.3轮包复现原876发现；31精确artifact、10编码capsule和28术语的明确文件scope保留原科学字节。新10回归及18,856文件扫描实际0，22,661输入/415,961,057B前后不变；这是本地固定合成覆盖，不是远端CI全绿。[策略](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dbdba9f5b9399a22e2ab96a4b247772c7b5d0232/scripts/CODESPELL_POLICY.md) · [完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2ec6e188ffa8a3262544cd9494ad4fb62ddbbc1f/research/ndu_completion_20261219/codespell_guard_results_20261222)
后继仅给no-site的official_wheels.py增加既有clen精确路径作用域；blob-size规则仅加入2件不可变完整归档，原阈值未改。[clen增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24f900a091ac7ffef3c7e75bb21ad10a6c1181bb/scripts/codespell_terms.json) · [归档条目](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/63d4859952a9539040afb3226b92f40413b4f639/.github/blob-size-allowlist.txt)
此前固定 head 8e1271cc 保存的是 architecture pending、v8-canary in_progress、blocking-ci queued；不能作为后继 head 的状态。固定3f9500c与5ecbad9保留 cancelled，5ec cargo-deny内部step失败但具体日志根因未知。MP1 本地208项通过不代表当前required CI全绿，本轮未重跑或放宽CI；PR8660仍未合并。

| 验收对象 | 已具备 | 仍须得到的实际证据 |
|---|---|---|
| 共享参数训练 | 完整链、冻结actor解析L、三个唯一连续提案8/8接受；条件critic/曲率递推 | 实际全encoder域的导数常数、多步共享策略训练和未曝光评价 |
| 状态编辑 | 全量P*／q+、V3完整接受、selected222路径；96自然对全零和2见证差异保留 | 真实即时核的生产接线、有意义的自然收益与完整费用；旧q不追认 |
| 一般NDU | 仿射/CE/非线性有限桥接、critic残差8/108/116 | 原A与真实状态/物理核一致的learned critic及全域误差预算 |
| 真实骨干 | 官方依赖与observer字节闭包；after-absence-v2仍allocation_unknown、kernel0 | 正常资源准入及checkpoint→READY→真实输出→codec与共同费用 |
| HIA/生产控制 | 固定算子、完整路径对照、MP1原包208/208 | 原UNKNOWN闭合、外部真实owner接线、采用/回滚和端到端收益 |
| 工程合并 | 精确CI修复与原始结果保留 | 当前head全部required checks真实终态，不能借旧PASS |

完整新结果以固定Git、ROG原件和各实际退出为准；Library配额拒绝历史不改成已保存。没有创建每小时自动任务，没有把空等或组件计时称20小时研究，也没有宣称全部阻碍或原四模态目标已经完成。

## 9. V5.9历史截面：共享参数三步真实接受、质量约束与完整骨干首错推进

### 9.1 同一个共享参数的三输入、三步结果

本次使用同一七维theta、固定输入xi=-1、1/2、1、等权1/3、预算3和固定lambda=1/32。三项偏好参数逐位不变；只有前四项模型参数更新。真实H1a2a43f2518-d253-15029与科学child均实际退出0，双流EOF、完整且持久，wait后ECHILD且无残留。3次尝试、3次接受，45件科学原件全部保存并已发布；不是三个互不相干初值的一步实验。[完整23件公开交付](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0692ae59b929119f068e37dc54d2118aea7d8b93/research/ndu_completion_20261219/shared_input_joint_step_20261222/v1/results)

三步保守累计margin为0.001062336125869095464223350364252504315321217411949；独立初末评价给出增益区间[0.001278465188749285063269674305740020241513320153837, 0.001278465188749285063269674305794881894772182667977]，区间宽约5.48617e-32，不能舍入成零。xi=-1、1/2、1的终点增益下界依次为0.00101108044804281785、0.00135989637804405016、0.00146441874016098718；9个step×input的实际增益下界也均为正。[总表与精确原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0692ae59b929119f068e37dc54d2118aea7d8b93/research/ndu_completion_20261219/shared_input_joint_step_20261222/v1/results/SUMMARY.json)

同一个stored step s下，每输入保守界为m_j=g_j·s-epsilon_j·|s|-L_j||s||²/2-delta0_j-delta1_j；梯度、误差、曲率须经过A_j转置、|A_j|转置、||A_j||²回拉，其中A_j=diag(xi,1,…,1)，本例三个输入的算子范数均为1。精确sum(w_j m_j)等于原批次接受margin；实际接受步望远镜相加。均值接受本身不推出每个输入改善，本次逐输入为正是另行保存和核验的结果。[逐输入解释](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0692ae59b929119f068e37dc54d2118aea7d8b93/research/ndu_completion_20261219/shared_input_joint_step_20261222/v1/results/MATHEMATICAL_INTERPRETATION_ZH.md)

实际工作为18次Float求解、9次解析reverse、18个point图、9个domain图、3个共享提案和3次transfer；科学wall3.196465204s、CPU3.051360078s。旧默认输入保存结果的1682个值、547个Float.hex逐项相同，0额外求解或reverse。此处为有限原型的三点确定性证据；连续xi域、任意新分布、真实大模型联合训练仍须各自推导和执行。解析reverse仍是梯度方法。[费用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0692ae59b929119f068e37dc54d2118aea7d8b93/research/ndu_completion_20261219/shared_input_joint_step_20261222/v1/results/COST.json) · [回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0692ae59b929119f068e37dc54d2118aea7d8b93/research/ndu_completion_20261219/shared_input_joint_step_20261222/v1/results/DEFAULT_REGRESSION.json)

### 9.2 真实生成器与路由桥接：净效用改善仍伴随质量下降

完整rowwise桥接已对7103、8207、9301各512行执行新旧两个实际参数端点，分别重建320历史的物理输出和q+概率律。1536行条件净CE严格增益全部通过；三个seed平均增益下界约0.0007696941、0.0006449125、0.0007432004。平均quality差分别约-9.5060e-8、-1.38058e-7、-1.60066e-7；pixel error增加，MAC略降。完整119件原件、科学退出、逐行负项均保留。不能以净CE通过替代质量不降。[完整实际结果提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0ac2f4da54fe1bbdc8b9dbf2cd4cb8751ec7b312)

保存结果的精确分解使用实际F64费用lambda：Delta E[R]=Delta E[G]-lambda Delta E[M]+Delta E[rho]。quality损失约为费用节省的0.4402%、0.7684%、0.7178%，说明均值回报改善主要来自计算费用减少；这不是CE的线性分解，也不证明所有actor方向无效。新的零质量容差门会拒绝上述三个旧scalar-c候选。[精确有理分解](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0485fb1915a3a1f7f3bb1d43fedbfe67c39231b2)

### 9.3 新实验：固定偏好，编辑生成器64维bias

已发布Stage A至D2的真实实现。每seed仅对原512训练输入×10上下文拟合一次logit空间二次代理，修改theta.image_refiner__2__bias的64个F64坐标；原actor、其余权重/缓冲、偏好与成本固定。ridge=1、坐标box=±1/16、target clip=2^-10均预先指定。代理下降不被当作真实质量或NDU改善。[源码及合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/36b961d70310773df5061aabbb51d8b6c9c82164/research/ndu_completion_20261219/image_refiner_bias_proposal_20261222/v1)

双端点各自完整重算physical、actor、q+、320叶和严格CE区间。图像改变会影响后续actor及IT文本概率，因此不复用旧概率律。每seed独立要求平均quality差>=0、平均pixel error差<=0、平均conditional净CE增益区间下界>0，并通过完成/预算/身份门；任何逐行负项都保存，不以跨seed均值掩盖拒绝。计划合计1,216,758 Dense、2,070,765,312注册MAC，属于执行前工作合同，当前尚未运行fit或模型实验。执行入口和冻结是下一步。

### 9.4 新USPS评价源：原件已取得，候选固定后才解码

官方usps.t.bz2已通过单次GET实际取得：1,831,726B，SHA256 a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e；与TorchVision公布的历史MD5一致。H1a2a44efa93-d253-151a4实际退出0，475/0B双EOF，原件前后独立身份核对一致。当前rows_decoded=0、model_calls=0，候选参数身份尚未绑定。[原协议及实际获取收据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17fc5b3907ece978471e4ec79432ec72a2493708/research/ndu_completion_20261219/image_bias_usps_evaluation_20261222/v1)

转换规则在取数前已发布：全2007行，16×16灰度无重叠2×2精确平均后一次F64舍入，固定32像素棋盘掩码，target与label仅用于离线评分。必须先锁定三个真实bias候选和完整模型身份，再首次解码/评分；不以USPS拟合、选seed或挑选第二候选。计划12,042端点、4,624,128 Dense、7,784,334,144注册MAC尚未执行。完整样本跨域结果也不能替代总体保证。

### 9.5 完整Omni：正常替换分配已运行，首错现为官方wheel选择

最新正常替换runtime已绑定，provider 17a00658-82b6-4da5-8026-fe33a81af239实际attempt1并启动执行，最终failed/exit1且execution_stopped=true。对应H1a2a43469ad-d253-14f20实际控制退出0、2494/0B双EOF；控制成功不是科学成功。google namespace固定官方774B来源及两个Torch虚拟别名已在此运行通过；首错为_nx_cugraph._version的nx-cugraph-cu13==26.6.0官方wheel选择，one_exact_official_wheel_no_trial_fallback。[实际状态与原件身份投影](V59_CONTROL_OBSERVATIONS.json)

完整科学RESULT198590B与234成员archive均已取回核验。weight_files_written、frontend_calls、neural_calls_before_ready、optimizer_updates均0；actual_requests与actual_backbone_forwards仍为null。没有checkpoint→READY→文本完成。官方NVIDIA候选wheel、剩余实际import owners及官方PyTorch-only入口仍须完成严格来源审查，原128发行包/5GiB来源上限保持。此前旧allocation、metadata和HIA UNKNOWN保持各自身份，未据新运行回填。

模态接口审计已核实：冻结模型有音频和图像token区间，但token头不等于媒体codec；当前四个文本请求的audios全部None，接口与实际费用仍缺真实声学输入、图像输出和视频闭合。官方codec版本及真实音频文件在推进，尚不能报告四模态端到端完成。[完整接口审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/faaece484d26a546304d6c82537e1e7476f2d5eb/research/ndu_completion_20261219/omni_modality_interface_20261222/v1)

### 9.6 当前工程身份与下一验收

本次直接main ref仍为8ff72549f6972c29fa4466e1b77be918ad353b83；PR8660读取时head36b961d70310773df5061aabbb51d8b6c9c82164、5306文件、850commits、open未合并。该head的architecture与v8-canary为in_progress、blocking-ci为queued；这是该次观察，后继提交不能继承。旧208项Rust包测试仅绑定其原源与原命令；当前required CI尚无全绿证据。metadata读取不等于最新main全量语义审计。[观察投影](V59_CONTROL_OBSERVATIONS.json)

当前可执行顺序是：完成bias执行冻结并运行三个唯一提案；绑定真实候选后跑全部USPS独立评价；把共享参数保证推进到连续输入域；修复完整Omni的精确官方依赖并推进真实checkpoint与音频路径；补最新main差量语义审查及生产HIA owner/费用/恢复接线。每项保持独立验收，负结果保留后再设计新协议。

## 10. V6：根目标更新、有限全局求解与真实运行状态

### 10.1 已完成的根目标训练与外部分布复测

固定训练域的新根目标 bias 提案已经完成三个 seed、每 seed 512 输入的完整双端点评价；根净 CE 严格改善、平均 quality 不降、平均 pixel error 不升三门均通过。根改善约为 \(2.7247\times10^{-13}\)、\(5.1336\times10^{-13}\)、\(1.8842\times10^{-13}\)，数值很小，尚不能称为实用收益。逐输入负项仍存在：条件 CE 上界为负 35/38/34 行，quality 下降 41/44/36 行，pixel error 上升 262/264/273 行，MAC 上升各512行。上游实际使用4,608次解析 reverse API，reverse MAC未知，因此仍是使用梯度信息的方法。[完整训练核心](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a21696a9735f92d88c1413a48db9b581193d0292)

固定候选的 USPS 复测已覆盖每 seed 全部2,007输入、总12,042端点。按输入混合的根 CE 改善约为 \(2.48385744\times10^{-14}\)、\(3.89217421\times10^{-14}\)、\(1.12393894\times10^{-14}\)，三个严格区间下界均正；根效用和两项质量门共同通过为true/true/false。9301质量问题仍保留。条件CE严格负行分别712/668/857，quality下降552/507/860，pixel error上升999/933/1627；各seed全部2,007行MAC都增加。该数据以前已经暴露，按固定外部分布复测报告，不称新未见holdout，也没有用它拟合或选择训练候选。

科学CPU825.993527162秒、wall830.768684115秒；包含科学子过程的driver CPU828.665485583秒，不能再与前者相加。最外collector完整保存窗口wall881.326702255秒、parent-only CPU47.543626476秒。额外根聚合仅消费保存结果，没有重跑模型。五个归档完整保留20件原始核心文件；全量1,420,650,314 B的数组与trace仍以ROG原保存位置为准。[USPS全部核心与根聚合](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61ed04d3e5e295ae4669561514d144567250a9a3/research/ndu_completion_20261219/root_law_bias_usps_retest_20261222/v1/results_v1)

### 10.2 固定约束方向与六次真实回退

已精确求解根优先方向：最大化 \(g_0^\top d\)，满足两个原质量线性约束及 \(\|d\|_\infty\le1/16\)。完整原始／对偶核对覆盖六个profile解，root独立检查保存的十组最优配对、六个F64可行性及6,465个索引集合；原9301未混合F64约束失败继续保留。[精确LP](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f75953abd07f078d28f7316356d33b621491da39)

固定混合 \(d_\beta=(1-2^{-20})d_{\rm LP}+2^{-20}d_{\rm ref}\) 留出舍入余量；24个实际存储方向代数检查通过。八步 \(2^{-k}\) 均从同一原bias构造，真实接受还要求根改善下界至少为实际存储偏移参考预测的四分之一。参考导数没有被改称整数q+程序的梯度，也没有保证八步必然成功。[存储方向及独立核对](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f4b5c2e5de83f23187669dd801e367bc67ea59e5/research/ndu_completion_20261219/root_priority_constrained_direction_20261222/v1)

真实回退的74件运行源已完整绑定至0b00a529245f3cefab71d53eb7c23c57f6401ffe；44个边界例和原runtime/input启动门通过后，仅派发一次。H1a2a5218cc2-d253-1671d实际退出1，child实际退出0、完整收尾。六次完整试验次序为7103/k0、8207/k0、9301/k0..3，保留260件／716,760,290 B。父端在费用复核阶段拒绝；原H退出1和全部原件保持。

独立检查器已发布cd873af02d981b2c4800f1530bb9d04e12ccb307；48个固定合成边界例实际通过。唯一保存结果重核H1a2a53524e0-d253-168f5实际退出0、完整持久终态与双EOF；从96个原数组卷、3,072对保存reward重建的缓存键恰为86,016，89项逐字段检查全部相等。原父门仅因未登记new_reward_exp_keys拒绝；其余阶段、费用、控制流、四门、角色恢复、全部trace和输入源身份均完成重核。没有新增模型、reverse、LP、q+、exp/log调用。原H退出1和原74件冻结源未改写，新检查器单列CPU18.469315715秒、wall18.602573498秒。[固定回退源码与完整映射](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0b00a529245f3cefab71d53eb7c23c57f6401ffe/research/ndu_completion_20261219/root_law_bias_backtrack_20261222/v1)

实际接受为7103/k0、8207/k0、9301/k3；最后一项实际步长为1/8，偏移无穷范数为1/128，前两项为1/16。根增益约2.4622560015537044e-7、3.2362891988935303e-7、2.5543127758398672e-8，实测/参考预测约0.96916、0.95692、0.99317；三个平均quality均正、平均pixel error均负。条件CE严格负行仍为40/38/38，quality下降46/48/42，pixel error上升253/261/261；策略律下期望路径MAC增加各512行，correct下降28/26/26。[新检查器固定源](root_law_bias_backtrack_20261222/v1/saved_refold_repair_v1/source_v1/PROTOCOL_ZH.md)

原步长尺度复核没有发现六个数量级的梯度图错误：旧方案直接采用未归一化h，其无穷范数约1.45e-7至2.22e-7；按半径1/16归一化需放大约2.82e5至4.32e5倍。旧实测根增益与旧实际存储步长的一阶预测之比接近1。新LP方向与更大实际步长解释了新预测量级，不能把步长差异说成梯度修复。该复核只消费保存字值，未重跑模型。[完整尺度核对](root_law_bias_backtrack_20261222/v1/diagnostics_v1/TRAINING_STEP_SCALE_RESULT.json)

成本原因已由全部3,072对保存计数逐行核定：image refiner更新改变I后的状态，同一个actor更常选择继续T，路径注册MAC从11,296变为14,496。三个接受点的平均期望路径MAC增量约0.00052216546、0.00067330330、0.00005262220；这是q+路径概率的成本期望变化，完整端点评价仍分别计384次Dense和646,432注册MAC。原根reward扣除同一费用，F64乘减余项独立保留。原四门允许该微小成本增长；显式成本不增是下一份固定协议的新增约束。[完整六trial和全部负行](root_law_bias_backtrack_20261222/v1/saved_refold_repair_v1/results_v1/README_ZH.md) · [成本恒等式与完整单位](root_law_bias_backtrack_20261222/v1/saved_refold_repair_v1/results_v1/cost_explanation_v1/REPORT_ZH.md)

新增硬MAC方法已经给出精确整数成本差、从保存端点定义的锚定光滑成本参考、64维有理LP原始/对偶判据和固定八步实际五门协议；两次源提交1c0602ed/1f6bad04共12文件已逐字回读。新参考c不冒充q+阶梯或旧torch图的导数；c·d≤0也不替代实际成本门。当前尚无新的c、LP或端点数值结果；输入适配器、确定求解器与有限资格继续实现。[完整推导](root_law_bias_hard_mac_20261222/v1/protocol_v1/METHOD_ZH.md) · [固定协议](root_law_bias_hard_mac_20261222/v1/protocol_v1/PREREGISTRATION_ZH.md)

### 10.3 续值局部最优与有限生成问题全局最优

原生V3已接通typed joint \((R,S')\)、全部合法动作、物理预算、单调预留、失败停止和实际联合反馈检查。独立原生分支的core 228项、owner 6项运行门通过，格式与scoped修正及114条warning起始行记录保留；finalized源与其既有Rust测试没有再改或重跑。该分支未合并为本研究分支，也未作为真实四模态backend通过证据。[原生分支固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/87abb0bca3047c779981a9ad1a4bf3672437d5db)

有限全局entropic问题使用
\[
V(s)=\max_{a\in A(s)}
-\eta^{-1}\log\mathbb E[\exp(-\eta(R+V(S')))\mid s,a],\qquad V(\mathrm{terminal})=0.
\]
固定正风险参数、完整联合律、可加净回报、充分状态、完整合法菜单、可拼接策略类和严格降rank给出有限后向归纳。它没有使用无限期压缩映射；共享网络参数与跨状态约束也不能自动由逐状态最优拼接得到。[条件定理、误差界和反例](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/37ffaca48b1abfd80cc4983d77789776de792bc7/research/ndu_completion_20261219/native_joint_portfolio_owner_20261222/v3/global_entropic_theory_v1)

新的160-bit区间参考求解器已实际完成12个图案例及4个bridge负例，所有预定检查满足。原Adaptive fixture的冻结续值会选Text并给出3/4；完整有限图真正根值是1/4，Text被排除，Emit/Audio/Image/Video四项按预先协议保留重叠未决。增加每次Refine成本1/16后，Emit严格胜出；确定性后续增益对照中，正确续值令Text严格胜出，而旧零续值选Emit。tiny对照还实际确认数学严格正差低于原Native的1e-12阈值。

完整36件原始输入、全部状态区间、续值字值、残差和负例结果已经归档发布。代数Budget窗口CPU35,743,465ns、wall68,620,778ns，645次预留backup原子访问、15,658次interval tick；这是有限参考计算窗口，不是模型推理延迟。两套外部Native互操作harness已冻结发布；独立checkout精确固定ca4bf923d0be4ce3679f4a067134b1d0a81513c3，获取与物化均实际0/双EOF，六份真实保存packet和18项Native字节绑定已核对。当前尚待离线依赖准入、独立编译和实际Native构造/readback；Native F64运算误差、收费前动作准入和真实backend仍独立验收。[完整求解器结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ef6d45c517b2513c1faca14cf06c34623a18d503/research/ndu_completion_20261219/native_joint_portfolio_owner_20261222/v3/finite_bellman_reference_v1/results_v1)

独立离线准备v1已实际尝试并在COPY_CAP处退出1：H1a2a555e2fa-d253-16be6完整持久、双EOF，Landlock ABI8约束成功，47个harness文件已复制；缓存复制触发2GiB/30,000文件组合门。该失败发生在最终空间扫描前，storage_samples=0，不能把6/8GiB采样边界写成已测峰值；native_after也未到达。实际Cargo、编译、Native及旧Rust tests均0。后继v2只选择锁定依赖的压缩归档/index/Git缓存，重新核准后再执行。[完整准备及原失败](native_joint_portfolio_owner_20261222/v3/native_readback_harness_v1/materialization_results_v1/README_ZH.md)

### 10.4 完整骨干实际首错：来源检查推进到内存映射

官方RECORD完整窗口修复已有25例和真实pandas核对；jieba固定官方sdist成员修复有36例离线资格。新固定完整payload已经在qiqian正常Colab路径只提交一次，provider a25aab58-b892-4033-9daa-028157cb3f42实际exit1并停止，资源正常release一次。

这次jieba官方源码／数据54成员实际通过，111个分发及6,311个观察文件记录完成；随后imports_closure在/proc/self/maps遇到带deleted标记的绝对路径，触发no_deleted_loaded_native_file。具体映射行在旧实现中没有保存，不能猜测其来源。已发布失败判断前的有界原始快照与具体拒绝行记录；H1a2a53698ec-d253-1691d实际0/双EOF，16个固定合成案例、64项检查全部通过，146件源/runtime文件首末一致。原检查规则和8/32 MiB观察预算保持；这只是离线诊断资格。完整后继profile与45件原资格已发布c2d8f18d；22项生产源完成远端内容/blob、ROG字节与正常ref核对。新payload实际构建退出0，53角色/45capsule成员及模板反构一致，已发布a31367b1。同一qiqian账户的新T4任务a719f37d-769b-4797-add2-7696e307ca72已提交，科学进程已实际exit1并停止、submit_attempts=1；控制进程actual0不代表科学通过。321成员、25,847,174B原件已逐SHA核定，完整归档3,782,192B。原拒绝行是第16行`205600000-205800000 rw-s 00000000 00:01 9 /dev/zero (deleted)`；完整348,025B映射快照共2,315行，5条deleted全为同类共享非执行映射。旧任务未保存map_files/smaps，不能追认实际来源。首次比较器因archive元数据额外键退出1；独立保存重核H1a2a5578d2f-d253-16c23实际0，两个manifest完整核同，未重解包或重放科学。初次三个fetch因本地目标父目录缺失而exit2；建立本任务目录后，同一artifact保留副本已核验取回。资源release H1a2a55655d4-d253-16bf4实际0、双EOF、released且仅一次。所有失败原件保留。[完整新profile](omni_full_checkpoint_distribution_observer_20261222/execution/MAPS_DIAGNOSTICS_PROFILE_ZH.md) · [固定payload](omni_maps_diagnostics_20261222/v1/fulltext_payload_v1/ACTUAL_BUILD.json)

ABI阶段、模型构造、四shard完整加载、READY和真实文本均未到达，actual_requests与actual_backbone_forwards仍为null。已有3次rapidfuzz native检查与CUDA初始化，不写成零native执行。前一次a25任务的319件／25,481,520 B完整原件保留；其31件原始核心、全部清单、失败与费用范围已发表。选定依赖路径通过不消除51个FunASR非选定导入失败及7项全局缺项。[前次云端完整核心](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3004bff1f89723ce4edd54da7df0dab022172078/research/ndu_completion_20261219/omni_jieba_source_provenance_20261222/v1/cloud_result_a25aab58_v1)

### 10.5 与原目标的关系和剩余实施出口

这条路线已经可以写成可执行研究程序：encoder初始化公开状态，完整联合生成律与续值决定可用控制，根NDU与质量约束筛选共享参数更新，实际费用、完成义务和停止进入同一任务。Merton提供动态控制结构；生成模型仍须学习真实多模态联合核和质量含义。当前entropic特例、有限图、固定训练域和真实骨干是不同层次的结果。

| 工作 | 已有证据 | 当前剩余条件 |
|---|---|---|
| 有约束根目标更新 | 新六trial及独立保存结果核验完成，三个seed四门均通过 | 固定外部分布复测、显式期望成本硬约束及更强实际收益；成本来源已核清，原失败与逐点负项保留 |
| 有限全局控制 | 条件证明、12+4参考案例及6图非严格准入通过；独立harness已物化 | 离线构建后实际Native constructor/readback、收费前动作准入与实际模型律 |
| 共享网络与一般NDU | 固定输入和子族有实测，旧负结果保留 | 连续分布误差、一般递归聚合器及真实跨域收益 |
| 完整骨干和四模态 | 依赖链与真实云端失败已追到映射阶段 | 完整checkpoint/文本、官方codec、真实音视频输入输出和联合质量评价 |
| HIA | 局部核、真实格式与部分执行路径已有实测 | 完整owner/费用/回滚接线及端到端收益；语言本身不产生最优策略 |
| 工程合入 | 源码、完整原件及独立原生分支已推送 | 主线差量审阅与适用CI；当前PR保持未合并 |

独立非严格准入已实际完成：H1a2a5598146-d253-16c5f actual0、输出完整持久且双EOF；6图、103节点、195合法动作和199个联合原子全部按原真Q*区间检查，准入146个动作，解决11处旧点值并列，11项固定对照全部通过。所选下界不小于其他合法动作上界足以证明最优，相等不要求唯一；普通区间重叠仍未准入。6个完整案例与所有9件原始输出216,576B已发布，旧v1 unresolved记录保持。CPU12,021,656ns、wall53,197,653ns仅覆盖保存整数核对；0个新Bellman/exp/log/模型/Native调用。全状态政策结论仍以原区间确实包含真Q*和逐节点政策可拼接为条件。[完整新准入结果](native_joint_portfolio_owner_20261222/v3/nonstrict_saved_values_v1/results_v1/README_ZH.md)

当前运行事实另见[V6控制记录](V6_CONTROL_OBSERVATIONS.json)。旧UNKNOWN作业、Kaggle OAuth失败和此前负结果继续保留原身份；没有重放未知任务，没有创建每小时续研自动任务，也没有把时长或局部检查当作全部目标完成。

前一固定91690a的CI读取包含两项已定位失败：base-merge事件中的base仍是a7c6c378，而实时prospective merge的base是8ff72549，身份门按原规则拒绝；Codespell把不可变编码payload和原技术标识当作拼写错误。后者已用既有逐文件/逐字节策略扩展f24e69e4修复，未修改实验原件、扫描器或全局词表；固定f24e69e4的Codespell已实际success，其他门与后继HEAD仍单独观察。详见[V6控制记录](V6_CONTROL_OBSERVATIONS.json)。

## 11. V7：真实五门拒绝、连续模型与Native互操作

### 硬MAC真实实验：六个候选全部拒绝

S1保存成本参考与S2精确有理LP已经实际完成。S2共3个LP、1018次pivot，固定24个步长槽中6个通过保存字值资格、18个保留为代数拒绝。S3随后只对这6个合格候选作完整真实双端点评价；三个seed均未获得五门同时通过的参数。每个候选都通过严格root净CE、平均quality非减与四分之一参考Armijo，却同时违反平均pixel error非增和平均路径MAC非增。下面约值用于阅读；判断使用保存的精确分数和160-bit区间，阈值未改变。

| trial | root CE 增益约值 | mean quality 变化约值 | mean pixel error 变化约值 | mean MAC 变化约值 | 五门接受 |
|---|---:|---:|---:|---:|---|
| 7103/k6 | 1.091127e-10 | 7.440272e-10 | 4.842133e-11 | 9.670166e-11 | 否 |
| 8207/k0 | 5.436272e-9 | 3.119562e-8 | 1.753841e-7 | 4.350898e-7 | 否 |
| 8207/k3 | 7.094028e-10 | 4.342561e-9 | 2.753495e-9 | 7.208419e-9 | 否 |
| 8207/k5 | 1.781283e-10 | 1.097542e-9 | 1.721797e-10 | 4.532946e-10 | 否 |
| 8207/k7 | 4.458049e-11 | 2.751297e-10 | 1.076257e-11 | 2.837420e-11 | 否 |
| 9301/k0 | 5.718357e-9 | 4.649075e-8 | 2.128417e-7 | 1.448552e-7 | 否 |

S3实际子进程0，外层H也actual0、完整持久、双EOF；这表示实验和原件收尾完整，科学候选接受数仍为0。闭合目录共264件、720260587 B，完整收尾wall约518.023 s；注册实际调用6204次、Dense 2359788次、MAC 3972349440，新增reverse API为0，上游4608次reverse继续计账。这些是实际评价工作，不是所选路径的期望MAC，更不是端到端推理加速。根全文读取父RESULT和六份SUMMARY，并核对全部身份。原始264件的完整归档正在制作；当前公开观察不冒充其已全部发布。

原LP最优方向在pixel和cost参考约束上位于零边界；实际存储步仅留下约机器舍入量级的正/负松弛。6个真实MAC增幅都严格大于既有两端q+量化界9600/2^52≈2.13163e−12。因此在已验证的固定前缀成本恒等式下，返回概率本身对应的成本变化已经为正，单纯q+计数舍入不足以解释失败。8207的两项增幅随步长缩小接近二次缩放；该现象支持边界二阶效应，尚不能独立证明参考链导数正确。[完整六行观察、计费和精确比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/912385c3e31e1746cc14c2031225ed01f9936f55/research/ndu_completion_20261219/root_law_bias_hard_mac_20261222/v1/actual_s3_observations_v1/ROOT_OBSERVATIONS.json)

后继方向研究保持五个真实门：对四个非零参考向量g0、g1、g2、−c分别用其精确L1范数归一为v_i，研究max κ，约束v_i·u≥κ、||u||∞≤1。其精确对偶为min_{λ≥0,Σλ=1}||Σλ_i v_i||1；严格正最优值给出共同严格的一阶余量，零值只限定这四个参考的方向几何。零向量需要单独处理。新的LP尚未运行，原八步实验不改写。实际F64网络与新成本参考之间的误差、二阶项及真实端点仍须独立验证，不能由线性余量替代。

### 连续NDU与Merton结构的研究结论

已发布连续状态、Brownian BSDE、HJB及含停止/reset的QVI条件模型，区分一般递归NDU与固定风险参数entropic子族。encoder给出控制所需初始状态/信息，效用从后向目标求出；联合状态必须保存资源、完成义务、公开belief和所有影响未来的历史。固定推理参数与外层训练参数优化分别定义。

修订补齐了两处条件：每次reset费用为正本身不能排除无限可求和的reset，必须增加有限事件/无聚点或统一正下界；随机动作与后继预算承诺须在动作抽样前共同决定，预算期望按物理概率律结算。共享网络可实现性与逐历史oracle差距仍单列，不能用有限Bellman最优直接证明共享大模型全局最优。[连续模型、误差推导与独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5d662bb5e33e8c973719f7c8ec9134fbdad1fc39/research/ndu_completion_20261219/continuous_output_portfolio_20261222/v1)

### Native、完整模型和HIA的实际位置

Native离线metadata v6的prepare、core、state三阶段均实际通过。68件完整原件、全部命令/日志、锁和准入资料已归档，29公开件均正常分支全文/尺寸/SHA/Gitblob核同。core独立编译与六个固定packet的真实constructor/getter读回也通过：109个续值字值、构造器与摘要一致。88件原件已归档、24公开件全部核同。该结果尚未验证完整图模型、真实backend或Native数值误差界。[metadata完整包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d59a093dbe737c0e720c987727e848c726145cc7/research/ndu_completion_20261219/native_joint_portfolio_owner_20261222/v3/native_readback_harness_v1/offline_admission_supervisor_v6/complete_metadata_results_v1) · [core完整包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/45f6f79fa5a9147e23da6319b528f0f825ae7256/research/ndu_completion_20261219/native_joint_portfolio_owner_20261222/v3/native_readback_harness_v1/build_readback_supervisor_v4/core_actual_results_v1)

state/action独立构建实际失败于既定存储采样门：Cargo返回−15、H返回1，最后完成样本6445828436 B、68701文件、13627目录；stage约217.225 s，非超时。该样本不是退出后全树统计，原结果未到Native-after/locks-after。state二进制、seal和六例读回均未获得。完整20件原始失败记录及490行Cargo stderr已发布并核同；旧失败target保留。后继只准备显式debug=0/incremental=false的构建profile，保留feature集合和公开接口，不增加原资源上限。[完整真实失败](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/535c0b299f3c80769e9717649d5a89bacd4101f2/research/ndu_completion_20261219/native_joint_portfolio_owner_20261222/v3/native_readback_harness_v1/build_readback_supervisor_v4/state_failed_results_v1)

完整Omni后继a34任务实际失败于未声明的provider CUDA库路径；5个共享非执行映射已通过。325件完整云端原件与实际成本已经发布，ABI、checkpoint完整加载、READY和真实文本未到达。原release返回2/FIXED_RUNTIME_NOT_FOUND；后来同账号只读inventory显示runtimes=[]，不改写为旧release成功。[完整a34云端证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b571cffba7d989cf6ed30d610bdb80d1f2f32317/research/ndu_completion_20261219/omni_model_payload_20261222/v1/shared_anonymous_v2/a34_actual_results_v1)

精确CUDA候选已发布：只接受固定provider文件与已核官方wheel成员完全相同的字节，保留父目录/文件身份、有限ELF/map与收尾复核。它不扩大SYSTEM_ROOTS，也不证明内存、ABI或模型正确。有限离线资格与新完整profile继续准备；尚无该修订的新云任务或资格成功。[候选与有限资格合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cbdb578a83a0f757b21da09a80b89c832fa64321/research/ndu_completion_20261219/omni_full_checkpoint_distribution_observer_20261222/provider_cuda_copy_v1)

HIA已有有限控制核和历史实测，当前owner/费用/回滚的具体公开接口适配继续推进。连续模型、有限参考、Native互操作与真实四模态能力是分别验收的工作，尚未形成完整四模态大模型训练/推理闭环。[V7实际控制记录](V7_CONTROL_OBSERVATIONS.json)

### 当前剩余阻塞与执行纪律

目前关键出口是带严格余量的可行参数方向、state/action受限独立构建、严格CUDA接纳及完整checkpoint、真实多模态前端/codec/同步联合评价、HIA owner/费用/回滚贯通。旧负项、旧UNKNOWN、Kaggle OAuth未知远端效果和原Rust来源均保留；无未知任务重放，无每小时续研自动任务，无生产参数采用。

本轮直接重读main仍为8ff72549f6972c29fa4466e1b77be918ad353b83。早期全树数量只属于其原审计快照，不能迁移到该main；PR8660保持研究分支交付，未据这些局部结果合并。各新HEAD的CI须独立观察，历史CI成功不继承。
