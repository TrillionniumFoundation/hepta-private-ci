# 固定 dc6 主线增量与 HCSN 反射网络审阅

日期：2026-12-21，America/New_York。

## 1. 固定版本与读取范围

本审阅固定 `dc6deeb06c42da6d304a80c97817fe3ef43f577a`，相对前次 `6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f` 前进 88 个提交。完整根树 56 个入口只有 `research`、`tools` 变化；`codex-rs` 仍为 `72e4b67887554cc41f7750496b1edd9687cde22c`，AGENTS、justfile 和构建入口未变。这不表示研究目录中的独立原生程序没有新增代码，也不表示交付分支的 §9A/§9B 已合并主线。

| 完整递归树 | 前次 blobs | 本次 blobs | 新增或变化 blobs | 删除 |
|---|---:|---:|---:|---:|
| research | 1,771 | 2,268 | 500 | 0 |
| tools | 592 | 688 | 97 | 0 |

两侧完整树、差异和冻结 commit 保存在 `inventory/`。GitHub compare 文件列表截断在 300，未被当作全量目录。

Root 全文读取并原字保存 15 份 HCSN 来源，包括研究总报告、反射资格报告、完整网络协议/执行收据/保存审计、TRAINABILITY、直接编辑误差推导和云入口状态。每份文件以固定 Git blob、长度、SHA256 校验。这里是协议、数学与原实验记录深审，并非逐行审阅新增 597 个 blob；没有重新编译、执行旧模型或独立重算原 ZIP 的全部梯度。

## 2. 新反射 profile 已有真实全参数 BP 微调

旧 absorbing-profile 允许上边界永久 escape；新 profile 改为反射，保留下界首达、延迟 FIFO、固定绝对 reset、连续边界输入和旧时刻 cell 通信。新模型身份与旧失败实验分开。

网络为 8 个 cell、76 个 body 与 90 个 head 参数。保存记录给出 750 项整网导数比较和 134 项局部比较通过，最大 scaled 误差约 `5.418e-9`、`4.584e-10`。750 项包括 166 参数两档差分共 332 项、400 个输入坐标、16 个 B3 节点和两个混合方向；不是独立任务样本。物理常数、网格、不应期均固定。[原结果](sources/tools/hcsn/reflected_network_20261221/RESULT_REPORT.md)

固定 24 步、每批 32 例、SGD 步长 0.01 后，完整 166 参数都有实际更新。768 个不同例来自原训练材料，fit 256 是训练子集；development 1,495 已曝光，正式 test 未读。初始化是已训练 absorbing 参数的数值 warm start，不能称从头学习新表示。

| 面板 | 初始 CE | 最终 CE | 初始正确数 | 最终正确数 |
|---|---:|---:|---:|---:|
| fit 256 | 0.8309671710 | 0.8280917655 | 195 | **194** |
| 已曝光 development 1,495 | 0.8831609066 | 0.8798503951 | 1,135 | **1,138** |

终点事先固定，没有按 development 选 checkpoint。结果支持完整反向与真实更新链；单次 warm-start 微调、多对三例，尚不证明独立泛化或强基线下的架构优势。[协议](sources/tools/hcsn/reflected_network_20261221/EXECUTION_PROTOCOL.json)、[收据](sources/tools/hcsn/reflected_network_20261221/EXECUTION.json)

原保存审计重建 3,984 个更新坐标与 3,502 行评价 logits。development 的 26 个预测改变含 11 个改对、8 个改错、7 个错误类别变化。其 4,680 项是复合检查。差分 +/- 原始输出及后续 batch 逐例完整轨迹未全部保存，所以原审计没有独立重新计算所有训练梯度；Root 此次也没有把它计为新运行。[审计范围](sources/tools/hcsn/reflected_network_20261221/SAVED_RESULTS_AUDIT.md)

## 3. 成本与旧实验的区别

| 不重叠阶段 | wall 秒 | CPU 秒 |
|---|---:|---:|
| 资格程序编译 | 11.803681250 | 15.725742 |
| 资格运行 | 12.614224768 | 8.158423 |
| 训练程序编译 | 9.698534005 | 12.699583 |
| pilot 执行窗口 | 15.642069469 | 13.878453 |
| 合计 | 49.758509492 | 50.462201 |

executor 连归档为 56.313383415 秒；format 的独立 5.883285541 秒在 executor 外。native 训练 3.428742760 秒嵌在 pilot 中，不能再次相加。资格与 pilot 合计 5,775 个整网 forward、770 个 VJP、61,536 个反向时间步；局部概率律资格另计。warm-start 的既有训练费用不在这些窗口中，未知累计费用不能记零。

旧三路线只更新四个 body 坐标，旧 upper32 BP 使用同 256 例循环三遍，新 pilot 用 768 个不同例各一次。模型、数据和可编辑维数都不同，不能用这些秒数直接比较优化器。旧 v2/v3/v4 的拒绝、fit 改善和 development 退化全部保留。

## 4. 概率律与可训练性条件

