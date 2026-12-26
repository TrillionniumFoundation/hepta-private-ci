# 主干与两条细胞效用研究分支的增量审计

[上次范围](REVIEW.md) · [主干 1ff17972](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1ff179725961c5d5ddff85e402868ece00ecab0e) · [本分支 7253609d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7253609da585a08411061ff633441402127c2aa3)

本次快照相对上次有 11 个头移动，未新增、删除分支。主干 19,711 个路径，按路径共 330,733,279 字节。实际完整核对 18,892 个不同文件对象、325,676,256 字节。6,970 个 Rust 路径，25 个 HIA 路径。102 个变动都在 WSP，含新增的 [NORM159](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/native_norm159_v1)，报告记录的是同一个内核在两种角色上跑 26 组数值输入。[主干复核](pairs_main.json)包含每个移动头的对照提交及变更种类。

[5,905 个分支](tree_pairs.json)共 5,901 个提交、5,865 棵根树、95,838 个目录对象和 331,409 个叶对象标识。按[原过滤规则](pairs_sources.json)[重读](pairs_read.json)135,484 个不同文本对象、1,989,270,836 字节，另核对存在路径别名的 [114 个 Rust 对象](pairs_supplement.json)、2,040,940 字节。主干逐对象核对与分支重读有重叠，不将字节数相加作为覆盖率。保留原排除规则，没有导出历史私有档案、日志和配置材料。

[同树定位](pairs_links.json)再次检出内核与学习所有者同在一枝，仍只有本研究树。主干及 [Rust 集成头](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/65311ab3a6a0194b2dbf53a37ffa72df3529da06)均有角色、分裂、迭代及带学习执行四个原有声明。按具体 Rust 名称查找，不能排除不同命名下的等价实现。另一个集成头 `22d9f881` 涉及 36 个 Rust 路径，包括记忆来源和评估测试，需要在采用时固定同一候选重新联测。

## 教师切换有没有额外收益

[学生与教师模拟](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/323504fc2885824434992043ca70601e23221ff1/research/cell_utility/neuro_joint/student_teacher_anytime)通过了其预设的单次选择标准。下表按不接收结果位的轨迹、每台 512 次机会、曾越界即建议切换的版本。每组 16 块，每块 48 台，共 393,216 次模拟任务。动态组根据公开历史调换教师。固定组使用一位教师，学生同样可以在获得足够证据后建议切换策略。

| 指标 | 标准 | 异质 |
|---|---:|---:|
| 动态组建议数 | 250 | 284 |
| 固定组建议数 | 251 | 291 |
| 两组都建议 | 248 | 282 |
| 只有动态组建议 | 2 | 2 |
| 只有固定组建议 | 3 | 9 |
| 动态组建议带来的每项未来期望增益 | +0.00061883 | +0.00103956 |
| 固定组建议带来的每项未来期望增益 | +0.00062130 | +0.00106935 |
| 动态减固定的观测期读取次数 | +115,835 | +121,876 |
| 动态减固定的观测期每项计费后得分 | −0.01594083 | −0.01101041 |

[独立程序](pairs_compare.py)读取两个提交的公开结果，核对 Git 对象身份以及选择表与结果的 SHA-256 绑定，按设备重算首次越界、终点越界、回落、节省的观察数，并对齐两种策略的选择交集。逐教师按记录中的正确次数、读取、颜色查询和联合调用重算计费结果。对未来期望只核对其有理数恒等式，没有重新生成模拟世界和真值。[复核记录](pairs_compare.json)保留精确分数。观测成本和未来期望属于不同时段，在指定未来使用次数之前不能直接相加。建议可以有效，增加教师数量没有在这组对照上带来增量。

[另一路付费询问](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/59eb3fff3c1d2102860a2ea7f1972f4c9ca1752e/research/cell_utility/circuit_transfer/REQUEST.md)在 39 次询问中改了 17 个输出，改对 2 个、改错 5 个。选择分为 457/1200，相对岭回归 79/200 低 17/1200。计入价格后差距扩大为 1747/85200。该组已公开，不进入新的确认性选择。

## 对七项职责的影响

PERC 和 MEM 共同保留决定询问前的可见状态与原任务引用，PRED 分别预测改对和改错的概率及损失幅度。CTRL 和 ACT 联合登记实际购买次数、执行是否发生以及两种动作的机会差。[预留上界](PENDING.md)只能控制风险。VERIFY 用[交错时钟](OVERLAP.md)处理两期迟延，采用前应检查完整反馈假设。LEARN 必须同时保留固定教师、动态教师、冻结父代和重置改进器，同预算比较后代 B 到 C 的迁移。当前两份研究都未证明迭代升级改进器本身优于固定算法。

[分支遍历](pairs_tips.py)沿用 [上次四步流程](review_tips.py)，将 `tree_station` 等更换为 `tree_pairs` 等快照。复算[主干](pairs_main.py)需要这两次引用表以及对应对象。成对对照只依赖两项已固定提交，在本目录执行 `python3 -B -S pairs_compare.py "$TREES" "$OBJECTS"`。若复现副本具有完整对象，两处可以指向同一仓库。
