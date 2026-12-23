# B 组：独立格点参考、完整单行审计和实际路径一致性
状态：SOURCE ONLY；只允许文本、AST 与字节身份检查。三源不导入、不枚举、不运行模型或 Fraction 案例。
本组依赖 A 原三源；A 不修改。解释器、原模型和全部输入身份由后续 C/D 的首次科学导入前门绑定。

## 独立参考
`exact_law.py` 不导入 Torch、NumPy、原 path_law 或 qualified compiler。它将每个实际 binary64 分量变为 Fraction，按精确总和归一化；单独以 Fraction 的有号 ceil 推导剩余中点区间。先为正支持保留一个 cell，Q=2^52。
`registry_from_arrays` 消费 C 已核 dtype/shape 的九族旧保存数组；保存 count 必须逐值等独立结果。新节点则在 A 的 compile_node 同时核原已资格 compiler 与本参考。不能以旧 cache_hit 跳过本次独立检查。
`history_law` 独立按 root 三动作与两个续动作展开，不调用原路径枚举函数；320 个历史索引为 STOP[0,10)、T[10,110)、TI[110,210)、I[210,220)、IT[220,320)。I 后 T 保留 initial i 作为转移上下文，终态 token 为重新抽得 j；TI 使用 T 后 j。
各历史最多四节点，q+ 统一分母 Q^4=2^208；较短路径补 Q 因子。所有 320 位置（含零质量）保存，分别核 P* 与 q+ 总和精确 1、正支持相等。q 分子用四个 uint64 limbs；P* Fraction 可用显式有号十六进制保存。
这里是带路径/费用标记的历史 law；旧 BATCH 没有完整图像字节，因此不能称已测共同输出 atom TV。C 另计算每 leaf 的精确 binary64 reward 差；二者不可混淆。

## 后验实际调用
`full_row.attempt` 仅收公开 x、冻结模型、arm 切换回调和 checkpoint，不收 target/label/旧树；目标在 C/D 的 30 个实际定向路径完成后才解码。
每输入一次 draft；10 个 root T 和 10 个 I→T；10 个 root I 和 100 个 T→I；264 个生成器 Linear、240 个实际 actor。先原 actor 与物理分支，后固定 c actor 复用已经返回的同一公开状态；两端 120 组 feature 必须逐字相等。
每行实际 generator=611872 MAC，actor=69120 MAC，总 680992 MAC/504 dense。全部分支即使零概率仍执行和计费。共享 prefix 的返回值只复用已经实际执行的调用；TI 不按相同 j 免费合并。
反事实操作仅属于 audit；每个 State.spent 保留其路径费用，累积 audit MAC 不进入特征。每个终态通过 A.terminal 核 paid STOP/双-refinement 费用和 payload 原字节。
独立数组包含 111 个实际 image payload、320 token/route/path-MAC/image 索引、全部实际概率/logits/counts、120 个 feature 和 draft 关键值。所有 Linear/input/output SHA、attempt/return/validation、q 编表完整表和耗时保留在行记录。
finally 即使失败也尝试恢复原 arm 和 observer；两个恢复失败与最初异常分别保存。物理行 complete 不是整轮通过，后续 law/区间/输出/Owner 仍须全部成功。partial 数组允许含未写 nan/-1，仅保存失败证据，不能纳入成功统计。

## 30 路径交叉核
`witness_compare.py` 仅在实际路径返回且该 seed 第 0 行完整审计完成后运行，不额外 forward 或编表。每条路径当前概率、q 表、定向左端 cell、全部 decision 字段与最终图像/token/route/MAC 逐字核；恢复事实须真实为 True。
对 STOP/T/TI/I/IT，每 seed 两端各一条，共30；i=0、T 后 j=1。它们是明确 directed witness，不是自然抽样或收益估计。新 witness 不重放旧222条。
当前只预声明 B 算法与计数；没有生成新 law、输出、通过结论或性能数据。C/D 必须分别保存每 seed 原严格 LB 向下截断、完整误差扣除、新区间、旧区间独立核与所有负项。

