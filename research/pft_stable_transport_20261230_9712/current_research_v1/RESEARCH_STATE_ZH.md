## Native88 正常派发更新

运输R2已经完成独立终审，原21科学源码175203字节及原阈值不变。最终入口248289 B/SHA297c50a9d08cc2c9dae98011f57b4605a5483f524f25be422f2cb88cdb5cd298已create-only暂存ROG，独立file_info全SHA一致。正常Colab plan已成功，使用原public-ml-600s-work1g-art32m-v1合同。

首次controller execute因部署parser不接受--json而exit2，完整381 B错误已保留；去掉这个参数后继续同一cloud request，并未重放科学任务或更改source。目前修正后的controller仍在运行，实际模型次数、cloud终态和结果收取尚未观察。后续必须读取原身份的终态、完整日志与artifact，不能把静态通过、plan或启动记为native结果。

[精确派发记录](../native88_colab_transport_v2/NORMAL_DISPATCH_OBSERVATION_V1.json)、[R2入口与协议](../native88_colab_transport_v2/TRANSPORT_PROTOCOL_V2_ZH.md)、[独立终审](../native88_colab_transport_static_peer_v2/R2_FINAL_STATIC_PEER_ZH.md)。较早的准备状态保持为对应时刻记录，以此新增派发观察为准。

# 当前研究状态：teacher、归约深度与 Colab 接线

## 本次新增结果

固定 h=8 的归约合同下，192/192 个保护项满足原阈值 1/5000，共同最大准入深度为48。原 h≤128 的0/192保持原值。新结论要求parent和candidate两个实际点积均满足FP32图/精度合同，尚不是Torch/HIA原生验证。

Teacher迁移唯一执行得到12/12严格正margin下界与四条条件性EOS链；原margin≥1充分门仍0/12。共同父锚、hidden、outside、解码状态和正常完成仍是外部条件。全部逐项见证、原结果、费用范围和独立审阅均已保存。

- [h8理论](../joint76_rounding_depth_v1/THEORY_V1_ZH.md)、[h8实际](../joint76_rounding_depth_v1/actual_v1/ACTUAL_RESULTS_V1_ZH.md)
- [teacher实际](../joint76_teacher_margin_transfer_v1/actual_v1/ACTUAL_RESULTS_V1_ZH.md)
- [HIA接线审计](../hia_balanced128_fp32_bridge_static_v1/HIA_BALANCED128_FP32_BRIDGE_STATIC_REVIEW_V1_ZH.md)
- [父基线恢复](../joint76_native_public_inputs_v1/README.md)

h8调用完成5172主要动作、912既有整数解析，raw88734 B/SHA91f1a5b30909a0f9c898aae5beb38473b9573d20c35eb66bfe4648095c0911f4。Teacher调用146主要动作，raw30215 B/SHA3bb630e87d619f5c6f487aba3670fc168f56185383128472e5b5e77065119b7c。二者均无新model、solver、dot或NPZ；Date.now分别140ms/668ms，CPU/RSS均null，不能当完整进程加速比。

## 当前执行条件

本地执行器已经恢复。ROG正常hepta-compute、Colab/Kaggle入口已定位，--help实际成功；协调线程后续另做一次正常Colab readiness。只读入口报告中的evaluate=0是其较早快照，readiness也不等于新任务已分配或运行。

PARENT_NEW32.npz已按原字节恢复并推送a732f142957284c691ca03f1a6ee24aef2d876a9：6456106 B/SHA1d771654b9207b8e17618354ee55a37243167324dc8c0dd7f64f20110da6e112。99成功区块与全成员身份均核验；无NPZ解码、重算hidden/logits或重跑旧模型。这32点仍是曝光数据。正常Colab获取将再核完整公共HTTP字节。

新native88固定为21科学源175203 B、9输入、最多88 forward/680 positions，覆盖teacher、两组保护和含EOS自由生成。运输V1的超限回执丢原文、文件失败连带丢stdout两项缺陷正在执行前修复；原科学源码及阈值不变。当前新native模型调用为0。旧成功checkpoint获取和早期UNKNOWN是不同任务；后者身份/终态不改，新任务如重新获取模型需独立计费。

## HIA与剩余阻断

