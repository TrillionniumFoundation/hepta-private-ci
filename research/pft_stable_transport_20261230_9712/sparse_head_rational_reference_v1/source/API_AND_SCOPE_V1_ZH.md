# 纯有理稀疏头参考 V1：实现范围与准入

## 状态

本包实现只用于有限的 exact Fraction 参考资格，尚未执行资格、import 这些模块、读取真实 NPZ、调用模型/图或创建原生权重。准备过程只使用文件写入、AST 解析、字节/hash 和封包元数据操作。root 审源码与 source freeze 后才可派发唯一资格；准备本身不是执行许可。

理论固定为主稿 6ff0a3d12c2a98c2469fc3a7161b1bc0737efeb1429e6d24dbb1d5c848befa3a、容量稿 4e86bd6b85380e68e313b63f446f648589ed4c4ddc81eb4fb71ba5b5941d1ffe；独立全文 peer 为 ca84aaa06c64cdc8c9c0729d8a59e3f295db8c45702a859af51803105d8fdfd5。当前源不改 typed bridge V1 或 Pythia V3。

## 四个入口

1. project_parent_probabilities(context, prefix_index, parent_probabilities, alpha, trace)
2. make_physical_statistics(context, owner, H, K, trace)
3. aggregate_protected_statistics(context, statistics, trace)
4. recover_owner_coefficients(context, owner, H, K, local_statistic, common_solution, trace)

所有 scalar 只接受精确 int（不含 bool）或标准 Fraction；内部规范为 Fraction。Python API 使用严格 tuple 结构和固定 dataclass 类型，拒绝 float/bool 概率与不符身份、形状和角色。没有外部状态反序列化接口；canonical 只为本参考的字节身份和输出计费。设计稿中提及的未来 wire decoder 尚未实现，不能声称生产 wire 或远端敌对节点验证已完成。

Context 绑定六个摘要槽（parent/body/features/protection/numeric_path/source）、前缀与保护顺序、编辑行、对应目标、正的前缀权重、完整物理坐标分区、固定 bias/温度、目标层次、storage 与预算版本。源 freeze 另绑定实际代码/解释器。摘要槽表示调用者约定的身份，不独立证明真实模型来源。有限测试使用明确的合成占位身份。

## 精确结果和不能混用的对象

概率入口读取小型完整有理 p，从 outside 原项算质量和最大值，避免把 a_O=alpha*max(p_O_items)/sum(p_O_items) 错换成 alpha。排序前缀扫描给 q，输出严格活跃项、零乘子 ties、精确 KKT 和 exp(d_j)=q_j*p_O/(p_j*q_O)。alpha>1 是精确有理比值，隐含 gamma=log(alpha)。没有计算对数、真实 softmax 或数值 KL；logit_shift/numeric_kl 均为 null。

几何入口的 A/Q/M 是物理参数分块的 HᵀH/KᵀK/KᵀH，不能当成异构 data-shard S/g。所有者统计按完整清单聚合。Q 的 PSD/值域门与目标 G 的 SPD 门分开；不组装 (m+n) 阶矩阵。RREF 让自由变量为零，但 T 的语义只是 QT=M 的一个规范解，不是 Moore–Penrose 逆的数值。

common_solution 含 T、G、G_inverse；每个所有者重算本地统计、核共同解后得到 E_s=(H_s−K_sT)G_inverse。各块共享 T/G，不能独立求 full-target 头再相加；也不能把每个 K_sᵀE_s 强制为零。全局必须满足 ΣK_sᵀE_s=0、ΣH_sᵀE_s=I、ΣE_sᵀE_s=G_inverse，资格用独立原始块乘加验证。

G 奇异返回 TARGET_GRAM_NOT_SPD，表示本满秩直接接口不适用。并未声称所有具体端点不可达。本版不实现伪逆、奇异目标兼容分支或耦合 KL/QP。为保持小型接口，n,m 均至少 1；无保护空间可用一个零 K 列表达，但未提供 m=0 空矩阵 API。

## 预算

单个矩阵轴和有理完整词表≤32，编辑行≤3，逻辑所有者≤4、每块坐标≤32、总坐标清单≤128。Fraction 规范分子/分母≤512 位；每个入口≤100000 个被检查的算术/比较/metadata 工作事件。单消息≤65536 B、聚合或结果≤262144 B。

