# 连续参数全覆盖：有限 cell reference v2

本包实现已审全盒 Lipschitz 证明的一条有限路径：完整参数盒 `[-1,1]^3`，最多四次二分、九个 cell／中心、十八张完整值表。真实目标固定为概率约束 `G+`、gamma=1、h=1/4、beta=1/2、固定请求测度各 1/2、计算单价 1/2000、物理时间单价 1/1000。

作者交付为 **SOURCE_ONLY**：没有执行图生成、求根、producer、reader、项目或 H 任务；actual 均为空。父实现历史实际不能继承为本包通过。

## 两个入口

`RUN_CELLS.py` 每中心重新生成完整 564 节点、814 动作的 history 图，计算全部动作最优区间，再按 first-max-lower 展示标签形成完整固定策略，重算该策略自己的 children、值和费用分解。标签不必为真最优动作；重评 own lower 才是可行下界。每中心 104 Flow × 两端点 × 两张表 = 416 个根对，最多 3744。

`READ_CELLS.py` 在另一新进程独立核所有保存关系，不导入图生成器、producer 或求根核。它从 primitive 重建状态、law、费用和两种值递归，检查平方端点，重放完整分区，并拒绝 16 个完整非 no-op 错误输入。共享范围是固定 ABI 和字节 I/O；数值验证来自独立父 reader。

两入口只用标准库和本包 vendor。正式命令为 `python3 -E -s -S -B -u`；入口也在任何项目导入前禁写 bytecode。源目录拒绝额外文件、目录和缓存。

## 本版上界

每格使用 `min(0, parent_upper, center_optimal.upper + sum(radius[j]*L[j]))`。L 是已证完整 optimal 值的全盒界，允许动作切换；不是固定策略梯度外推。全局 lower 为已算中心 own lower 和解析 all-Stop lower 的最大值；cover 最大 upper 减 lower 为剩余 gap。局部 q-box LP 和近似值残差上界未在本版实现，不从随附更强理论冒认这些功能已通过。

## 提议 journal、HOLD 与失败

producer 的 `COMMIT_SPLIT` 仅为**待独立 reader 验证的提交提议**，没有获得独立 child 准入。左右 child 全部原件写完之前，parent 始终留在提议 cover。reader 重新核完整 child、几何并集、upper 和每个中间状态，全部通过后才可授予本次完整 cover 数学资格。

完整搜索及 reader 通过后：gap≤1/1000 为 `CERTIFIED_EPS_REFERENCE`；四次 split 后仍较大则为 `BUDGET_HOLD`，并保留有效上下界。这不表示没有连续全局界，只表示未到登记精度。

中断、超时、资源门或异常是 `FAILED/PREFIX_HOLD`。外层尽力保存最后完整提议 event、文件 pin 清单、不可退款额度及错误；不产生成功 receipt，也不把 FOUR_SPLIT_CAP 当异常原因。本版没有独立 prefix reader，因此失败前缀内的可解析 gap **不获连续 gap 实际资格**。硬截止后无法承诺继续保全。

## 来源和范围

`provenance/PARENT_BYTE_MAP.json` 的 14 个父模块与 MF27e7 原字相同。固定 CELL_INPUT 的 SHA 为 `af0e1848d292e84c554cc5dcf543ce35b22eb3350814cd8ad1075ccb2d4d1059`。新 source MF、输入和根 review 必须完整绑定。

source、producer、reader 输出双向隔离，读者在任何写入之前完成父来源准入。root 对真实外部工具响应语义负责；reader 另核严格 exit0、整个 stdout=receipt、空 stderr、完整原件清单、source ZIP／源前后／当前源。producer 自报 passed 不代替该门。

本包提供有限 full-history feedback 的界，不保证共享神经 actor 能实现全部决策；不修改项目权重。旧 gamma=.8 排名不用于新目标。文件 fsync 和当前读回不声称抗整机断电的目录耐久性。

## v2 唯一执行变更

v1 producer 已完成，但独立 reader 在 negative 阶段遇到真实 SIGALRM=14；旧部分正例不能升级为实际 gap 准入。该版本仅把 reader 工作／关闭上限改为240+60秒、绝对300秒、CPU210/240和外部timeout330；producer仍120+60/180、CPU90/120、外部210。六数学模块、十四vendor、固定CELL_INPUT、16负例和epsilon逐字不变。新source/output namespace与MF独立，不接受v1 producer作本轮父实际；根须新跑完整producer和reader。旧源码ZIP、MF、ERROR和FAILURE_PROCESS原字均在provenance。旧输入中的v1 task是保留的数学登记，不是本轮执行身份。