所读固定manifest/backend和完整54-opcode registry没有FP32/F64乘加及FP环境语义；其独立native refinement未覆盖一般borrowed-buffer浮点整图。这是所读版本结论，不代表未审别版本。HIA的Core、资源/借用、字节身份与执行链有用；旧WSP Q28整数求解不能替代FP32证明。

| 问题 | 尚需完成 |
| --- | --- |
| joint76真实模型行为 | 正常Colab native88完整输出、保护、margin、生成/EOS与费用 |
| 单位margin稳健性 | 保持≥1验收门，构造设计余量并验证 |
| 新任务/泛化 | 独立新留出、真实收益和长期回归 |
| HIA FP32 | 数值原语、机器图、FP环境、精度与性能 |
| 多运营商Cell | 真实packet、共同父版本、通信/失败成本和质量接受 |
| 活跃权重闭环 | 发布、消费、切换、回滚及恢复实测 |
| 非线性全模型 | 真实导数/余项/误差界及完整任务结果 |

一般有限文本输入/输出仍不能唯一恢复任意历史全权重。已闭合的是明确条件下的最小编辑及受限两参数反演。原阈值、失败和不同证据层均保留；未创建小时续研任务，没有证明全部blocker闭合或持续运行满二十小时。

## Margin reserve 的新符号构造

[完整证明](../teacher_margin_reserve_v1/TEACHER_MARGIN_RESERVE_WITH_STORAGE_AND_DOT_ERROR_V1_ZH.md)及[Root独立审阅](../teacher_margin_reserve_v1/ROOT_INDEPENDENT_THEORY_REVIEW_V1_ZH.md)已完成。Reserve必须逐前缀只抬高目标行，方向同时满足Delta1 K=0、Delta1 H=T。证明给出range充要条件、最小范数方向、RNE及两侧dot的a+b rho包围、原margin≥1的逐竞争者充分式。保护误差另给rho上界，须与teacher下界共同满足；理想保护为零不代表舍入误差为零。

没有从当前数据选择最优rho或执行新候选。下一份实现预先指定rho=1/512作为设计候选，保持原margin≥1和保护1/5000；该值尚无数值可行或native通过结论。旧native88源不修改。能量交叉项可能为负，空的充分区间也不证明整个权重空间无解。

## 前一发布的研究记录（历史快照）

以下全文保留76ce7380发布时的状态。“当前”、环境故障和待执行措辞均指该历史时点，以本文上方新增状态为准。既有数学和原始结果继续有效；新结果不覆盖旧失败。


本文件跟踪固定源与已观察结果。原研究目标是从输入/目标行为构造权重，并形成可接受、可组合、有实际收益的 Hepta Cell 编辑过程。目录枚举、源码审阅、有限数值结果与完整系统运行分别计数。

## 已完成的推进