这些是拒绝门，不能保证所有上限组合都能完成。特别是大而稠密的 32 维 exact Fraction 问题可能先碰 work/bit/message cap；本资格只验证固定的小例，不宣称当前预算已支持真实 m=32、n=12 的实例。累计 128 坐标不是允许某个 128 轴 dense 矩阵进入旧 typed V1。

所有算术 attempted/returned/validated 与分数位长门计数保留；Python Fraction 的内部 gcd/整数指令不逐条计数，完整进程 CPU 包含这些成本。caller-owned trace 必须为空普通 dict；非空 trace 不覆写，该拒绝在外层资格调用日志单独保留。其他普通异常保留已观察 trace。输入和原记录不修改，不自动扩大预算或重试。

本实现为了参考验收，owner 恢复时重核共同解，确有额外计算；它不是已优化的生产缓存路径。canonical、hash、重新验证也在工作计数和实际 CPU 内。

## 8 组新资格及确切调用清单

qualification_cases.py 定义但不会在 import 时执行。只有 reference_qualification.py 的 main 调用 run_cases 一次。它不运行旧 typed 测试或任何模型。

| 组 | 核心内容 | public API 尝试 | 内部有限 helper 尝试 |
|---|---|---:|---:|
| g1 | 四手算概率、独立全活跃子集 oracle、KKT | 4 | 0 |
| g2 | 复用结果的比值逆映射；一次合法行顺序变化 | 1 | 0 |
| g3 | 八项概率/身份/正权重输入拒绝 | 8 | 0 |
| g4 | 两块全局保护抵消、共同 E；一次聚合顺序变化 | 6 | 0 |
| g5 | 奇异 Q、free-zero 与另一有效 T 的物理一致性 | 5 | 0 |
| g6 | Q 非 PSD、M 不在值域、G 奇异、Q=0 合法 | 0 | 4 |
| g7 | 三统计角色/顺序/清单/本地源绑定六拒绝 | 6 | 0 |
| g8 | 晚期位长、维度、非空 trace；编码字节上限 | 3 | 1 |
| 合计 | 仅未来全部通过时的计划账本 | 33 | 5 |

预期返回成功 17 次、预期拒绝 21 次；38 次入口中 37 份 trace 可写，另 1 份非空 caller trace 保持原样。独立 oracle 枚举四例共 14 个候选子集，直接矩阵乘加项另计。所有数字均为源码的预期库存，**不是已执行结果**。任何断言/计数不同使整体资格失败，失败原样保留。

oracle 不调用生产矩阵、排序前缀或统计函数来生成答案。小有理 D 只用于几何端点控制，未将非有理 logit 差伪装成有理数。

## 唯一子进程与终态

qualify_reference.py 要求 Linux、新的同级 output 子目录、准确 freeze SHA、十文件 roster 和当前解释器 path/version/bytes/SHA。读入使用 O_NOFOLLOW、普通文件门、cap+1 与前后 stat 检查；拒绝已有输出目录，不在旧目录补写回执。

冻结旧 helper wire_process_cleanup_v2.py（5292 B / 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2）逐字节复用。只派发一个 python -I -B child，1 CPU、256 MiB AS、CPU 15/16 s、wall 30 s、cleanup 5 s，文件上限 1 MiB。CPU/RSS 使用该 owned child 的 wait4；未知终态成本为 null，保留已收取观察。旧 helper 和旧资格不重跑。

child 在测试模块导入前设置限定的 audit guard，拒绝科学包、额外进程、网络和 NPZ；通过后还检查已加载科学模块列表。它是针对固定可信源的防错门，不是通用安全沙箱。

完整控制、stdout、stderr 与父回执工件总限 1 MiB；每个控制/日志读入≤256 KiB。终态文件均 exclusive-create；无法保存时一次 stdout fallback≤256 KiB，失败退出，不覆盖部分文件。该 fallback 独立于磁盘工件总额；完整父侧传输/保全还需外层收集。

operator 的成本快照明确截至最终回执编码/写入前，child whole wall 包括 bounded cleanup。metadata 文件读取有实际成本，不能把这套参考说成零计算。最终根节点应报告所有真实返回字段，而不是以预期调用数代替观察数。

## 后续接入边界

只有这份纯有理参考资格通过，才获得对其固定小控制的证据。真实 FP32 logits 的数学 softmax、log、候选存储差、native forward、保护/greedy 验收、真实通信和性能仍需另立冻结来源及误差预算。不得把 Fraction wire 字节数与论文的 F64 局部载荷表混用。
