# NDU输出组合进度V14

用户日期：2026-12-22（America/New_York）。本件接续V13。研究分支research/ndu-completion-control-20261219-ec2b，PR #8660仍open、未合并；本轮直接核主干仍为c85ff8b89a7111f5deb37e0c42434ab78dac2026。Final Native V3 ca4bf923d0be4ce3679f4a067134b1d0a81513c3保持。

## 一、本轮推进的结论

encoder→初态→NDU约束控制仍是可研究的统一形式。现有实验支持继续实现这一框架，但“原均值门通过”不足以说明输出组合稳健改善。本轮补全了96维逐输入锚定MAC导数和全部扰动顶点矩阵，完成真实HIA第一仿射层数值执行，并实际通过CUDA来源修订的离线资格；严格可行方向、有限步端点、真实四模态云实验和一般动态全局最优仍须继续完成。

### 新96维候选的鲁棒反例已实际成立

mixed96保存TRACE诊断H 1a2a8500d26-d253-1ce9c实际exit0，完整/持久/已确认终态、stdout479 B/ stderr0 B/双EOF。原48份TRACE与48份CE_TRACE的重归并精确一致，不新增模型、AD、LP、exp/log。固定ε=1/512、η=5，三组均root严格正、quality通过，pixel/MAC失败。

| seed/k | 鲁棒root下界（显示近似） | 最坏pixel（正值为违反） | 最坏MAC（正值为违反） | 全四门 |
|---|---:|---:|---:|---|
|7103/4|1.543854876014979e-10|5.323378907475996e-9|2.403772046192201e-7|失败|
|8207/5|5.6667247819629026e-11|1.333202537043877e-9|6.063656437899066e-7|失败|
|9301/4|1.2768077612373017e-10|2.8664573668492886e-9|1.7929935361579854e-7|失败|

判定使用原精确有理数/外向区间，不用表中近似数。pixel最坏索引153/153/495，ID1516/1516/1072；MAC均索引472/ID164。9301的新96最坏pixel与旧64不同，不能把旧结论迁移过来。全部17原件13171229 B已Root全文回读、核SHA并保持原字节发布，含重组工具。[完整实际原件](e96_reference_projection_20261222/saved_robust_actual_v1/README_ZH.md)，最终提交e3c32c563f676653695e65cbac6076d4070efba3。

## 二、缺失的逐输入MAC已补齐并真实执行

H 1a2a8704931-d253-1d370实际exit0、stdout1222 B/ stderr0 B/双EOF和三终态标志。每seed512行逐输入MAC、2049条顶点记录，即1个原uniform-root目标与2048个约束。原64梯度字、leaf、moments、hidden均精确相同；96维逐输入均值精确回到原cost gradient，原cost extension与projection保持。

这里使用原锚定成本定义，由保存因子精确形成导数；没有改成normalized-reference MAC，也不称为离散整数q+的真实梯度。新forward/AD/LP均0。新Fraction返回13202983、dyadic操作3244032；原上游成本和重读费用另列，未抹除。实际形成矩阵不等于已经解出方向。

[实际10件核心原件与H证据](e96_reference_projection_20261222/per_input_mac_actual_v1/README_ZH.md)已推49a6fe4c2a930096e9c9d3fe3ff2ac60e8c00ce5。总16原件115057812 B；六件压缩矩阵114076620 B仍在固定ROG结果根，由原MANIFEST绑定。它们没有全部回读/上传到Git；后续求解须完整核原SHA后直接消费，不重建旧历史。

## 三、求解问题与旧归一化的纠正

固定集合为Pε=(511/512)uniform+(1/512)simplex，仍只扰动初始输入分布。每项坏方向d的支持值为(511Σd+512max d)/262144。三项硬门全部512顶点共1536行，再加512个entropic-root改善行。基线所有delta为0，所有顶点一阶活跃，仅跟旧最坏两行没有依据。[完整顶点推导](fixed_contamination_direction_20261222/source_v1/DIRECTION_REPAIR_ZH.md)。

