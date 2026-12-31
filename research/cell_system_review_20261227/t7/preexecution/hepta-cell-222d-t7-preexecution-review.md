# T7 独立事前审查：内部峰值、共同接受门与云封装

日期：2026-12-27。

## 结论及放行身份

**最终候选通过本轮事前源码、固定代数和归档完整性审查，可进入远端冻结。** 审查发现的已完成拟合摘要保留、运行后 manifest 身份和误重入覆盖三项问题均已修复；云启动标签也已与外部 provider 身份证明分开。

- T7源锁 SHA256：`ea21c37960d4b595e0fd6a12d4932763a63b022d72e11fe86e669d6019b38a86`。
- `cloud_entry_t7.py`：119,694字节，SHA256 `00f48921842e6c535997f6786d850ddf4c2ac53b8e3da7dc8313dbe291def13c`。
- 核对35个锁定源和37个payload成员；18个锁定Python源及生成入口的AST解析通过。
- 360项静态身份、归档、布局和固定代数检查通过。检查脚本CPU约0.104秒；人工源码审查另计。

本审查没有导入T7模型模块、调用目录或world生成函数、执行训练/native，也没有分配或启动云资源。源码审查通过不代表尚未产生的实验结果通过。

## 1. 目录、dtype和一次舍入

完整目录为三个绝对中心分子 `{9,27,53}`、两个符号、两个q和两个gamma的笛卡尔积，共24项。种子277001–277024及嵌套顺序预先固定，训练和assessment使用不同固定偏移。生成函数没有按目标值、训练或评估结果筛选、重抽的分支。

beta通过 `Fraction.from_float(0.6)` 取得该binary64值的准确有理表示。q、rho、中心及jitter均为Fraction，A、v、a及每个reward/terminal系数先完成准确有理运算，再分别调用一次 `float`。相同状态复制已经舍入的reward和transition。转移概率1/4、3/4及initial的1/2均准确可表示；gamma直接采用协议中的binary64值。

保存目标采用这些binary64常数的准确实数语义。系数舍入偏移由构造界控制，运行时浮点误差由保留的向外区间运算控制，两者分别核验。

## 2. 状态、动作与解析目标

状态和动作均按 `[-1,+1]` 排列，保留策略为

\[
\pi(-1|s)=(1-\theta_s)/2,\qquad
\pi(+1|s)=(1+\theta_s)/2.
\]

