# 固定保存原子律 gate 上界：独立源码审阅

## 最终结论与修补记录

已完整阅读 saved_law_bound.py、THEORY_ZH.md、PROTOCOL.json 和 execute_once.py。最终版本在所声明的有限保存律范围内，未发现剩余阻断性代数、区间方向、策略类或执行源绑定问题。此为源码审查，不是数值结果通过。

初审发现执行器虽保存了已核源快照，却仍从原目录启动科学脚本，且未核 child 返回的科学源 SHA。根代理保留原 b22ac64f… 执行器，修为 23f9de7c…：从 snapshot 启动，并核实际 child 的 source_sha256、input_sha256 和 input_bytes。本审查逐字确认只有这两处预期修改；科学源、理论和协议三个文件均未变。原 REVIEW_INITIAL.json 保留该发现，最终 REVIEW_FINAL.json 绑定全部四文件。

## 一、策略类与基线

固定每个 context 的 stop/query 条件输出律后，
M(g)=半数Σ[(1-g_i)M_Si+g_i M_Qi]。
每个凸组合不小于两端点最小值，逐 context 取较小端点同时达到，因此最优矩正是半数Σmin(M_Si,M_Qi)。

允许每 context 独立 g_i∈[0,1] 包含确定性端点。若两个 context 具有相同可见特征，实际共享 gate 还需取相同概率；当前 free box 放松了限制。因此排除这个较大类也排除其共享 gate 子类，但 free-box 最优本身不自动构成部署策略。这里不允许 gate 偷看未来事件、token 或真实 target。

query 将两个观测分支的 hidden-target/token 联合原子一并求矩，未把有关联的随机量拆成边际。改变生成器、decoder、通道、奖励或后继策略会改变这些条件律，超出本片范围。

static bypass 在 stop20 保存净奖励上统一增加精确 binary64 PRICE，所以基线矩乘 exp(-eta PRICE)，方向正确。若最佳 gate 矩仍严格大于基线矩，则所有 gate 的 CE 都严格较小，CE>=baseline 或 baseline+delta（delta>=0）的约束即无可行 gate；无须把 CE 当作 NDU 主目标。

## 二、保存律的边界

mass/reward 以其保存 binary64 字的精确有理值解释，每个 context/action 单独归一化。该操作定义一个明确的有限概率律，不是原浮点质量和天然精确为 1 的宣称。

static19 同样由本片明确的奖励平移合同定义，原报告 CE 只作历史显示。正文已明确：没有原机器评分误差外包络时，不能把这一精确实数保存律结论扩写为原 F64/libm evaluator 全类严格排除，更不能扩写为未知总体后验或改变生成权重后的不可能性。

## 三、指数与组合区间

对 y=|z|≤8，Taylor 正项和 S_64 为 exp(y) 下界。余项第一项 t_65 后的比例依次为 y/66、y/67、……，故余项不超过 t_65/(1-y/66)。源码全部用 Fraction，不通过 float 选定上下界。

负指数取 [1/U,1/L]，因 L>0 而端点反向正确。再以整数除法把下界向下、上界向上投到 2^-96 格，只扩大区间。z=0 的 [1,1] 与缓存复用均保持同一数学对象。

正权加权、除以精确正总质量、坐标单调的 min、正区间乘法和 gap 相减，所有端点方向一致。只有 exact Fraction 的 lower_gap>0 决定排除。float/math.log 的 display_only 字段不是有向舍入的 CE 区间，也不参与 outcome。not_excluded 只表示此固定界未排除，不能改称存在可行 gate。

## 四、既有输入的准入检查

唯一附带运行是对旧 SAVED_NUMERICAL_READBACK_V1.json 作只读身份、schema 和 domain 检查，不导入科学源、不调用指数界、不归一化动作矩、不生成新 gap/CE。

已核 104476 bytes 和固定 SHA；180 原子完整覆盖 2 context×3 branch×3 target×10 token，无重复/缺失。每 context stop20 为 30 原子、query37 为 60 原子，原 work 全部匹配 20/37，质量全正。Fraction 最大位长为 mass62、reward55，满足64位输入门；所有原奖励满足 |4r|≤8。进程回执和检查源码独立保留，未重放旧 Optional graph。

## 五、实际执行器审查

最终执行器核 expected manifest、固定四源和旧输入，再保存源和输入快照；只创建一次 first_analysis_q1；实际启动已保留 snapshot。返回后再次验证 child 报告的源/输入身份及 CPU/AS 限制，非零退出或不完整状态不能报告 completed。

35秒预算从 parent 准入开始计，开日志后、Popen 前再次检查，Popen 返回后按剩余时间等待；CPU20/25秒另计。组终止、终止不确定状态、全部既有前缀、ZIP CRC/逐项 hash 和2MiB归档后运输门均已读核。上述是源码接线核验，不是已经测得的资源执行结果，也不声称 I/O、cleanup 或归档具有通用35秒硬实时上界。操作系统 I/O 失败仍可能导致保全不完整，不能由源码保证绝无该风险。

## 六、明确未执行

本审查共执行0次新指数界、0次新动作矩、0次新最优 gate gap/CE、0次模型/梯度/训练、0次新数据或确认集读取。初审问题在本片首次数值执行前修复；原版本和审查记录保留。后续首次运行必须先完成根代理不可变发布，结果和失败均不得事后改阈值或重标为成功。
