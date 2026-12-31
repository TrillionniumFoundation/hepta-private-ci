# R372 端点 v2 保存结果：独立算术审计完成

## 1. 结论与执行范围

冻结后的独立审计器已执行一次，返回码 0。完整审计结果为 2,930 项检查、0 失败：逐行覆盖 52 个 v2 保存结果、原 40 个 v1 保存结果，以及 8 个端点改善证书。20 个唯一源码或输入文件均完成前后身份核对，字节身份一致。原候选未导入、未重跑；新的 NDU 根求解、sqrt 调用、native、模型、训练和 provider 调用均为 0。

本次是 local saved-data audit，normal_provider_qualification=false。它核实原有固定有限菜单的数学证书和保存链，不构成新模型更新、真实全模态任务成绩、整段 neural actor 资格或正常云执行资格。

本报告接续而不覆盖先前正式源码/数学审阅：c001bb47911cfbe4e61408d1605f86177a6dbfcb（8990 B，SHA256 31f16498de1348d2758fc5c7199d1047a2fbb56454e86b489526f3f29b6827c9）。该原件封存时独立保存算术尚未执行；其历史状态保持准确。

## 2. 先冻结，再执行

独立审计源码完整包：4a4905bb78aaec8bd9d47e77027c1af08421c19f，41519 B，SHA256 088e26375d8b4dbd43ed5698c5fb8dbccbc95767990fefaeaeb9a42bb975f21b。包含三份完整 Python 源和冻结清单；源码最长 232 行，AST 检查仅解析源码。

AUDIT_FREEZE.json：c3b1f6599ffba38e0d2f26196a849b96c1a12a81，6854 B，SHA256 fd4e6356048d1edd4cdd0644d5f0d4dcd15257c9f38ed172ab4a3c56d488a1a7。冻结清单在首次执行前已经保存为 Git blob，并完整 fetch_blob 读回逐字相等。

实际运行命令为同一冻结参数：

```text
/workspace/scratch/282018167c22/ndu_r372_owned_python/venv/bin/python -I -S -B /workspace/scratch/282018167c22/ndu_r372_endpoint_peer_audit/RUN_AUDIT_ONCE.py --freeze-sha256 fd4e6356048d1edd4cdd0644d5f0d4dcd15257c9f38ed172ab4a3c56d488a1a7
```

Owner 对源码和原件先读后核，固定解释器身份；新输出目录必须不存在。子进程上限为 60 秒 wall、45 秒 CPU、768 MiB address space，三个子输出各最多 3 MiB，两个 owner 元数据文件各预留 256 KiB；不以提高既有资源门限完成审计。stdout、stderr 和失败路径使用普通文件保存，primary、integrity 与 final-write 错误分开保留。

## 3. 输入原件身份

| 原件 | Git blob | 字节数 | SHA256 |
|---|---|---:|---|
| v2 原始 52 结果 | 15a2063df5afb8c75b0037afec526979e403b85a | 204518 | 96dc663b492bc7ed3884af1ee0f39322a7c9a8140e7e7394e108ef2eba2540ec |
| v1 原始 40 结果 | 6220f17bfb21d81ac75d23e707ebab3c9a81b5ad | 103722 | 5926fb114293eeee059d523ee82097884285b8bcff684872908e7ae81b8cdb6c |
| 独立审计结果 | 4a6c5d902fa4ede6140e7aad178cb02950e39742 | 290699 | 6bc9079c34179827f94ee3d46a2fc5377c4bd222cf37a63df500cd69c4a3a1b5 |
| 独立 owner 回执 | d964c64fd60f79a78fb4d4d90903492970abaeb7 | 9435 | 5645a64c2b244fe5816aeb9873c8df57727d4114e908939fa427bc24712d54e9 |

原始两个 RESULT 均直接读取恢复后的 workspace 文件，严格匹配既有大小和哈希，再 create_blob 并完整回读；没有重建遗失 actual。独立结果和所有执行流也分别完整保存、回读核同。