原三份CHECK实际给出norm_inf=[1,1]，不存在norm_l1字段。此前把“norm=1”概括成l1是不正确的；当前后继明确继承原∞框、r=1/16与八个t，不增l1约束。

旧Bz=0是旧稀疏构造的选择，原硬目标是≤0。如果同时强制某坏方向均值0且全部污染顶点≤0，则每个逐输入方向都必须≤0，而均值0进一步迫使所有逐输入导数都为0；这会误删本可通过严格均值改善满足硬门的方向。因此后继不擅自把Bz=0附加为原研究目标。

已写成的后继LP核心采用有界Bland子问题、完整2048行分离和独立原有理数复核，分两个模式：uniform_root求原目标的闭松弛；strict_root_feasibility另求κ以判断严格改善是否存在。含零root裕量的闭松弛最优不报严格成功；零方向不报positive。只有完整精确原始/对偶等值及全部行/框检查通过才给相应结论。当前源码交付，尚未资格或科学执行；显式32768返回位帽是计算上限，不是保证96维问题可解完的定理。

一阶方向仍不代替真实F64端点。硬门零裕量、非线性余项、配对误差、离散成本和字舍入都须分别处理，原实际五门和原固定集合保持。新的均值结果不会解除旧缺TRACE历史门；USPS仍是已暴露开发域，不用于调ε、η或选新目标。

## 四、HIA第一次真实仿射数值闭环已完成

原v1在任何编译/case前因model_layout_source返回1。原因是历史MODEL_INPUTS.full_flat_parent_sha256=null被误当实际父SHA；原历史字段与失败记录保留。v2仅把来源接到已完成HIA96的outer RESULT、完整MANIFEST、transaction RESULT、MODEL_MAPPING、INITIAL_HEAD，继续核119864 B父模型与全部21角色，没有改算术或案例。

v2实际H 1a2a87c6867-d253-1d547返回0，stdout190 B/ stderr0 B/双EOF，三终态标志成立。28项全部实际返回并通过：16个literal边界、4个真实坐标、1个真实完整仿射与7个拒绝控制。seed7103原序首行ID1059的128→32输出256 B与独立Fraction参照逐字相同；正常成功计数4096乘/4096累加/32bias/完成标志1。

实际输出SHA为644f460357fa47b02ed94695e559f008b0b010b13aec2383d958e6b3196af7f5；affine image为01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742。独立参考实际8242操作、32968Fraction、最大1076bit。源、真实输入、compiler首末相同。

[实际核心证据](hia_f64_forward_20261222/encoder0_affine_actual_v2/README_ZH.md)提交2dd476ce1306bf43084221f89d958352f8838229。RESULT109970 B与MANIFEST38251 B已Root全文核SHA；全部245原件11586455 B仍保留原根，完整归档正在推进。时间记录仅适用于各自窗口，不宣称训练/推理加速。

[19块条件正确性证明](hia_f64_forward_20261222/encoder0_conditional_proof_v1/PROOF_ZH.md)已推992d6f58fe55dca220b4e684d911269e2c871e97：外/内循环不变量、全部f0地址/计数不回绕、正常拒绝保留整个output、成功发布、终止秩及调用数。它明确依赖helpers总正确性、Core/ABI语义和三个buffer不重叠；f0没有检查重叠，去掉该前提会有反例。

原lowering_refinement仍unsupported_not_executed，未继承旧165810资格；没有tanh、后层、Torch/BLAS位等价或production adopt。正在继续证明f8/f13及其依赖对有限binary64的RN-even、符号零、subnormal、overflow和总性。HIA有实际实现作用，但不能以一个仿射层替代完整大模型能力。

## 五、云实验的CUDA来源修订已完成有限资格

