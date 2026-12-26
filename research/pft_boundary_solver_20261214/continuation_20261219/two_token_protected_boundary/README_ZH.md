# 完整两 token 答案加16行保护：独立注册实现

理论和科学方案已经在任何本候选真实求解之前预注册到commit `ccb1837bb6ee4c7f5d25e8b967fd10d3d9db98ac`。本目录实现新候选，不覆盖原two_token_boundary源码或结果。作者只完成纯NumPy/mock与本地stdlib控制检查，尚未运行真实模型、载入真实H/P作试算或发起远端执行。

## 原问题与新增约束

原v1的完整[285,EOS0]答案成功且父状态恢复，但固定16行保护中有一行top1改变。其主结果SHA为 `fd76ec1c17592e268b122d643bb0c96ee18a8dd5dd8dfb0ab873495cd7ad32e2`，原科学freeze为 `d8829335aba84d38e07fa6170b611f3b2dc25657c659ded40693a7fd3b237bcc`。这些结果作为不可变前驱准入，不把新实验当成重写旧结果。

模型、adaptation row0、目标[285,0]、前16行protection_calibration和两条可写head行保持固定。目标hidden为H∈R^{2×128}，保护hidden为P∈R^{16×128}，物理列[0,285]。构造A=[H;P]、B=[C;0]，一次求解18×18 Gram系统，U=Aᵀ(AAᵀ)^{-1}B。它同时要求原四个目标/交叉等式与全部32个保护标量等式。

只作一次直接求解；设计margin1、实际目标margin0.5、cond(AAᵀ)≤1e8、等式残差≤1e−8 max(1,||B||F)均按预注册固定。缺秩、过条件数或残差门失败就记录拒绝，不删行、不选保护子集、不用伪逆、ridge、精修或另一候选。P冗余可能使这个严格门拒绝一般仍可解的问题，报告不会把它变成不可行性总定理。

## 实际保护验收

一次RN64父权重加提案、再RN32安装后，分别检查：

- 原始完整词表greedy确实生成[285,0]，每步实际margin≥0.5。
- 父与候选全部16×50304 logits的最大绝对差≤1e−5。
- 全部16行完整词表top1保持。
- 每行稳定F64 NLL的最大绝对变化≤2e−5，作为数学2ε界的数值一致性检查。

漂移、top1和NLL三项共同定义protected_boundary_solved；再与target_boundary_solved合并定义joint_boundary_solved。complete只指固定协议完成并恢复父状态。未测量的保护门为null；一般异常保留已经获得的目标证据和partial计数，不冒充全部完成。

F64提案PU≈0不是实际保护通过。结果分别保留提案保护残差、RN32有效增量保护残差、真实完整词表漂移和三道验收门。NLL的2ε数学结论有明确前提；结果单列是否数值观察到该漂移前提，不在漂移失败时称该界已适用。

## 顺序、计数及保存内容

父prefix1、父prefix2、父保护batch16必须先完成，之后才构造Gram。完整两步路径为6次普通forward/36 prompts/4610 input-token访问；第一步实际argmax失败为5/35/4481；Gram拒绝为3/18/2305且没有候选安装。原loader的两个parity观察另列，没有新反向AD、JVP、全参数J读取或额外不带保护的2×2对照求解。

H、P、A、B、C、Gram、dual、提案及所有残差在CONSTRUCTION.npz保存。两条head的原/安装词值、有效增量与安装误差另存。父与候选的完整保护logits各自保留在小于4MiB的NPZ，目标实际greedy各步完整logits和真实输入也保留。不会写完整模型、head或参数副本。

运行输出中的PROTECTED_BOUNDARY_CORE_RESULT.json保留全部逐行NLL、top1、旧winner margin、EOS、logit最大漂移及发生位置。主TWO_TOKEN_PROTECTED_BOUNDARY_RESULT.json包含独立状态与核心摘要，完整artifact身份通过SHA和字节数串联。最终父状态恢复沿用FullParameterIdentity，安装守卫与观察器直接复用v1冻结字节。

计费区分观察尝试、真实model调用开始/返回、完成观察、prompt与token数。完整时间包含父观察、F64全词表目标参考读出、18×18求解、安装、全部hash/字值核对、保护比较、序列化和恢复；小矩阵求解不代替端到端成本。

## 运行源与监督

17份运行源在ML导入前全部准入，其中复用v1的boundary_math、boundary_io、boundary_observer及其freeze，七份更早loader/identity/监督依赖原样保留。新的source gate既核新freeze，也核复用helper与独立固定v1 freeze的一致性。模型加载前再准入原输入、父模型配置、原full-parameter结果和已完成v1结果。

Linux outer只更换新目录、入口和结果字段，继续调用字节不变的owned-group监督核心：4CPU，8GiB每进程address space及采样子组RSS，900秒覆盖完整launcher+ML执行；仅清理自己创建并保留leader reservation的组，无自动重试。采样RSS不是cgroup硬聚合内存上限。

64MiB新增输出仍分为core48MiB、harness3MiB、launcher1MiB、四个监督回执4MiB、两个日志8MiB；每文件4MiB，启动前至少512MiB自由空间。新目录固定为ROOT下two_token_protected_boundary_bundle_v1、two_token_protected_boundary_run_v1和two_token_protected_boundary_supervision_v1，全部必须不存在。

本地检查只覆盖新矩阵/保护门与改动的source gate。包括独立SVD/projector/能量差对照、一般可行但注册18行秩门拒绝的例子、RN32使保护失败而target仍成功、小漂移但top1改变、全词表非可写列漂移、3/5/6调用路径和异常恢复。这些是假模型/合成数组检查，不是新模型结果或速度测量。原v1的真实执行资格和既有源身份单独保留。