反射 scalar/boundary 有 1,422 项预设资格，原保存审计另有 27,834 项一致性检查。40 active 格点的长期率约 `0.70422535 / 0.98039216 / 1.61290323`，对应连续值 `0.71428571 / 1 / 1.66666667`，并不相等。细网格来自独立 oracle，native 仍固定 40+8。[原报告](sources/tools/hcsn/reflected_boundary_20261221/RESULT_REPORT.md)

4,096 步时变边界跨 96 次 B3 区间，最大质量误差约 `7.54e-14`、escape 为零；独立 moving-reference 末向量未保存，原审计没有重建该比较。两轮编译/资格总 wall 19.11645 秒，包括科学程序启动前的转义括号编译失败。此项零任务训练。

TRAINABILITY 证明的是解析场及固定有限网格/有限时域下的 C2 条件与完整反向时序。native 的近边界 P24/Taylor 分支存在允许区间内切点，实数截断差虽小，也不能把实际分段程序称为严格全局 C2；Taylor 余项不是 IEEE/libm 或整网舍入包络。

反向覆盖反射上壁返回、FIFO、初始 deposit、新边界 reset、相位/增益、旧帧耦合与 mean/final head。质量守恒不保证梯度收缩；非负 Jacobian 比较矩阵的积可以增长，reset 常数含 `3/(2 dx)`，不提供网格细化下一致界。固定边界单 cell 稳态导数不能代替有限时域整网信用分配。[可训练性](sources/tools/hcsn/reflected_network_20261221/TRAINABILITY.md)

总报告另列固定环境单 cell QVI、固定物理上壁成本—边界关系及渐近证明。Root 此次读取总报告和引用身份，没有逐行独立复核那三份完整新证明，故不把它们称为本任务已证明的时变耦合网络全局最优性。[总报告](sources/research/hcsn_audit_20261221/RESEARCH_REPORT_ZH.md)

## 5. 同条件 direct/BP 比较仍为冻结请求

matched comparison 已准备同一 reflected profile、warm start、24×32 数据调度、upper32 编辑空间，其余 134 参数冻结。三臂为 projected BP search、reachable target/forced-law/ridge direct search 和 plain BP。两个 search 臂预声明八个倍率、相同无穷范数 0.01 cap，以及 batch CE 下降/正确数不减门，不按 development 选模。[协议](sources/tools/hcsn/reflected_comparison_20261221/README.md)

直接臂无 body VJP/JVP，但仍用输出 CE 解析梯度和真实自由前向反馈。BP 臂先算完整 166 参数 VJP 再投影 upper32，当前费用不是优化过的 32 维 BP 下界。相同查询预算与相同 wall/CPU 是不同口径，plain BP 查询数也不同。

固定 `CLOUD_REQUEST_IDENTITY.json` 明确 `scientific_execution_started=false`，没有三臂训练结果。请求和准备回执不是运行结果。[请求身份](sources/tools/hcsn/reflected_comparison_20261221/CLOUD_REQUEST_IDENTITY.json)

目标相对 KL 推导提供了更好的自由实现误差门。Root 在另一个标识明确的诊断中将它应用于旧 absorbing-v3 保存行；这不是新 reflected comparison，也没有改变原四候选拒绝。[上游误差界](sources/tools/hcsn/reflected_comparison_20261221/DIRECT_REALIZATION_BOUND.md)

## 6. Colab 历史成功与释放缺口

原 hepta-runtime compute-router 在 Colab CPU 实际完成一次 metadata 探测，取回 998 B 产物，SHA256 `62612fd6e4d43533eb79a0a53dd0342dd44fb85844d1902e16b743eb18b8a33d`。环境 x86_64 Xeon、glibc 2.39、Python 3.13.18，可固定单核，没有 Rust。零模型/训练，主体约 0.264875 秒。

前两次回收遇锁，第三次核验输出；释放及同原请求协调返回 `FIXED_RUNTIME_NOT_FOUND`。正式终态确认 compute_succeeded/cloud_execution_stopped，release 未确认，不能写成完全 COLLECTED。这里未重投探测、修改锁或 owner 登记。[metadata 报告](sources/tools/hcsn/reflected_comparison_20261221/CLOUD_METADATA_REPORT.md)、[回执](sources/tools/hcsn/reflected_comparison_20261221/CLOUD_METADATA_RECEIPT.json)

官方 ROG `hepta-colab-account` 和审过的 dispatcher 是历史真实入口；compute-router v17 标签不能代替实际科学 runner 身份。原 host 合同保留进程组和继承 hard file cap，不能通过子进程提高上限或逃避回收。Root 此次只读这些来源，没有启动云计算或恢复被取消 Linux gate。[host 合同](sources/tools/hcsn/reflected_comparison_20261221/HOST_CONTRACT_REVIEW.md)

## 7. 对原目标的影响

学习链已由旧四维比较推进至真实 166 参数反射微调，仍使用 BP。直接编辑未闭合的重点是共享动态参数的任务相关实现误差、独立收益和同质量总成本。局部解析场、回归高精度、可复现程序或资源请求存在，不能替代这些结果。

同一主线的第二批 64 世界、Fixed-C、Head147、risk-hinge、SCAN BP、CoreTab 与 Twig 由各自独审报告纳入总交付。后续负批次必须补入此前正均值观察；跨 cell Neural Circuit 和 foundation model 仍需真实联合模型及外部任务证据。