- **论文接线已合入**：hepta-papers 的 journal/jmlr 提交 [2492b603](https://github.com/TrillionniumFoundation/hepta-papers/commit/2492b603c3731dd0de75b9986ae7cf504d490770)。固定基稿 56a5046e 的全部 33 份 TeX 引用闭包（248576 B）由独立审阅者全文阅读。Root 全文复核框架、分析、场几何和新增附录；新增共享静态路径兼容性、固定 body 保护 head 的两项命题及完整证明。标题、已有定理与实验不改。未执行 TeX 编译；catalog CI 不等于 PDF 编译。
- **Cell 逆编译已实际往返**：[fafbdcff](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fafbdcff5d93a502ffffc69b566271328d3b1db3)。已知观测律与可设计 eta/r 的内部解域内，从置信边界与期望时长构造参数；4 正例走原前向求解器、4 拒绝例、328/328 检查通过。最大记录误差 1.5543122344752192e-15，源前后相同；完整结果与外层退出/资源记录已保存。
- **事件梯度已实际有限验收**：[abdafb03](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/abdafb036ed99148a52b5f57a406fba2cbac88c7)。18 组、174/174 检查、12 完整返回与8预期拒绝，涵盖矩形 reset、移动 guard、running/junction cost 与 h/r 梯度。给定事件 jet 的实现通过。原 Phase flow 的 hodograph 事件定位、reset、余段 forward/reverse 也已实际运行一次：7轨迹、16积分、5既有exact API，终态 numerically_passed。完整外层终态与37519 B科学stdout已逐字回收、核对原SHA256并随本轮提交保存。16维forward/reverse最大差8.193445921733655e-13；3类预声明差分误差均小于1.07e-9。
- **精确联合保护源已发布**：[7dd45d79](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7dd45d79122ae19cdd0793598ee369973e0c912a)。保留原44列固定 D，加入32个已曝光点的精确父分数保护，形成3行共228条等式。未修改旧 solver；六批 GA=E 和一次 Schur 求解，成功须同时直接验等式、共同 dual 与能量；不相容须实际物理零向量。源码/理论已审，唯一实际执行已 completed_compatible：joint rank76、Schur rank32，全部228等式通过，共同dual与能量直接检查通过。总半能量0.4889282325638791357199673585176999989279，新增半能量0.2114884011335832633934543815688452400301。11份完整原始产物已回收，含2778927 B精确见证；SHA256与原终态一致。新增实际F32转换也已完成，192/192保护残差及充分界均通过预设1/5000门。

## 从原目标到可解问题

PFT 原稿的初态包含参数、优化器记忆、上下文；采样律、动力学和终端成本也须指定。token prompt 与答案给出的是网络响应约束。FBSDE 的适应过程存在唯一，不能直接用作未知历史权重的可识别性定理。

共享静态参数的构造有明确入口。对已给完整轨迹与参数线性场，令 A z=(B_i z)_i、Gamma=A* A、c=A* v，则共同实现的必要充分条件为 ||v||²−cᵀGamma†c=0。满足时 Gamma†c 是最小范数代表。未知轨迹和一般非线性网络仍要联合求解，切模型仍要控制非线性余项。

固定 untied head 和 body 后，X=[K,H]、B=[0,D]、G=XᵀX；共同可达当且仅当 B=B G†G，可达时 DeltaW*=B G†Xᵀ。这给出一个指定父模型与 metric 下的最小编辑。物理 Cell 必须共享同一 Gram 和 multiplier；把各自完整目标的局部编辑相加通常错误。完整 SPD metric 的跨块项也必须保留。

## 历史阻断状态

| 问题 | 当前证据 | 仍需闭合的部分 |
| --- | --- | --- |
| 历史全权重唯一反演 | 一般命题被线性反例及适用架构的 gauge 对称性排除；可构造编辑已有精确子问题 | 约定参数化、观测、先验和可实现目标，不能把最小代表称历史真值 |
| 原44列精确 head | a70d423 的实际 Colab 解，rank44、264项原/修复等式验证，剩252维仿射自由度 | 扩充真实保护范围与任务收益 |
| 新32点共同保护 | 实际rank76/Schur32，228等式、共同dual、增量正交直接通过；7次solve；完整raw已回收并保存 | native实际生成与新留出任务 |
| 存储后的权重 | 新联合候选384词RNE已实际完成；228严格等式均非零，192/192保护及half-ulp充分界通过1/5000；完整1536 B候选已保存 | native计算误差、完整词表间隔、实际生成与EOS |
| 已曝光点保持 | 旧候选新增32点严格联合门0/32、argmax31/32；新联合候选在该集96项存储残差最大2.477142676941303e-7 | 新候选native复核；使用过的32点不能当新的留出 |
| Cell stopped belief | 已知法则下4个逆编译目标原前向复核通过 | 一般观测律、共享参数、多 Cell 真实策略收益 |
| HCSN reset | 单事件174检查通过；原Phase实际7轨迹/16积分/5exact API通过声明数值门，完整raw和误差已读；Brownian reset价值/梯度证明已独立终审 | 一般多事件/随机模型接线与真实策略收益 |
| HIA效率 | 本线程raw-F64 bank4完整路径约为Python的1.51/1.45倍；另一路R4已报告真实161×10 HIA求解及4993预测零分歧，Root已读其固定方法/结果 | 按工作负载区分，完整循环、验证成本及生产速度仍需实测 |
| 去中心化 | 共同统计量和物理坐标分块公式明确；现有数值块计算是单进程 | 多运营商实际执行、共同父版本、异步冲突、通信/失败成本及跨源保持 |
| 活跃模型闭环 | Runtime有inactive artifact持久化/恢复程序；Chain读取的边界仍有HOLD/DENY | 质量接受、活跃父版本切换、消费、回滚与长期收益的真实闭环 |

## 相关仓库阅读边界

论文阅读针对 journal/jmlr 的实际引用正文，不用 main 目录历史 concept_only 标签代替。hepta-private-ci 的本线程实际结果全部绑定明确源码、输入和提交。Hepta / hepta-runtime / HeptaTorch / heptatrader / Trillionnium-Chain 的跨仓记录见已读 R9 审计与指定源码；其中目录/差异清单不是每份程序全文审计。Runtime 的 weight_artifact.py 已全文读，Chain的模型准备、adoption、consumer、learning scope/completion指定文件已读；这些文件不等于整链实际训练完成。

跨仓原始索引：[R9](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d433261df0bea0d0e1925f4f17f812e227e9569/research/pft_inverse_boundary_20261231_debb7f791085/audit_increment_r9/PFT_HEPTA_RESEARCH_AUDIT_R9_ZH.md)。每个提交是固定观察点，后续别的线程可继续修改仓库。

## WSP 方法对照

Root 已打开原作者博客与两个作者预印本。原 WSP 的局部机制修复已有作者报告，跨任务研究的16条轨迹有6条最终保留原权重；WeightCode强调保存可重新构造更新的程序，并对标签求解、有限差分规定单独协议。它们支持继续研究可诊断、可重放、可接受的编辑程序，不能代替本项目的原始运行证据。

- 原作者博客（作者报告，非本线程复现）：https://rikiyat.github.io/blog/weight-space-programming/
- 作者预印本（作者报告，非本线程复现）：https://arxiv.org/html/2611.09382v1
- 作者预印本及其主协议边界：https://arxiv.org/html/2611.25476v2

本线程的固定目标线性求解与 WeightCode 主协议排除的标签驱动求解，需要按不同任务合同解释；此处未向投稿论文新增这些预印本引用。成本需累计编辑器、feature forward、搜索、验证、存储、通信和失败部分；缓存后的增量代价与第一次取得特征的代价分别报告。

## 新的证明与固定接线

[token_observation_identifiability_v1](../token_observation_identifiability_v1/TOKEN_OBSERVATION_IDENTIFIABILITY_V1_ZH.md)证明：有限正间隔 greedy 观测，在明确停止判定稳定的连续参数邻域中具有相同输出；softmax有限样本正支持不等于分布不可识别；显式FBSDE未知drift反例说明正向唯一性不能代替系数反演。独立审阅发现的停止规则量词已经补齐并终审通过。

[hcsn_phase_event_bridge_v1](../hcsn_phase_event_bridge_v1/THEORY_SCOPE_V1_ZH.md)包含原Phase4非线性向量场的hodograph首次事件、reset、余段积分与16参数forward/reverse梯度接线。独立全文阅读14文件109758 B，原8依赖不改；唯一实际执行已完成7轨迹/16积分/5既有exact API；科学flow调用3384次。完整子进程CPU19.929082秒、wall22.755090674秒、RSS58724 KiB、exit0。源/解释器/包元数据前后身份相同。完整科学stdout已回收并入库。16维forward/reverse最大差8.193445921733655e-13；固定差分步2^-14下，物理14维最大误差1.837096481882572e-10、阈值2.4169977130839015e-10、reset1.0627516644490242e-9。遗漏时钟项产生1.1938464930365655的差异。这里是固定参数实例的数值门通过，不是整个参数域的数值区间证明。

[joint_schur_actual_v1/stored_f32_bridge_v1](../joint_schur_actual_v1/stored_f32_bridge_v1/STORED_F32_JOINT76_BRIDGE_V1_ZH.md)的条件性RNE与残差实现已接入实际数据。I/O adapter静态审阅拦截metadata float序列化错误，最小R1修复和终审完成后唯一实际执行已退出0；384个绝对F32权重、228个残差、192个保护门完整保留。新加入保护最大绝对残差2.477142676941303e-7；全部192保护满足1/5000。存储半能量0.48892823488103215，理想半能量0.4889282325638792；因为存储点严格等式不成立，有符号差2.317153059232597e-9不作为严格可行最优性间隙。CPU1.226292秒、wall1.388938901秒、RSS27572 KiB，0次模型forward/solver/NPZ。实际二进制1536 B已保存，尚未安装到活跃模型。

## 历史执行事实

belief与给定event jet的实际结果已完成并推送。HeptaRuntime先前出现tunnel_client_not_seen；本轮最新host_list/effective_config已恢复，x230通过authenticated healthy的只读检查（SSH往返45.191084毫秒）。本地执行器最新仍为HTTP502。本地Python3.13.5、NumPy2.2.4、SciPy1.15.3及固定源/归档核验后，Schur和Phase各唯一执行一次并已完整退出。Schur直接子进程CPU102.244455秒、wall133.41996437秒、RSS34080 KiB；Phase直接子进程CPU19.929082秒、wall22.755090674秒、RSS58724 KiB。父进程成本仅有截止记录，不冒称完整服务费用。历史只读回收曾在exec-server HTTP502处失败；环境恢复后全量23份raw已成功回收并随本轮提交入库，Schur和Phase未重跑。新增F32后处理唯一执行成功。新的native环境只读检查发现本地无Torch/Transformers及固定checkpoint；原Colab运行的约606 MiB RSS也说明不能沿用纯整数后处理的512 MiB限制。GitHub Actions备用入口未推送workflow、未触发科学。

没有把旧UNKNOWN改名重跑，没有小时续研任务。源码准备不等于结果通过；没有证明20小时持续执行或所有blocker闭合。

## 扩散 reset 的解析闭合

[diffusion_reset_value_gradient_v1](../diffusion_reset_value_gradient_v1/DIFFUSION_RESET_VALUE_AND_GRADIENT_V1_ZH.md)给出常系数 Brownian 上阈值首达、严格内点reset、无限期折现的完整价值与参数梯度。正根 k 满足 sigma² k²/2 + mu k = rho，价值 V(x)=ell/rho+kappa exp(k(x-h))/(1-exp(k(r-h)))。证明处理永不触发、非爆炸、有符号成本、有界PDE解唯一性和移动边界链。固定rho下不同mu/sigma可有完全相同的价值族，不能把正向解唯一偷换成未知law唯一。Root及独立全文数学审阅通过；未做扩散模拟，没有把ODE的1/gamma路径盐跃套到Brownian样本路径。

完整实际结果、逐项误差和费用见 [ACTUAL_RESULTS_V2_ZH.md](../actual_retention_v1/ACTUAL_RESULTS_V2_ZH.md)，23份原文件身份见 [ACTUAL_RESULTS_INDEX_V2.json](../actual_retention_v1/ACTUAL_RESULTS_INDEX_V2.json)。下一步推进存储候选的native logits/greedy/EOS、同版本分块合并协议及新的留出任务；已完成数学求解保留原产物，不重复执行。

## 双折现识别与非线性端点：新增的两个正面条件结论

[双折现全文](../brownian_two_discount_identification_v1/TWO_DISCOUNT_IDENTIFICATION_V1_ZH.md)及[独立终审](../brownian_two_discount_static_peer_v1/BROWNIAN_TWO_DISCOUNT_FINAL_STATIC_PEER_V1_ZH.md)已完成。对共同常系数 Brownian law、已知几何/成本、两份无条件期望观测，价值先通过严格单调映射取得两个正根。记 \(0<\rho_1<\rho_2\)，共同正方差模型存在且唯一当且仅当
\[
1<k_2/k_1<\rho_2/\rho_1.
\]
此时
\[
v=\frac{2(\rho_2/k_2-\rho_1/k_1)}{k_2-k_1},\qquad
\mu=\frac{(\rho_1/k_1)k_2-(\rho_2/k_2)k_1}{k_2-k_1}.
\]
全文给出显式根括界、精确有限扰动恒等式、保守参数盒、近折现率病态与已知加性漂移干预。条件于命中而舍弃未命中质量，可以抹去漂移符号；该反例已明确证明。这个结果识别已知形式中的两个常数，依赖规定的无条件观测，不扩展为任意未知参数场或有限LLM输出的历史权重识别。

[冻结右逆的非线性端点全文](../nonlinear_chord_reachability_v1/FROZEN_RIGHT_INVERSE_CHORD_REACHABILITY_V1_ZH.md)及[独立终审](../nonlinear_chord_reachability_static_peer_v1/NONLINEAR_CHORD_FULL_STATIC_PEER_V1_ZH.md)也已完成。给定固定 \(C^1\) 端点映射、参数球内已验证的Jacobian Lipschitz界 \(L\)、冻结近似右逆 \(R\)，设 \(\beta=\|R\|,\delta=\|J_0R-I\|<1,\alpha=L\beta^2,\eta=\|b\|\)。若
\[
\beta r\le d,\qquad \eta+\delta r+\alpha r^2/2\le r,\qquad q=\delta+\alpha r<1,
\]
则冻结像集 \(\theta_0+R B_r\) 内存在唯一目标端点，chord迭代以 \(q\) 收敛；首步残差不超过 \(\delta\eta+\alpha\eta^2/2\)。全空间参数唯一性、全空间非线性最小范数均不由此推出，文中有精确反例。

对于同版本完整旧向量的覆盖式更新，延迟至多 \(D\)、绝对oracle误差至多 \(\varepsilon\)，还需增强自映射加上 \(\varepsilon\)。正确通用误差界为
\[
e_n\le c+q^{\lceil n/(D+1)\rceil}(e_0-c)_+,\qquad c=\varepsilon/(1-q).
\]
混合历史分量或“当前点加旧残差”有失效反例，因此Cell实现必须绑定完整版本，不能仅用每个分量的时间戳代替共同状态。上述证明仍需实际取得导数界、右逆、完整oracle/存储误差，并计入构造和每次forward费用。

[原生接线的已读源码与资源缺口](../joint76_native_readiness_v1/NATIVE_READONLY_DISCOVERY_V1_ZH.md)固定11份旧实际源。最小新候选验证上限为88次forward、680个token positions，teacher12、旧保护32、新曝光保护32及4条真实greedy含EOS；候选直接读取本轮1536 B，不重新求解、取整、分词或重跑旧父forward。旧完整结果包不含checkpoint。当前还需固定模型、合格执行环境及新32父基线原F32值；准备接口不计为原生验收通过。

## 三份实现完成独立静态审阅

[同版本物理分块实现](../joint76_physical_replay_v1/PROTOCOL_V1_ZH.md)已经具备prepare、四个generate和完整merge接口；[独立审阅](../joint76_physical_replay_static_peer_v1/INDEPENDENT_STATIC_REVIEW_V1_ZH.md)接受数学与原始字段接线。共同乘子在物理坐标分块，merge从收到的绝对候选减父行，独立重算响应和能量，强制4/4同版本完整集合。源码预计178560次受检有理操作、20224个F32解码词；这些是静态计数，当前没有实际packet或多机执行。完整wire的保守留存上界44.125MiB，拟定50MiB总留存不能套用旧art32MiB profile；外层仍须落实资源和逐消息原字节保存。

[无条件Laplace严格区间核](../brownian_laplace_interval_core_v1/THEORY_AND_PROTOCOL_V1_ZH.md)及[独立审阅](../brownian_laplace_interval_peer_v1/INDEPENDENT_STATIC_PEER_V1_ZH.md)已完成。五次固定96项atanh级数在每步2^256网格向外取整，另用严格解析尾界，参数盒再以准确有理运算和两次isqrt包围。3976是显式Work上界，解析dyadic例的人工预计为3972。not_established仅说明这一充分包围没有建立，不等于整个观测盒无可行law。原Python仍未执行；独立V8移植与九例R2检查器已经实际唯一执行，9/9案例、78/78断言通过，完整93556 B结果和独立留存审阅已保存。

[直接QR入口R2](../direct_qr_candidate_v1/PROTOCOL_V1_ZH.md)已修复目标hex字串解析、owned child异常清理、终态费用保留、有界读取及部分科学步骤计数。[R2终审](../direct_qr_candidate_static_peer_v1/R2_FINAL_STATIC_ACCEPTANCE_ZH.md)接受四项修复；旧初审原件保留。当前本地执行器offline，因此SciPy QR尚未启动。独立V8 Householder已通过静态审阅并实际唯一执行，384词与精确RNE逐字相同；SciPy仍未执行。两条路径均不替代native/EOS验证。

## 新的实际QR结果与原生入口

[一次V8 Householder实际结果](../v8_householder_candidate_v1/ACTUAL_RESULTS_V1_ZH.md)已完成：独立76步列主元反射、三右端前代及逆序Q作用，构造的384词F32与原精确RNE全部逐字相同，SHA256为3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7。浮点未存储Delta的228个残差最大1.9539925233402755e-14，浮点半能量0.48892823256387985。完整raw21270 B、两份候选二进制及source/调用记录已经保存。显式算术1941320次与独立手计一致。Date.now入口观察590毫秒、工具wall约0.7秒，CPU/RSS不可得，不与完整Schur执行费用计算速度比。相同输入/字节允许继承192条原存储保护门，但原存储严格等式仍非零，native/EOS仍待实际验证。

[原生88入口](../joint76_native_validation_v1/README_ZH.md)与[独立终审](../joint_native88_static_peer_v1/NATIVE88_FINAL_STATIC_PEER_V1_ZH.md)已完成，21件175203 B、20个freeze项全部匹配。入口检查9件固定资产，旧父new32 NPZ只解一次三数组；一个模型、一个既有候选、最多88 forward/680 positions。原始source-only状态保留，固定checkpoint、父new32 NPZ的受控恢复及锁定运行环境仍须完成；ROG只读核查已重新定位原完整结果归档，当前0原生新调用。元数据上限不含stdout/stderr，两日志另有门并计入24MiB总产物。

[Runtime和跨WSP增量审计](../runtime_wsp_cross_audit_v1/RUNTIME_AND_WSP_CROSS_AUDIT_ZH.md)补充了完整读过的Rust cohort、F64参数owner及16MiB F32研究发布器。相同head的四块须先merge为一个tensor的384个元素，不能用四个同名cohort成员分片。已有artifact原子发布明确不修改incumbent、不评估行为；活跃消费侧的质量、版本和回滚仍是独立接线。审计也纳入另一条WSP的R4原生求解正结果与目标优化结果，严格保留其历史曝光数据、回归、验证成本和P2尚未执行的范围。


## 双折现严格区间的实际闭合

[九例完整结果](../brownian_laplace_v8_actual_v1/ACTUAL_RESULTS_V1_ZH.md)、[原始JSON](../brownian_laplace_v8_actual_v1/RESULTS.private.json)及[独立留存附录](../brownian_laplace_v8_static_peer_v1/ACTUAL_RETENTION_APPENDIX_V1_ZH.md)已保存。固定rho=(1,3)、distance=1，生产采用96项atanh与256-bit向外dyadic，独立参照采用1024项ordinary-log严格余项；两个ln参照不复用生产数学辅助。

唯一实际调用完成9个预定案例：三个enclosed分别为ln2正漂移、ln3正漂移、ln2负漂移；两个not_established保留完整partial；四个无效输入按原理由拒绝。三个完整参照盒均被生产盒包含，负漂移输出上界严格为负。78/78检查通过，错误列表为空。生产主要Work19800、25个级数/2400项/20范围缩减/6 isqrt；独立参照主要算术6192、2个log级数共2048项。第9只复用ln2缓存，未新增或重做级数。

完整原始结果93556 B、SHA256 9e44f141a236c02b187cdba458a29560fb0d3b3db0c22c71c14a4b0a023ec683；原件与Git逐字读回一致。Date.now入口观察802毫秒，工具wall约1.0秒，CPU/RSS为null。独立188项留存/结构核对没有重算科学结果。R2执行前修复唯一的意外正常返回记录缺口，所有案例、精度、预算保持原声明。33件全部源码/历史/审阅/实际原件及预算清单合计339048 B，低于预设512KiB；完整result及其余留存也分别低于256KiB。

这一实现闭合共同常系数、已知几何、无条件连续首达Laplace的两参数区间反演。它不构造观测置信区间，也不使任意LLM有限文本输入输出成为唯一历史权重。原Python八例草案完整保留为未执行历史；其不同失败记录路径仍需单独复核，不借V8运行推断Python通过。

## 条件FP32误差的实际限制

[固定点积界实际结果](../joint76_conditional_fp32_dot_bound_v1/actual_v1/ACTUAL_RESULTS_V1_ZH.md)复用原228残差，只新计算两份绝对乘积和。唯一调用返回not_established：原192个保护充分门0项通过；456项联合防overflow门全过，原输入非零subnormal为0。最大保护界约0.000531908364，原门仍为0.0002；teacher增量界最大约0.000484142096。完整62901 B结果、固定源、逐项分子、全部trace及独立审阅已保存。

这项统一界允许最多128层舍入的任意合规加和树，其保守误差尚不能证明保护门。原存储残差192/192通过仍成立，实际native尚未运行。源、阈值、候选都没有因结果改动。主要算术118757、F32词10496、继承R228；新模型/solver/RNE/旧残差重算/NPZ均0。Date.now352毫秒、工具约0.4秒、CPU/RSSnull。后续直接从已有S/R求固定归约深度预算，并将teacher界与旧完整词表margin作条件迁移；这些各自需要明确的新合同和实际实现证据。
