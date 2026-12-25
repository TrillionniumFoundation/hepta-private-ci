# E96 核心源码审阅包（不可派发）

本包落实新增32维真实 reference reverse、旧64切片复核、同一成本锚定参考的精确延拓与旧对偶投影。仅 AST/字节保存，不 import 任一新科学模块，不运行其函数。driver、流式输入与既有 owner 的接线正在单独准备；本包不是科学成功或完整执行准入。

## 已实现接口

- e96_reference.reference_row 与原同名入口使用同一 model.tree、actor、terminal_mass 和三 moment 图；只把 grad 请求改为有序两个参数。HiddenLedger 只记录 I 分支 image_refiner.2 的实际输入，不增加 forward 图。
- e96_cost.CostExpansion.add 消费保存 SOURCE_ROWS、完整10个原 PROBABILITY_ANCHORS 与新 hidden；finish 精确重算旧64 c 并增加32列。它不使用不同目标的 cost AD。
- e96_projection.admit_old 逐字值引用旧三行/c/λ，核旧 primal/dual 同值；Aggregate 按 −Σdm/(5Σm) 聚合，并强制旧 means、derivative sums、64向量相等后才输出新投影。
- 新输出仅 V_old + rho·||projection||1 的条件上界系数；rho未选择、LP未求解、candidate未形成、实际五门未评价。一个保存λ残差非零不能证明新最优值提高。
- 固定同 STEP600、同512 inputs/labels/targets；三 seed 的 PROPOSAL 与 COST 内旧三行和 bias 在本次只读字节解析中已对齐，未计算新导数。

## 精确累加与费用

成本公式中的 w、π、y、hidden 都是 dyadic 字值。因此先在64×32 dyadic矩阵上积累 Σwπ(1−π)y(1−y)(1−h²)，之后才乘固定 A_j·W_jk。无需在每一个上下文项重复构造高分母通分的 Fraction。只有精确重排，没有近似、丢项或样本筛选。

每前缀 common3、hidden64、pixel/旧和256、cross4096，合计4419次登记 dyadic 操作；每前缀97次 dyadic float输入。三seed共15360前缀，即67,875,840操作与1,489,920输入。每个产生的 dyadic（及受控原整数结果）和经 Arithmetic 返回的 Fraction 均有16384位门，超限保留不完整，不升限。

四核正常完整路径的 Fraction.checked 次数按每seed展开：Aggregate.add 297984；Cost初始化2433；成本13×5120=66560；Cost.finish8481；admit_old2125；Aggregate.finish1060，合计378643，三seed1,135,929。CAPS保留2,000,000。解析/比较/GCD/Python内部不冒充逐项登记；真实wall/CPU/RSS仍需独立记录。

预算是候选，不是已授权执行：最多1536图/4608新reverse，注册forward MAC992919552，反向MAC未知；外层1200s/2GiB/CPU100%，科学1100s、最终收尾1160s、新输出192MiB。随后 driver 的附加算术必须单列，不能悄悄消耗本核精确计数而仍称全程序计数相等。

## 尚未接完的必要边界

1. 从固定源/RUNTIME admission 调用，拒绝 -O；输入 before/after hashes，真实 deadline、资源与EOF收尾。
2. 逐行读旧 REFERENCE_VALUES，核旧 moments/64 gradients/四叶数组实际字值；对旧 REFERENCE_TRACE 第7号I-hidden输入SHA核新捕获值。本文已取得旧manifest确切pins，尚未decode这些NPZ/gzip。
3. 加载源模型、只开启两个requires_grad、恢复所有flags/.grad/模型字节/observer，有限partial保存。
4. 每 seed SOURCE_ROWS512与ANCHORS5120必须恰好EOF；新hidden与相同input ID/prefix对齐；初末源身份。
5. 完整输入、输出、实际注册费用及父端独立核对，保留不能复现/位长超限/资源不足。
6. 后续候选若获授权，另冻结96维schema与双半径字值形成；原五门、frozen_upstream、窄MAC对全叶校验和first-feasible保持。

理论与节点证明已在独立 source_v1 包冻结；本核心不改其源、不修改原118件、不运行旧实验或测试、不写Git。新增 hidden 是 reference batch anchor；与旧row-wise image/π组合仅是明确锚定参考，未知实际成对桥/曲率误差不记0。
