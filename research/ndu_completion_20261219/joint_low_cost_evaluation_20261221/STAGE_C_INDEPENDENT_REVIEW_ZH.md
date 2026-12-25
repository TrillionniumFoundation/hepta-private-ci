# 联合评估评分 C 组及来源清单增量：独立静态审阅

## 结论与身份

已逐行审阅 score.py 253 行和 score_stats.py 104 行，并独立核对 eval_common.py 的单行来源清单增量；未发现确定错误。两份评分源码共 357 行，加上公共模块共作 3 次 AST 解析，没有 import、读取 validation 或训练原件、运行模型、执行评分或生成新的科学结果。

作者候选清单 SHA256 为 `6fa5a953cebfadd1a1452c34cb5a7c849ecf1b2147379bce860f3d58eab5161c`。score.py 的摘要为 `d3291be9bd304a5ff4699a6a97fbe795e1672c7a8c41534bb1eddd370d5cbace`，score_stats.py 为 `02fd5b8f623b05e18166294a20bd96407489efef38146bdb5c4408fa39607638`，实际文件与作者记录完全相符。

eval_common.py 从封存 A 版 `80ad2603…` 变为 `715152d469cb40740983e03c873f6b8ec0b746294b4126d6ad587aec94d2e62f`。独立逐字比较确认唯一变化是在 SOURCES 中加入 score_stats.py；所有函数、常数、计划和算法均未改。checkpoint_gate/laws/export 与原 29 行 PROTOCOL_ZH.md 仍逐字节等于 A 快照；paths.py 仍为已审核的 `bfab4aab…`。原 A/B 审阅文件保持不变，本报告明确记录这项后继增量。

## 1. 目标读取前的实际导出退出门

评分程序首先核源码 freeze，再核 export 执行回执的指定 SHA、实际退出 0、成功终态、完整/持久/退出确认以及相同发布和 freeze。随后对 export 全部成员和各策略嵌套 manifest 验证字节完整，核对总 RESULT 与 18 个 seed/policy RESULT、固定顺序、目标盲标志、输入身份和训练原件未变的记录。

每策略必须有六批 law，批次 offset/rows/文件名/摘要都与固定 359 行、batch 64 的划分一致；每策略 actual_paths 必须为 359。导出的 input_ids 还须满足固定形状、类型、唯一性和范围。上述全部通过之后，main 才把 targets_opened 置为真，调用目标文件 identity 并打开其数组。源代码没有在 gate 前偷读目标哈希，也不导入 generator、paths、Torch 或模型。

目标文件必须为固定 SHA，仅含 target/label/id；target 为 359×64 的有限 [0,1] F32，label 为合法 int64，id 必须与导出顺序逐项相同。之后以 F64 算术评分。这里核的是 gate 接线；实际父层仍需提供真实 export 退出回执，评分自身写出的 passed 也不能替代自身的实际退出。

## 2. 逐叶质量与图像展开

foreground MSE 使用固定权重 `1+3×target`，每张图以权重和归一化。质量按每叶 `正确文本×(1−该叶图像误差)` 计算，再乘终端 mass 求和；没有把“平均文本正确率”与“平均图像质量”相乘而丢掉关联。

320 叶顺序保持 STOP/T/TI/I/IT 的 10/100/100/10/100；100 叶 static_T 保持 `(i,j)` 的行优先顺序，j 变化最快。展开关系如下：

| 路线 | 最终文本 | 图像误差索引 |
|---|---|---|
| STOP | 初始 i | image0，与 i 无关 |
| T | T 后 j | image0，与 i/j 无关 |
| TI | T 后 j | image_ti[j]，沿旧 i 广播 |
| I | 初始 i | image_i[i] |
| IT | T 后 j | image_i[i]，沿新 j 广播 |

源码中的 correct0/correct1 和两个广播方向与此一致。静态 T 只使用 100 叶质量和 8992 MAC。dynamic 的路线费用仍为 6080/9568/14496/11296/14496，先按每叶质量和费用求期望，再算 `J=G−5e−6×MAC`。另存准确率与 foreground MSE 作为分解指标。

保存的 mass 和图像必须满足确切形状、dtype、有限性及合法范围；终端 mass 非负且总和在固定容差内为一。评分消费已由实际导出门绑定的 mass，不重新调用生成器；本静态审阅也没有把这些保存值预先视为已执行结果。

## 3. 实际样本与费用记录

samples 必须只含 id/token/image/macs/route。整数数组类型和行数固定，文本和路线编码合法，图像为有限 [0,1] F64。逐路径 MAC 必须等于已声明路线费用；静态策略所有 route 都必须为 T，并且总 MAC 和路线直方图须与该策略 export RESULT 一致。

实际样本按保存的 token/image 直接评分，不替换为完整期望或另一条较好路线。route_probability 为实际路线 one-hot。完整规律、greedy 规律和实际样本分别保存；没有利用目标在这些模式之间选择。

## 4. 完整表与配对口径

每 seed 有四种 dynamic 策略的 stochastic/greedy/actual 三模式，以及两种静态策略的 fixed/actual 两模式，共 16 组；三个 seed 共 48 个逐输入组。全部 18 策略共 108 批 law 和 6,462 条实际路径，必须全部评分后才通过总量检查。

pooled 先对每个 input_id 的三个 seed 求平均，随后才计算 joint 与 comparator 的配对差。对 actor_only/generator_only/initial_dynamic 均采用相同 mode；对 static_T，stochastic/greedy 完整期望对应 fixed，actual 对应 actual。这一映射已由父任务在任何评估执行前澄清，两个源码 docstring 和实现都明确记录；原协议未改，也不是看到数值后挑选基线。

全部 pooled 和单 seed 表均保留总体、十个 digit 类别、每输入差值，以及严格 F64 差值的正/负/零数量。没有 bootstrap、拟合、模式选择或声称 1077 个 seed×input 为独立样本。预计完整表为 48 个单 seed 策略行、16 个 pooled 策略行、640 个类别行、48 个主要配对行、480 个配对类别行、48 份逐输入配对文件和 24 个训练/验证初末差距条目；这些是静态计划计数，尚非运行结果。

训练与 validation 差距只使用源回执中已有的 initial/final training 汇总。动态按 stochastic、static_T 按 fixed 对齐训练目标；初始策略身份也按 arm 正确映射。实际训练 CPU/墙钟及完成更新数保留作为上下文，相同步数没有被写成等算力。

## 5. 身份与失败保留

评分结束时再次核对全部八源、整个 export 成员集、export 退出回执和已经打开的目标文件身份。任何异常使结果失败，后续策略不继续；已保存部分输出和 active 阶段留供诊断，不自动补跑或改数据。完整源闭包现已包括 score_stats.py，但首次生成/评分仍须由父任务冻结、发布并授权。

本审阅支持当前候选进入该流程，没有提供实际质量、改善幅度、显著性或速度结论。validation 是既有使用过的集合，报告不能将其写成全新独立泛化；这一解释在原协议、PLAN 和统计结果标注中保持一致。
