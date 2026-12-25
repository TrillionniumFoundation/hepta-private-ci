# 显式期望 MAC 不增：下一次训练域有限试验预注册草案

## 固定研究问题

在原三个 STEP600 基准、各 512 个训练输入、原 64 维 image_refiner 输出 bias、r=1/16 下，
是否存在通过原四门及新增 actual mean path MAC≤baseline 的保存候选？
不读取 USPS/holdout，不采样新数据，不替换目标/风险参数/费用，不改变已完成试验结论。
本文件冻结研究设计；尚不授权运行。只有根审阅发布完整执行闭包后才允许唯一科学 dispatch。

## S0：原件与角色闭包

固定 seed 顺序 7103、8207、9301；所有基准均取原 k0 的 baseline，包含 9301 k0 被拒绝候选旁边的原 baseline。
原 H 1a2a5218cc2-d253-1671d 保持 parent exit1；修复后保存结果重核 H 1a2a53524e0-d253-168f5 保持独立 actual0。
绑定原 260 文件清单、全部 103 重核原件清单、3 份 k0 SUMMARY/MODEL_ROLES、48 个完整 NPZ 的字节长度/SHA。
绑定原 74 源 freeze 22805aee351a55305e2a3062e217d559407fc3729facfd81a16ee21a9c3fd225。
绑定已发布 3 份 interior seed certificate 中的 g0/g1/g2 与 original_bias_hex；不使用其中任何旧接受点做新选择。
固定 actor.npz、generator.npz、STEP600.npz 与 data.npz 身份，继续保留原完整角色关系。
所有引用路径与身份见 INPUT_BINDINGS.json；只读打开前/完整读取后均核 SHA、大小和普通非链接文件身份。

## S1：保存字值成本参考提取

这是一次新增保存数据代数任务，不是“已经做过”的成本梯度，也不是一次模型/反向调用。
输入选择固定为 48 个 baseline NPZ，按 seed、volume start、input_index 顺序；每 seed 512 行，10 个 I 后前缀，64 图片坐标。
仅读 ids、input_index、baseline_physical_p0_counts、baseline_actor_0_counts、
baseline_actor_2_probability、baseline_actor_2_counts、baseline_feature_2。
baseline_feature_2 的 26:90 切片是保存的 I 后图片；它的来源由原冻结 endpoint_row 与角色闭包绑定。
在取用成员前，校验完整 ZIP 身份、完整 64 成员 inventory、无重复/路径歧义、压缩与声明大小上限、NPY dtype/shape/fortran/header/精确 payload EOF。
整数域必须是原 int64，浮点域必须按原保存的 binary64 字值，拒绝 NaN/Inf，不削零 subnormal，不裁剪概率/像素。
actor 的原数组按构造器的完整 F64 参数身份核验；若原 archive dtype 需要扩大到 F64，应固定并复核该精确转换，不允许仅按文本名字信任权重。
图片坐标使用 standard_weight[26:90,:] 和 scale[26:90]，不能误用未标准化 weight 或把 actor_0 当 actor_2。
每个 I 后概率先精确归一化，再一次 RN64 作为 dyadic 参考锚点；全任务 15360 次锚点舍入及误差全部计账。
对所有 1536 行产生全部新 c；每行 640、全任务 983040 个坐标贡献全部计账，包括零权/饱和项。
保留每 seed 和每行精确系数、原顺序与输入身份、饱和/零权计数、真实 CPU/wall/RSS/读写字节与所有失败。
该阶段不能载入模型类、tensor forward/autograd、概率编译器、history_law、exp/log 或 interval CE。
现有 source/exact_cost.py 仅为代数内核；有界 NPZ 适配器和完整来源闭包需另行实现、静态审阅及纯合成资格后才执行。

## S2：固定主 LP 与证书

唯一候选 profile：max g0·d，g1·d≥0，g2·d≥0，c·d≤0，||d||∞≤1/16。
这是新的线性参考资格；旧端点四门没有改变。原 half-reference 的两个正 margin 不混用、不按结果选择。
每 seed 至多一个主 LP。固定有理数运算、变量/约束顺序与确定性的 anti-cycling 规则，禁止数值 tolerance。
求解器必须输出完整 primal、非负 dual、全部 products、exact primal-dual equality；不能只输出“optimal=true”。
若精确 P=0，保存 polar cone/dual 证书并将该 seed 标为 no_positive_reference_direction；不评价新模型。
若有正 primal 但缺少本协议要求的最优证书，状态是 unresolved_certificate，不悄悄进入端点阶段。
若 solver/cap/IO 失败，记录 failed_incomplete；齐次 profile 因 d=0 可行，不允许返回未经证明的 infeasible。
确定方向、全部字值和 SOURCE/FREEZE manifest 后冻结，端点评价前根再次审阅方向证书；此门不是根据端点效果调参。
不得把旧 d_ref 混入以“修复”舍入，因为该旧方向没有新成本可行性证书。
正 margin 的不可行理论保留在 METHOD_ZH.md；本次不执行第二 LP profile。

