# 第一世界有限联合策略包：冻结前实现说明

这是隔离的研究组件，尚未接入正式 HeptaRuntime provider。它将既有根随机门与实际 affine159 HIA 调用接在同一完整策略版本下。完整 encoder、跨世界泛化、交易权限以及外部动作消费的 exactly-once 不在本组件内。资格执行结果另存，不能把本文的待执行检查当作已经通过。

## 固定对象与质量范围

仅允许两个已经研究过的完整对象：

| 对象 | 159 个 F64 参数 | 根阈值 | η |
| --- | --- | --- | --- |
| `read_reserve_k0` | `d4e8466c8b8b0a56ddc75251adfc4c659410b9ca0af2de5d5ab22fefd9e54869` | 0 | 精确 1 |
| `maxmargin_k32` | 原 native optimizer 产生的 `095c187c6f67fa925c8d5c50a390e4efea905b27e1d8ca751fae011f0658a755` | 427465620 | 精确 1 |

K0 的根动作是 **SUBMIT_0=4**，不是 STOP=0。K32 的实际 WAIT 概率在均匀 u32 假设下为 `427465620/2^32`；K 与 159 参数独立。本轮不重新选择权重、阈值、η、数据或半径。

质量记录的含义严格限于：同一 source 图、两个已经曝光的转移 law 的既有预算结果，以及本次同八行、完整六路 Q192 分数和目标动作的实际 owned/native 一致性。K32 的 secondary J 低于 K0 是保留的负面事实。它没有通过“两 law 质量非退化”门，也不授权生产采用。此前 K+1 风险拒绝证据由固定原结果继承；本组件不重新计算 PMF、LP、DP 或总体置信界。新增抽样、验证、编译和内核的物理计算成本没有加入原 NDU 目标。

## 真正复用的接口

`joint_bundle.py` 直接调用官方 `OwnedSlotLeases`、`OwnedEpisodeRootCoin` 和原 `affine159_q96`。根门源码和 codec 均原字节复制。只有 root、affine 两个实际执行的角色；没有注册不执行的 patch/quality 角色，也没有用模拟内核代替 native。

旧 alpha48 generation owner 的单 head CAS、不可变 generation 和失败 fence 模式作为实现依据，原文件保持不变。本组件采用新的有限 159 bundle schema；没有冒用旧 synthetic 格式的生产权限，也没有改旧 confirmed_owner_v3 的候选常量。

用于资格的编译器 324 个固定文件属于 Hepta `4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3`。该本地子集未包含另已发布的根门 coordinator，因此 qualifier 仅扩展 `hepta.__path__`，加载 `additions/hepta/hia_episode_root_coin.py` 的原字节；其发布提交为 `bd66bc316647cbc5e031397e2182dad87778ded9`。没有修改已有安装、源树或服务。

## 内容绑定与调用

policy body 绑定完整参数身份、η/价格/特征顺序、fixed decoder、合法 mask 与最低索引 tie、八行特征与 q0、根状态、阈值、数学证据、两个实际 adoption/slot/generation/artifact、实现身份、稳定 namespace 和物理 journal。八次 owned affine 核验完成并安全 close 后生成绑定 body 的质量记录。根 manifest 再引用 body、continuation 与质量记录，避免自引用哈希环。外层 bundle 引用全部这些对象。

编译/adoption 使用真实 HIA 验证、encoding 和 evaluation 门。它只准入本次两个内核，不代表采用新策略的收益证明。`stage` 把两组参数分别送入真实内核，逐行核全部六分数；`publish` 只有一个 SQLite 提交，选择整个不可变 bundle。

host 必须提供可信状态身份和观察。适配层自己取冻结的 53 维特征、六路 q0、mask、参数与 codec，调用者不能传任意函数、参数或 native buffer。原归档的子图已只读核对：根 WAIT 后为 `2 → 9 → 23 → 66 → 149`，然后 emission 10/38/39 分别到 389/392/391。三个终端动作分别为 STOP=0、SUBMIT_0=4、SUBMIT_1=5。八行不是单条访问八次的轨迹。三条实际资格路径覆盖它们，环境分支由可信 host 指定；没有模拟或检验分支概率。

