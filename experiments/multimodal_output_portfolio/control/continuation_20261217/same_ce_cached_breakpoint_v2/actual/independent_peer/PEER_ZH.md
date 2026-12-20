# Cached breakpoint v2：实际保存数据独立复核

## 结论与实际边界

ROOT 的唯一正常 session 19035 已返回 exit 0；本审阅在该终态后只读其保存原件。独立 reader 一次完成 **28,729 项检查，全部通过**。本次没有重新求解 DP、寻找交点、选候选、计算 exp/log、调用模型或 codec，也没有导入原科学源、执行 AST/CI/H 或修改 ref。

独立结论是：固定 677d 生成器、原 95899 的 32 条有理质量下限及原 minmass/alias 域下，两类共 16 个根的 **保存指数下端系数 c⁻ LP 均由完整可行原解与完整可行对偶的精确相等闭合**。这不是从 RESULT 的 true 字段继承的结论。真实指数目标仍使用保存的严格区间包络；没有把 c⁻ 的有理最优值称为真实指数最优值恰好有理，也没有认定 D16 或共享 115 词神经策略达到该最优值。

## 固定执行身份与收件

- 科学源：5669be05d043fa7e2dd25fa329e985b760b68ace；INPUT：21464ac3129a2104e35fed9e26953054eee9aa2e。
- 父载体：9e2db537e39d1b316dfd6641a58b9093ef7066de；RUN：51253b5b6e0a2a05f1e1d078649b6545fba62cc4；PROCESS：076a357a2fe2041d06619972ebd6f497087ad009。
- ROOT 准备 commit：0e0507b38fb2d04a60d9d01c328088b4a2c35aae；正常 terminal chunk ae7f95。原始 LAUNCH_REQUEST/NORMAL_TERMINAL 全字身份进入 REPORT。
- 子 20 件共 **1,145,625 B**，父 6 件共 **21,954 B**。两份完整 manifest、每件 bytes/SHA/Git、前后原字不变及父/子 stdout、receipt、完整 argv 全部独核。父、子确实使用冻结的绝对 Python 3.12.16 与 `-I -S -B -u`；旧 v1 的不同 argv 历史未被替换。
- 11 件旧证据副本与原 v1 文件和原 manifest 逐字一致；408 个指数区间、584 叶、原始严格输入 SHA、677d 的 partition 两端与 CE 两端全部按各自证据角色绑定。原 `input_provenance_verified=false`、总体误差 unknown 保留。

## 独立算术覆盖

1. 从原叶 chance/quality 与缓存端点重建 360 个 c⁻/c⁺ 系数及四模态质量列；按原物理流量检查 112 个 public 等式、392 个不等式，并独立加入 feature sibling 等式得到 232 个等式。追加行又与此前独立 feature 矩阵 6ac5ddb9c48a6a62870afe7edf0d375ca18a0473 对照。原 32 κ 没有重置，根概率 1/8 只在全局汇总出现一次。
2. SEARCH 实际 **49 条 = 1 header + 32 query + 16 root 完成记录**。32 查询中 8 次固定 high、24 次交点；逐个展开完整乘子字典与 45 占用量，共核 **1,440 个新查询原对偶列等式**，同时核每根全部 E、minmass、四条质量残差以及 P0 互补。中间试探允许质量残差为负，未误判为已通过完整 floor。
3. 原 16 zero、原 16 final 与新 16 final 共 48 份完整证书另逐列核对；每份新 packed query 同样独立核原矩阵。没有调用原 minimal/propose_dual，证书的修改目标原解与对偶相等直接证明该保存试探的 oracle 值。
4. 逐记录核交点符号、正负 bracket、同一 λ 的两条旧直线共值、query 不高于旧共值、只替换对应原 extreme、严格 bound/feasible 更新与终止顺序。所有完整 root 对象均由保存记录和独立算术全字段重构。
5. 每域根 0/4/6/7 由已保存 zero 原解闭合；每域根 1/2/3/5 由同 λ 的两原 extreme 全 45 维占用量混合闭合。8 个新混合均满足所有原 E/F、全部四 floor、原 minmass 与 alias，且 c⁻ 原目标等于对偶目标；逐 F 行互补也成立。没有先假定只一个约束活跃即可最优。
6. 每个新闭合根都保留原 677d 可行 baseline；新 primal 与旧、新 dual 的比较顺序独核。每个完整结果的状态、query 计数、best dual、feasible、closure 和 last intersection 都与保存原件完全相同。本实际没有 UNKNOWN/失败根；reader 未把未知状态改称闭合。
7. 精确重新求得 D=3377596642099200000、H=1024D、S=2²⁰²。新 query 字典实际最多 42 值，共同分母最多 217 位、分子最多 232 位，低于冻结 47/285/320 界。保存规范化 Fraction 的独立解析最大 253 位；这是保存值范围，不冒称复现源码内部 262 位峰值。
8. 每根 c⁻/c⁺ 使用同一个最终可行占用量；共同分母 factor、全局 497 位门、1/8 平均及 width 都独立重算。16 根闭合后，剩余 cost width 精确等于同一占用量对保存指数端点宽度的加权和。

## 数值结论

下列小数只作截断显示；可审核的精确有理上下端点及差值完整保存在 REPORT。

| 固定生成器的松弛域 | 量化 CE 最优值包络的 20 位小数显示 | 相对原 NN CE 下端的量化增益上界显示 |
| --- | --- | --- |
| 完整 public history | 0.76900208162500644558 | 0.04870698548356198520 |
| 相同 actor feature 必须同策略 | 0.76822081237990060242 | 0.04792571623845614203 |

两域 CE 包络宽度均为 **217/2¹⁹¹**。该包络由 `center − log(upper-cost)` 与 `center − log(lower-cost)` 的相反端点方向得到；所有保存 log 端点的有理格、顺序、端点减法与旧基线差精确重核。**没有独立重算 log/exp 的数值包络本身**；其有效性继承固定 e51 区间程序的已审证明、实际源身份与保存执行结果。未量化两模型增益上界另加 2⁻³²，未把量化改进上界当原始目标无误差上界。

## 计数、资源与不能推出的结论

实际 32 entered DP 对应 32 完整、可重验的保存 query，8+24 的顺序和每根 entered/saved 计数相等；成功保存记录位于原调用返回之后。失败前缀没有独立的 DP returned 计数，不能仅凭 entered 推出返回次数。5 entered/5 returned log 与 480 保存 log terms 对齐，0 新 exp；没有重演源码的 118,325 内部 checks 或 353,193 work units 来伪装第二次求解。

子 receipt 的 prepublication CPU 2.355199613 s、wall 2.618259164999472 s；父独立观察到 child reap 2.858845097000085 s、reaped CPU 2.478451 s、child RSS 22,654,976 B。父 CPU 0.119158205 s、RSS 12,840,960 B 单列。完整 argv、父 AS 128 MiB soft/256 MiB hard 与子 AS 256 MiB、CPU/FSIZE/NOFILE、1 affinity、nice15、180 s child watchdog/200 s parent 自限均按 receipt 与 RUN 对照；不相加 RSS 峰值，不声称总 256 MiB/cgroup 或云私有 profile 已准入。

当前上界沿用原 minmass 连续凸包，**没有加入后来的 ratio<21 / cap10 / 50 顶点新域**。生成器变化、公共/feature 等价变化、原 κ 或费用目标变化都须重新建立包含关系与系数；该结果不是新训练接受、部署 adopt、总体统计结论或共享 NN 全局最优证明。局部 reader 与数据检查只写本独立 review 目录，原 26 件与 ROOT 原始记录未改变。