## 4. 独立核对的数学内容

1. 核对固定菜单顺序、全部概率严格正且归一、beta 非负、delta 正、52/40 行输入相等和分组一致。新候选保存的 549 个检查及执行计数与 owner、PRE_EXECUTION、stdout、源码清单完整接合；它们不替代独立算术检查。
2. 用 E[Y²]−E[Y]² 独立计算均值和方差；用 sum(q_i²/p_i)−1 独立计算散度。核对 q 非负、和为 1、区间归一包络、严格球内与原未截断风险最优概率非负条件。
3. 只读取保存的根区间 l、u。逐端计算 H2+delta−C H1²，验证左右符号、H1 正、root_bits 精度及保存 residual；不搜索新根。
4. 验证 qhat 使用上端 u，逐坐标 q 区间分别用分子/分母包络，未假定每个 q_i(t) 单调。核对 shifted minimum 构造的最优值下界、可行 qhat 的 primal 上界，以及 inner gap=primal_U−L；没有用截断后的 U−L 冒充 qhat gap。
5. 从保存效用/惩罚区间反解其 sqrt 区间，以平方不等式、dyadic 网格和相邻端点验证 enclosure；新 sqrt 调用为 0。原 payoff-width 与 root stopping gate 全部独立核对。
6. 对 beta=0 或零方差退化例单列 value、q、root、support 和零工作量；不将 beta>0 的阈值表达式除以零。
7. v2 的矩括号与 v1 的扩括严格按各自保存合同核对。迭代计数由初末区间宽度的 2^N 关系、dyadic 网格、最小停止宽度及精确中点命中的奇数网格关系验证；没有重放二分路径。
8. 两个精确有理基点分别核 t、q、value 和概率梯度区间；所有 8 个端点使用同 beta、delta、同 new-law/old-payoff 中间节点，并核实际 dp 与 dY、law support-plane、自己的 primal gap、风险二次项、成本及最终改善区间。

## 5. 实际核验结果

| 项目 | 结果 |
|---|---:|
| 独立检查 | 2930 / 0 失败 |
| v2 保存行 | 52 |
| v1 保存行 | 40 |
| 端点证书 | 8 |
| 严格正改善下界接受 | 4 |
| 独立实际改善区间严格正 | 4 |
| 独立实际改善区间严格负 | 4 |
| 实际符号未决 | 0 |
| 原 40 行 v1 总二分 | 2970 |
| 同 40 行 v2 总二分 | 1535 |
| 原 40 行扩括总数 | 12 → 0 |
| v2 零二分原输入 | 21，其中退化 4 |

以上工作量比较是保存计数与 dyadic 区间的一致性结论，不是 walltime 对照。独立保存算术记录 0.08315470200068376 秒，owner 记录 0.32092589199965005 秒；两者只描述本次审计过程。

## 6. 仍未由此次审计闭合的条件

- 固定有限分布、实际 reward/费用和所比较端点必须属于同一个已定义目标；本次没有增加多模态语义评测或训练标签。
- 将这些局部风险节点接入完整递归 NDU，仍需每个真实节点的完整名义 law、同一 incumbent policy、完整 continuation/STOP 值域和 outer inverse/费用合同。不能扁平化多层风险为一次总体风险。
- 样本枚举没有覆盖的尾质量、未知 continuation 与 actor 的真实 reachable domain，需要额外完整余量证书。本次没有把 visited 样本当作全状态资格。
- E1–E7 不要求全参数路径的巨大 Hessian 界，但并不免除真实端点 law、critic/数值误差和可行策略条件。保存的四个接受例不证明任意 neural 参数修改可以接受。
- normal-provider gate 状态未被本地保存审计改变。原所有失败/未决历史保持。

完整源码、前置冻结、执行回执、实际输出和每件字节 pin 由随附 Git manifest 索引；本分支代理未修改普通 ref。