## 物理 journal、并发与恢复

同一 HIA SQLite 数据库持有 head、generation、episode、root draw、owned acquisition 与 invoke 记录。每个 episode 在抽样前固定整个 head，后续步骤不会重新读取新版本作为自身归属。terminal decision 返回后仍阻止发布，直到绑定该终端 receipt 的完成确认和安全 close 都提交。

每个公共 mutator 都持有同一个 journal-bound `flock`，覆盖整个操作和 native 调用。lock 文件须为当前用户所有、0600、零长度、单硬链接普通文件；数据库与 lock 的路径摘要、device、inode 都被绑定。另一进程/控制器在 SQL 写入、建 owner、抽样或 native 之前收到 BUSY。同一 controller 的线程串行。只读 open/inspect 不取得排他锁，可在另一个 mutator 暂停时观察已提交状态。锁是合作式组件互斥，不是对管理员直接修改 SQLite 或调用底层 HIA 接口的鉴权。

SIGKILL 会由内核释放该进程锁，保留原请求。已完成 owned 回应可以用原 key 读回；pending owned invoke 始终 UNKNOWN，不能重执行、换 owner/key、重新抽样、终结 episode 或发布新策略。只读观察不把 UNKNOWN 转为成功。关闭只释放已知安全 lease，保留 pending root lease。丢失或替换 journal/lock 文件不自动创建新的恢复身份。

部分 acquire 失败仅在“没有任何已提交 draw、没有任何 owned invocation、没有已完成源步骤”的条件下允许显式 unstarted abort。它仍消费原 episode/key，不能利用 abort 重新抽样。缺失 owner 不会被补建成关闭成功。末尾再次检查 draw 表和 owned 历史。

`rollback` 先提交 fence，再验证祖先完整 bundle，并把整个祖先作为新的单调 generation 发布。祖先缺失或损坏保留 fence。恢复只接受原 operation key。参数是不可变对象，publication/rollback 选择字节并不原地改写字节；这与 F32/F64 inverse patch 的参数恢复证明是不同操作。

## 冻结资格计划

`qualify.py` 只在新的本任务 `/tmp` 目录和临时 SQLite 上执行。源与协议先冻结，之后单次执行，失败保留而不自动重跑。

- 主 journal：两组参数各八次质量检查；三条完整来源路径；K0/K32 根分支和整包回滚；四个 root SIGKILL 窗口；publication COMMIT 前后与 rollback fence 中断；部分 acquire 与源码祖先损坏控制。预期 **44 个 complete owned 用户内核调用、0 个 active lease**。
- 原生丢失 terminal 的独立 journal：八次来源质量检查，再实际运行一个 root 内核，故意在 owned terminal commit 前 SIGKILL。预期 **8 complete、1 pending，实际用户内核共 9 次**。重试、发布、重抽和 root release 均拒绝；安全 close 仅释放空闲 affine，保留 1 个 root lease。这是预期阻断，不伪装成清理全部成功。
- 在现有 SIGKILL 暂停窗口让父、子两个真实进程竞争。父进程 mutator 必须 BUSY，不能增加 draw、owner 或用户内核调用；只读观察必须仍可用。
- 并发同 key、内容冲突、错误 η/K/参数/特征/物理 journal/质量范围、错误状态顺序、旧 episode 重新解释、未确认 terminal 与 UNKNOWN 均分别拒绝。HIA 的 formal admission workload 另计，不混入上述 owned 数目。

完整科学原结果、参数和旧失败保持不动。原始 SQLite、native journal、进程日志和动态配置只进入私有证据包；对外摘要去除主机路径，明确上述 scope。