## S3：有限保存候选与实际端点

固定 t_k=2^-k、k=0,…,7；每 seed 至多 8 个槽，均从原 baseline 出发，不累计编辑。
同原规则一次 Fraction→F64 和最多一次向内 nextafter；每点重新核实际 s 的四个参考积和精确半径。
代数未合格的槽记完整拒绝原因，不运行该点；没有临时投影、二次搜索、放宽 margin 或改变方向。
固定调度 k-major，seed 升序；某 seed 取第一个通过五门且完整 outer closure 的候选，随后该 seed 槽标 not_run_after_accept。
实际端点沿用完整基准/candidate 两角色、320 叶、全部 141 节点、原 witness、恢复和 IO/owner 语义。
每个实际 trial 都保留原 root CE interval、mean quality/pixel/reward/correct/MAC、全负行、数组、TRACE、candidate bias、角色与成本。
新增双重核对：root SUMMARY 的 mean MAC delta 必须精确等于全部 512 行 I→IT 整数公式的平均。
五门依次为 root lower>0、quality≥0、pixel≤0、root lower≥g0·actual_s/4、mean MAC≤0；所有门一起保存，即使前门失败。
某 seed 全 8 槽均已终态且无接受者才叫 all_rejected；中断/预算/未决身份保持 incomplete。
不因新增参考成本非增而跳过实际 MAC 门，也不把 mean budget 误报成 pointwise 或逐路径预算。
source/candidate_gate.py 的 all_five_inner_gates 不是完整成功，必须结合父采集、源码身份、owner、IO、恢复和实际 H exit0。

## 预算与调度声明

本草案为每阶段分别预留，不允许把“至多 24 逻辑槽”误报为已可无条件完成的工作。
S1 提议：outer 900 s、CPUQuota 100%、memory 512 MiB、output 256 MiB；48 个 archive 固定字节总量见 PLAN.json。
S2 提议：outer 1200 s、CPUQuota 100%、memory 2 GiB、output 256 MiB；每 seed 最多 20000 exact pivots，总计 60000，触顶即 incomplete。
S3 提议：child 2400 s、owner 2640 s、final return 2990 s、outer 3000 s、CPUQuota 200%、memory 2 GiB。
S3 output 上限 4 GiB、启动可用空间≥6 GiB、持续保留≥256 MiB；这些是待根审阅的新显式预算，不是对旧预算的静默扩张。
模型科学资源仍优先 heptaruntime Colab/Kaggle；只有完整 pinned runtime/CPU F64/角色/输出机制能复现时才迁移，禁止为了迁移改变算子或数值合同。
原 ROG 证据只读提取不需要重放模型。任何执行 host 与 runtime 都须先写入正式 request/prelaunch 身份。
24 trial 的注册工作上限沿用原机械合同：endpoint attempts 24576、witness attempts 240、Dense calls 9439152、forward MAC 15889397760。
配套上限：paired rows 12288、q+ nodes 3466032、scored leaves 7864320、volumes 384、role assignments 49656。
新增纯整数/有理 MAC 核对按 actual attempted/completed rows 单独记；不借 Dense MAC 计数覆盖 interval、保存、解压、LP 或父 CPU。
最大候选数不保证在这些 cap 内全部完成；cap 导致的不完整不伪装成八步全拒，也不自动新 key 重跑。
所有阶段先 durable reservation 再工作；输出库存、残余未决、真实使用量与失败原件全部保留。

## 必要静态与纯合成资格

新增代码目前只经过字节保存和 AST 语法读取，没有 import、单元执行、梯度提取或 LP 数值运行。
边界计划见 BOUNDARY_PLAN.json；至少覆盖原件/NPZ 类型、计数完整性、饱和/±0、三类 LP 证书、舍入半径、精确 MAC 小正数拒绝和 incomplete 终态。
运行前必须完成输入 adapter、确定 LP solver、supervisor/registry 改动和全部合成资格；当前 dispatch_ready=false。
原 74 源与原失败 H 不修改，所有新源必须独立 prefix、小于 500 changed lines 分组发布并正常 ref 回读。
