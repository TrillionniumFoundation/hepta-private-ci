# NDU 多模态输出组合：V22 推导、实际结果与实现进展

本次把用户提出的 encoder → 生成初态 → NDU 动态输出组合，整理成同一任务下的受控生成、递归效用和质量可行集，并补齐联合梯度接口。实际实验给出了一个决定性的设计约束：只提高 NDU 数值并不能保证输出硬质量提高。

## 严格区间实际：NDU 上升，硬质量下降

固定原 48 个训练情境、共同初始 owner 和第 16 步 raw-aware owner，实际完成了 192-bit outward dyadic interval 求值。下表是便于阅读的十进制近似；严格端点保存在原 RESULT 的整数十六进制词中。

| 量 | 初始 | 第16步 | 变化 |
|---|---:|---:|---:|
| NDU J | 0.662204009662513 | 0.668245134291345 | +0.006041124628832 |
| 硬质量 H | 0.722141117581089 | 0.698500443811220 | −0.023640673769868 |

原整数区间直接满足 `J_after.lo > J_initial.hi`，同时满足 `H_after.hi < H_initial.lo`。所以原声明的 J 改善与初始 H floor 合取条件为 false；没有自动采用候选。

该实验解释已保存 binary64 输入为精确实数常数，并使用预声明的系数定义。它不是原 IEEE 程序的统一舍入误差证明，也不是新的模型训练、FD、梯度或未曝光验证。数值求值 normal 为 `1a2bb1048d1-49c7-40cb`，独立保存数据 reader 为 `1a2bb1d6d21-49c7-4230`，两者均实际 exit0。

完整范围为 96 行、48 张 terminal 表、2,016 个节点、1,920 次 cubic interval、737,280 次根端点步、8,400 次 exp interval 和 1,160 次 log interval。151 次调用、302 条请求/返回以及 812 个归档成员完成独立身份、计数、CRC/EOF 检查。完整 4,372,199 B 原归档已取回并再次逐成员核对，原 SHA256 为 `959e4f47c71557f06125ce829274a77ee60d2462a615a187acf0650c084f006a`。

源码中的已知 Python 3.14 SyntaxWarning 原样保留在数值作业的 172 B stderr 中；没有通过丢弃 stderr 改造成功条件。独立保存数据 reader 的两流为 143 B/0 B。

## 联合训练接口：三项更正已经合并

全文复审了 37 个编号公式和十项手算。V2 完整文稿与三个可直接阅读的章节保存了以下更正及旧原件：

1. 连续控制的 child-Q 全微分包含直接 `Q_a da`，再加后继转移、费用、law 和偏好路径。
2. 可变持续时间的隐式层 VJP 包含 `h_bar += lambda * (r - F_h) / F_y`，随后累加其他输入对 h 的真实依赖。
3. 状态别名造成逐历史最优性冲突，需要最优动作集合不相交，或明确只有两个动作且严格排序翻转。仅两个动作翻转不能排除共同第三最优。

完整梯度同时区分 raw、激活输出、physical state、实际 child values、policy logits、state-dependent 偏好、共享 readout 和 encoder 初态。可训练偏好不能通过自由效用平移制造改进；文稿给出其无界退化的解析例。HJB/QVI、停止和 reset 的结论保留相应正则性、可容许性及事件条件。

原理上的训练目标为：固定任务、偏好与收费，在逐模态质量、跨模态一致性和资源可行集内提高同一 NDU。一个总质量标量不自动保护文本、图像、音频和视频各自的交付要求。

## 实际工程状态

