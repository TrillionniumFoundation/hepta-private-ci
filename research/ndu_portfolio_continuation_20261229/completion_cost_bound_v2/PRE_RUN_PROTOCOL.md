# 预声明：setup 价值界与精确边界资格

这是独立只用 Python stdlib 的新阶段。原 `completion_cost_bound_v1/THEORY_ZH.md` 保持原样，当前 completion/native 已冻结源、成功门、失败记录和预算都不改。冻结后先由 root 独审；未授权之前只 AST 解析，不 import 或执行资格。

资格固定 80 个记录：64 个精确线性前缀问题，及 16 个命名边界/拒绝记录。64 个问题固定为 Δ∈{1/2,1}、ρ∈{1/2,1}、λ=0、Vb∈{−2,−1}、生成 loss∈{0,1/4}、flat fee∈{0,1/8}、额外费用∈{0,1/8} 的全笛卡尔积。独立 oracle 直接用有理线性方程算 Jπ/Jb，要求主界精确达到等号。

16 个边界记录覆盖：生成最优但完整值付费后更差；不同动作集的严格反例；预算不一致；setup 未准入；setup 未完成；生成未完成；共同图可行性未建立；目标不一致；binary64 gap 与严格十进制上界；实际 binary64 profile 的精确 C；宽审计端点差不得误判；解析/审计冲突必须拒绝；正优势区间；model 审计的误差扩张；生成差−额外费用的三种符号；10 个畸形数学输入的合并拒绝记录。

所有验证均使用 Fraction；没有 Monte Carlo、测试 oracle 部署、Torch、native、网络或训练。这里的 metadata gate 只能拒绝矛盾，不能自行证明语义模型、商图或可行策略的正确性。误差 eπ/eb 必须来自另有依据的数学条件，不能在本模块内以经验误差代替。

资源：1 CPU affinity、128 MiB RLIMIT_AS、10 秒 child deadline；监督层可用 1 CPU / 256 MiB / 20 秒。实际限制必须在资格入口执行前设定并读回。CLI 为 `/usr/bin/python3 -B qualify_bounds.py --output <fresh-directory>`；不得用直接 `-I` 使同目录 bounds 导入失效。输出目录存在即拒绝。

每项失败记录与 traceback 保留，失败不得调阈或删除；`QUALIFICATION.json` 含全部已完成案例与原始失败。全部 80 项满足才 passed。源码和冻结身份在前后核对。资格不重复任何既有科学运行；结果只支持精确算术实现和上述有限条件定理，不支持自然质量声明。