转移列也对应下一状态 `[-1,+1]`。共同参数 \(\theta_0=\theta_1=t\) 下，\(E[e]=t\)、\(E[s'|e]=\rho e\)，故terminal的第一次期望为 \(v(t-m)\)，奖励期望为 \(a(t-m)\)。奖励及转移与当前状态无关，第一次更新后两状态值相同，因此未舍入构造满足

\[
y_0=v(t-m),\quad y_j=a(t-m)+\beta y_{j-1}+\gamma y_{j-1}^2,
\quad U(t)=y_{10}.
\]

在中心m，全部y为零，且 \(U'(m)=aA_{10}+\beta^{10}v=0\)。本次通过符号对应和固定有理代数核对，没有为此生成任何T7 world。

## 3. 曲率、舍入及内部根

T7的最大中心绝对值加jitter为 \(425/1024\)，处于原构造证明范围内。本次又直接核对这一较小范围：初始和后续continuation值的绝对值小于0.11，且

\[
0.56<\beta+2\gamma y<0.64,\qquad |y'|<0.08.
\]

reward绝对值小于0.0003、terminal小于0.2，支持一次舍入误差界 \(\epsilon_R=2^{-65}\)、\(\epsilon_T=2^{-56}\)。舍入后状态对称结构保留，初始斜率仍大于1/32。由

\[
y_j''=(\beta+2\gamma y_{j-1})y_{j-1}''+2\gamma(y_{j-1}')^2
\]

及gamma严格为负，可得全区间严格凹，统一曲率下界

\[
\mu\ge\tfrac14(1/32)^2(0.56)^9
=1.322306994176\times10^{-6}>10^{-6}.
\]

固定Fraction计算还确认梯度扰动小于 \(1.49\times10^{-17}\)、根偏移小于 \(1.49\times10^{-11}\)。协议使用更宽的 \(10^{-9}\) 根安全带。

训练均值仍严格凹，其根位于各world根的最小和最大位置之间。所以不论12次jitter的具体抽样如何，根都位于 \(m_0\pm1/1024\pm10^{-9}\)。六个声明中心到1/32粗网格的距离都为1/128；扣除jitter和安全带后，至少仍为

\[
7/1024-10^{-9}=0.0068359365>0.
\]

因此内部峰值机制由整个分布定义保证，无须根据运行结果挑选种子。精确梯度符号的固定粗步更新会在峰值两侧相邻网格点往返；实际浮点方向和机制激活情况仍须根据保存路径核验，失败族完整保留。

## 4. 三臂、接受门与主比较

三臂共享训练平均梯度、maxabs归一化、初始状态、Q32 image、参数界及48候选上限。

| 臂 | 接受决定 | 拒绝后的处理 |
| --- | --- | --- |
| fixed_unconditional | 所有非零提议直接接受；共同门仅作诊断 | 保留下降、循环和预定最后相位 |
| fixed_monotone_gate | 共同Armijo＋floor门 | 保持状态及步长，停止确定性重复，记unused |
| monotone_backtracking | 完全相同的门 | 保持状态，整数减半；接受后不恢复大步 |

两个有门臂使用同一个 `acceptance` 对象和同一判断分支。复用的T6区间实现身份未变，包含有限性检查、准确Q32坐标和准确十进制floor包围。

广播梯度为两坐标导数和的一半；归一化后两坐标方向一致。共同位移d的真实方向项为 \(dU'(t)\)，区间接受实现使用tied导数，没有额外漏乘或重复乘2。

固定门拒绝后，数据、参数、步长和确定native image都不变，下一提议及门结果必然重复。提前停止保持其共同48次上限下的终点，同时如实留下unused。主比较adaptive对fixed_monotone_gate保持门一致，评价步长适应；实际计算量仍可能不同，不能据此宣称等FLOPs或全生命周期净收益。

机制资格由完整路径上的“拒绝后以更小步接受”和adaptive相对固定门终点的训练增益区间下界严格为正共同定义。这个字段用于报告全部族，不用于排除失败或重跑。

## 5. 数据顺序、预算及失败保留

训练数据无条件生成并保存，随后完成72个fit。各族内的三臂按预声明顺序轮换。成功路径先保存所有fit和native receipt，再写preassessment barrier，最后才生成assessment。训练过程没有assessment访问路径。

每个提议对应两次scalar native调用。拒绝及实际零更新计入提议预算；计算得到的零梯度在native前停止，但此次梯度/参考评价仍计费。上限准确为 \(24\times3\times48\times2=6912\)。初始/最终score、梯度、独立参考、候选score、初始和候选区间都有相应逻辑计数。assessment score数为 \(24\times32\times4=3072\)，包括初始状态和三臂终点。

本次发现的持久化缺口已修复：每个fit返回后，先将完整摘要append、flush、fsync到 `FIT_RESULTS.jsonl`，再进入下一个fit；成功时仍写最终数组JSON，barrier包含jsonl。中途失败因此保留已完成fit的终止原因、实际计数和计时。协议明确单fit计时在摘要持久化前结束，进程总计时包含其fsync与后处理成本。

native意图和返回继续采用fsync journal；unknown意图禁止重试且不按零次调用处理。云收集器收集results中的全部普通文件，包含新增fit流及部分候选/native记录。

assessment胜负目前由浮点score报告；协议要求随后独立核验全部符号。事前审查没有对尚未生成的数值给出验收结论。

## 6. 云入口与归档审查

构建器规范化源锁路径，保留 `t4/source`、`t6`、`t7` 层次，不把 `../` 写作tar成员。35锁定源＋T7源锁＋payload manifest恰为37个普通成员，每个成员长度、哈希和内容都与当前候选一致。生成入口准确等于模板的三项字面替换。本次只在内存读取归档，没有执行构建器、入口或提取函数。

child脚本为 `payload/t7/run_interior_ndu.py`，cwd为payload根。这样 `__file__` 能定位T7协议，T7→T6→T4的既有import链能找到原模块和image，结果写入 `payload/results`，与收集位置一致。

云端和协议限制完全一致：CPU240秒、child wall300秒、地址空间1GiB、单文件32MiB，外层360秒。入口大小低于262,144字节profile上限，payload符合128成员/4MiB源文件界。超时时只杀死并等待本次建立的child进程组。

两项云封装问题也已闭合：

| 原问题 | 最终修复 |
| --- | --- |
| child后从磁盘重读manifest作为expected基准，未检查其身份 | 保留执行前已验证的manifest，事后核对manifest本身固定SHA，并用原dict逐文件比较 |
| ROOT存在导致提取失败后，报告和归档仍可能覆盖 | 入口先拒绝已有ROOT、报告、stdout、stderr、artifact及符号链接；报告和tar采用exclusive create |

云child记录 `owned-cloud-launcher` 标签，物理provider由外部router生命周期证明。本地 `run_bounded.py` 的local标签用于本地复现，云入口没有调用这个本地包装器。

包装器也能成功打包失败child的部分结果。因此执行后应联合检查内层 `successful_child`、timeout/exit、来源变化、完整RESULT、输出manifest和native journal；外层退出0或传输完成本身不足以证明科学成功。

## 7. Colab优先的执行建议

根代理已确认本任务已有的正常HeptaRuntime compute router入口，并读取当前plan帮助；T4已有独占Colab成功收集和释放的记录。本审查无需再分配资源。

1. 将本版本35源锁、生成入口和bundle receipt远端冻结，核对远端入口SHA。
2. 为T7使用新的任务身份和新独占Colab CPU资源；不复用T4结束身份或无关会话。实际Linux/x86-64兼容性及物理provider身份以router记录核对。
3. 外层采用协议360秒，child保留240 CPU/300 wall及其他界，收集 `hepta_t7_artifacts.tar.gz`。
4. 若规划在执行前明确终态拒绝，可保留记录再评估Kaggle正常入口；执行状态不明时只查询原请求，不自动重投或跨provider重跑。
5. 收集后核验manifest、72个fit与持久流、逐提议native日志、预算/unused、所有接受门、机制资格及全部assessment结果，再释放本任务实际拥有的资源。

这个固定CPU模型不需要GPU。构造型机制实验的结论限于声明的一维已知目标，不外推普通任务总体、真实agent、独立数据托管或RSI。

## 8. 可复核文件

- [hepta-cell-222d-t7-preexecution-review.json](sandbox:/tmp/hepta-cell-222d-t7-preexecution-review.json)：最终源身份、逐文件记录、归档检查、固定有理界和检查结果。
- [hepta-cell-222d-t7-preexecution-check-v2.py](sandbox:/tmp/hepta-cell-222d-t7-preexecution-check-v2.py)：对应只读AST、归档和固定代数检查脚本；JSON记录其SHA256。

较早的三个未执行候选包由根代理完整保留。末尾空白调整后，v2检查脚本重新通过全部360项检查；上一版审查及原执行脚本保存在 `/tmp/hepta-cell-222d/t7-preexecution-review-candidate-3`。本审查仅放行顶部明确绑定的最终版本。新增说明README不属于执行源锁；核心35源及生成入口的字节身份仍须保持不变。