保留原installed/known来源身份，新增参考来自同一完整SHA核验的官方wheel tail，使用新create-only参考文件与独立inode。仍要求原root-owned/no0022祖先、完整字节/ELF/maps对应、原all-known末尾检查，不改权限、不换来源、不加入重复下载。原ba1f失败保持。

生产补丁及原字节重构已推685119560b289e7dc8826522e52524ff2ec05784。随后唯一离线资格H 1a2a883008d-d253-1d64d实际exit0、stdout46 B/ stderr0 B/双EOF和完整终态。原78项318检查加新30项180检查全部通过，总108项498检查，7接受/101指定拒绝、0未运行；138输入身份首末相同。

N19完整保留704289 B模拟超长读取；N20/N28保留1000 B参考部分写、首错与全部close/日志/response清理错。N05–N08先被完整SHA拒绝，未伪称深入格式分支覆盖。[全部3原件与实际H](omni_full_checkpoint_distribution_observer_20261222/protected_reference_v1/qualification_actual_v1/README_ZH.md)，提交25eb059fcf1a8697b14d1e86a85e3e29b14bd98a。

这些是固定真实wheel字节与显式模拟文件系统的验证。actual_protected_directory_admitted、actual_provider_directory_admitted均false，模型/provider/HTTP/库加载均0；真实Colab/Kaggle目录、授权、真实checkpoint和多模态请求继续核实，未把离线PASS算作GPU科学结果。

## 六、四模态与动态NDU的剩余距离

主干shared encoder、研究completion控制、Final Native V3 JointPortfolioHost的decide/confirm仍未构成同一checkpoint/codec/owner的真实四模态链。Dream独立encoder提取补丁已发布5f93d32571232eb97000080264f0d1d8ca53f2ad，保持原no_grad及采样顺序；4096共享特征、512 worker和Dream sequence×3584需要明确适配，不能直接flatten后称相同状态。[接口审计](omni_joint_interface_20261222/source_v1/AUDIT_ZH.md)。

生成状态仍须包括输入身份、共享canvas/latent、生成时刻、预算、完成/取消状态、版本与各decoder反馈。只有embedding不足以证明Markov充分性。静态初始污染的有限顶点结果，不等于递归NDU在动态矩形不确定集下的时间一致最优；Merton式闭解只能在额外结构成立时讨论。共享参数、可行控制集、边界/终端条件、实际费用与完整输出效用不能被类比替代。

| blocker | 当前证据 | 下一可检验出口 |
|---|---|---|
|逐输入MAC/完整矩阵|实际形成且精确回到原均值|固定gzip完整读取后进入新LP|
|完整鲁棒方向|精确求解核心已写，未执行|有限资格、原始/对偶全行核对、严格root分类|
|真实有限步收益|旧64与新96均有鲁棒硬门反例|新方向原8步及原五门完整实际结果|
|HIA数值与证明|真实第一仿射层28项通过；条件循环证明已发表|helpers全域、适用lowering、非线性/后层|
|云provider恢复|108项离线有限资格通过|实际目录/来源/真实云任务完整终态|
|自然四模态|接口接缝和提取补丁已识别|同一checkpoint/codec/owner真实4模态完成链|
|动态NDU全局结论|局部/有限域推导与反例已分清|递归状态/目标/约束及全局理论条件|
|泛化与总费用|USPS已暴露且拒绝；上游费用保留|预声明未用域、完整总费用与强基线|
|完整异地数据交付|新鲁棒17原件及MAC核心已推|MAC114MB、mixed96 1.78GB及HIA新归档的完整可恢复交付|

原Colab操作5e92790d-ceae-4cf4-b47e-47f96a344d76仍UNKNOWN，Kaggle授权未闭合；不重放、不改key或账户、不通过取消抹除未知历史。ROG仅承接已授权有界计算与保存代数；pocket4训练和x230保持。没有小时续研自动化，也没有把一次长计算当作持续研究。后续继续以真实负项修正方法，写完即按普通ref完整回读后推Git；未将全部原目标报为闭合。
