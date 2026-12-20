# 补充澄清与首个有限实现约束

本补充对应 T 的全文 peer（DEL db7ddcc706847685ef9d8d433dc6635e9efbb0ac；REVIEW cfd18b83b3f9b8afc8f5c827a081f5dbe737abdb），主文原字保持。当前是设计冻结，不是可执行科学包。

## 范数与有限系数子空间

旧一步 1/8 是预 F32 L2 名义步长帽；THEORY 中写出的 L∞ trust region 不是相同度量。后继最小实现将用 48 个质量梯度方向的系数子空间，明确同时满足原名义 L2 与 box4：

g_k 是每个 train context、每个非 text modality、continuous/固定 legacy 两个 family 的原生完整 F32 VJP。顺序为 context 0..7，modality 1,2,3，每个 modality 先 C 后 L，固定 48 行。原参数与实际返回梯度均 CPU/F32；保存前不 double 再有损回转。未连接的参数 block 以 allow_unused=True 的 None 明示并填 exact zero，仍保存全部16块。

令 h_i=1 当 |θ_i|≤3，否则 h_i=4-|θ_i|。令 v_i=h_i g_i，σ 为不小于 max(1,||g||∞,8192||v||∞) 的最小2次幂，B_k=v/σ。则 |B_ik|≤h_i、||B_k||2≤sqrt(827123)/8192<1/8。对 ||c||1≤1，d=ΣB_k c_k 满足 box4 的名义范围和 L2<1/8。原式 h 与 F32 g 的乘积可由 F64 精确表示，σ 的幂二缩放不需新的非线性求解。

这是一个有限、受限的局部方向族，不把原策略类缩成48维来宣称全局最优。box边界暂固定的坐标和子空间缺失方向可能造成恢复停滞。有限F64求和、F32写回与实际编辑另行记录/验收。

## 有限迭代版本，不依赖尚未准入的新 solver

后继源码将只使用原 Torch/stdlib：48条梯度原生F32保存（每条3308492 B，合计158807616 B）；由固定4096词块流式构造48×48代理方向系数，202块、最后3827词，实际F64归约顺序与误差边界明确保存。

局部方法采用显式有穷的投影/有界 Hildreth 迭代，具体固定步数、行序和 residual 在源码/INPUT/PROCESS中冻结，不声称有限迭代已经求得抽象三层模型的精确最优。没有已准入实现时不能假定SciPy可用，也不新增依赖。完整48维系数而不是827123维 dense SLSQP。

首个恢复任务仅1 round、3个完整训练endpoint，λ=1,1/2,1/4；不重跑旧paired一步，不自动进入第二轮。scientific硬帽180 CPU/240 wall秒，出版189 CPU/250 wall秒，1GiB/swap0/单核/nice15，单文件8MiB、总256MiB、出版保留8MiB。新增48质量VJP、全部实际24树与三law三profile成本全部计入；不保证在帽内完成。

48 F32梯度是真实原生保存；原8context平均的F64梯度不是同一对象，不能据此改存F32。接收方对保存矩阵、方向、参数编辑和实际门分层核验，不能仅凭梯度hash证明VJP。

## 算法门与科学门分开

CELL_EXIT/PARTITION_CHANGED 是本固定局部模型的算法限制。候选若跨cell但真实全部原科学门通过，必须如实记录 scientific_pass=true、algorithm_cell_accept=false；不得把跨cell写成原κ或NDU失败，也不能因此不运行完整实际验收。是否采用跨cell候选由独立新合同决定，原科学结果始终保留。

新训练 Q0 nonregression 是明确额外合同，不回写旧资格。text κ=1 用实际字节/质量，不能用soft CE值代替。所有96原law/κ行与原3profile独立保留。无候选通过时有明确正常负结果出口；资源不足则保留UNKNOWN/前缀，不降低门。

## 后继目标比较的参照

θ0 是原live baseline；θF 是共同恢复点；θ_arm 是各目标臂结果。后继必须分别保存 θ0→θF、θF→θ_arm、θ0→θ_arm 的全部law/profile差与质量行，明确哪个门采用哪个参照。恢复只按真实质量残差选择；两目标同θF、同预算。完整合格mean候选家族中主NDU最强者必须保留，不能人为削弱对照。

新的代理 probability 从附着的原F32 p转换F64后做 p/p.sum，再走原11/16混合链；不能detach归一化或把q误当裸softmax。原失败mean/NDU和所有新失败endpoint都保留。

原eval已经在旧实验中评估，并非新的未见确认集。后继不从其结果选择方法/超参；复用同一eval的通过只说明该冻结复验，不冒充首次独立泛化确认。若需要新的未见泛化证据，必须另冻结相应数据与门。