| 对象 | 实际已完成 | 当前未完成部分 |
|---|---|---|
| Q13 R7 | 已发布 21,201 检查、selected 24 批完整整数 join | 所有历史页重审、完整浮点模型和性能仍不由该结果推出 |
| Joint V1 | 失败前缀完整库存；最后第6次 forward 完整，下一 probe 请求未 ACK | 原20-forward矩阵未完成；不是FD失败 |
| Joint dense R1 | 原科学矩阵和预算保留；11项有限表示检查通过 | 新科学矩阵尚未执行完成 |
| Joint R1 源安装 | 原安装退出124；独立只读库存确认241件全部同字、无缺/异/额外件 | 原权限封口只完成44件0444，197件0600；独立资格和权限封口另行推进 |
| H2 原数学 | 九项原数学检查通过，原完整 reader 超时保留 | 全部独立保存数据验收仍开放 |
| H2 分片 V1 | 62成员源安装通过；PLAN真实运行并保留完整失败 | 300秒工作段在目录快照耗尽；没有启动 worker 或 join |
| Hard-floor V1 | 完整源码安装成功 | 全局先前执行 registry 仍未知，科学启动未发生 |
| Active-mask | 真实 skip 的接口、完整VJP、费用合同和固定资格设计已封 | 当前包明确 runtime_complete=false；完整 producer/reader 正在实现 |

Joint V1 的累计唯一 skeleton 达到 16,584,463 B，距 16 MiB 上限只余 192,753 B；失败 fragment 没有完整保存，不能补造其精确大小。新表示保留 i64/f64 原字、容器实例与别名，尚不能以源码评审替代完整实际矩阵。

H2 分片 V1 的原数学 INDEX 在失败关闭时仍为同一 SHA；新 PLAN 的 INPUT_FILES 和 JOURNAL 都是 0 B。原代码在第一个目录快照 checkpoint 前构造 eager `sorted(rglob)`，此前还读取全部 graph 描述；现有计时不能分别归因于这两段、I/O 或调度竞争。关闭时 inventory 仍使用已过期的 work callback，修复同时处理这一错误。原数学不需要重算。

## 真正的计算分配

现有连续 gain 控制 raw 更新采用量，但 gain=0 时仍计算四个 candidate 并支付实际成本。新的 active-mask 设计把离散“是否执行”与连续“采用多少更新”分开：inactive 不调用 candidate，raw/output cotangent 分别 carry；active 分支完成真实 VJP，并将共享 feature bar 汇总后只调用一次 readout PB。

公共 parent、baseline heads、warmup 和已经发生的计算仍按实际记账。跨 mask 的选择是离散控制，不能用跨边界 centered FD 冒充固定 active-set 的普通导数。当前规范价格也不是实测硬件价格；算术调用数、测得延迟与完整研究保全开销分别报告。

## HIA 的作用与原目标距离

HIA 可作为明确 dtype、shape、law、费用和 forward/VJP 生命周期的底层执行接口。当前 Q13 的有限整数资格与 native C0 的有限统计量/VJP 都有各自实际范围；它们不等于完整 encoder/generator、四模态 codec、exp/tanh/隐式根、随机首达或整个 BSDE 已获得同等级后端资格。

仍要继续推进的主线是：完整 encoder/generator/actor 联合训练、真正改变执行路径的计算分配、逐模态硬质量与跨模态一致性、冻结后的自然验证，以及整个后端的数值、资源与产品接入。原 44 项 blocker 的 ID、退出要求和历史证据全部保留，尚未全部闭合。

本次没有创建定时续研任务，也没有把一个长作业的等待时间计作连续研究20小时。GitHub 提交保存已经完成的推导、源码和实际结果；每一项科学成功与源码准备、失败观察分别记录。

## 来源

实际数值与计数见同目录发布的完整源、原 RESULT、RECEIPT、normal、独立 saved-reader 结果和 ROOT_SAVED_REVIEW。Merton 1971 的受控状态与组合结构，以及 Duffie–Epstein 1992 的递归效用提供理论背景；本项目的生成、费用和梯度推导由文稿逐项给出。

- Merton (1971), Journal of Economic Theory, DOI: https://doi.org/10.1016/0022-0531(71)90038-X
- Duffie and Epstein (1992), Econometrica, author source: https://people.bu.edu/lepstein/files-research/SDU1992.pdf
