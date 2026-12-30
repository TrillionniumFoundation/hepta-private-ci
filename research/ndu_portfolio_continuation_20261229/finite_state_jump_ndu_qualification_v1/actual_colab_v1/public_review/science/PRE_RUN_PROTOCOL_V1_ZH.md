# 有限状态跳跃 NDU：预声明纯 Decimal 资格 V1

## 1. 当前状态与依赖

本包为 SOURCE_ONLY。作者只写源码、解析 AST、核字节身份及固定整数计数；没有导入候选、计算根、ODE、模型或原生代码。实际执行须由既有唯一执行者在源审、完整冻结与运输门之后发起一次。禁止因结果更换样例、步数、精度、门、超时或重试失败科学。

理论依据是有限状态 V2（17769 B，SHA-256 c7e4a7ba7e073af1f0f460e1cf3eafcf9d24cbb051e4a8e89928181193c0416e），连同其 SOURCE_FREEZE_V2.json 原字节封存在 basis/。旧 Hybrid、HCSN、8 层 generation 加 1 层 setup、现有 native 和任何实际结果均不改。本包不把有限状态 Markov 假设外推到原连续 decoder。

这是独立的 Python 标准库 Decimal 实现，不调用已资格 Rust、Torch、SciPy、外部求解器或旧隐式 autograd。它验证固定小例与定理关系，没有部署权；所有结果的 authority 为 DENY_ALL。它没有把有限实验替代数学证明。

## 2. 固定模型、域和时钟

cases.py 固定八个模型，T=1，状态数为 1/1/2/2/2/3/2/3，总动作数 26；其中 lambda 非零动作 19。名称及角色：

| 模型 | 角色 | 参考 |
|---|---|---|
| decay_bias | 单状态线性衰减、累积误差反例 | 独立闭式 |
| scalar_nonlinear | 单状态非零 lambda | 显式生成元 Euler |
| two_state_linear | 双状态线性跳跃 | 独立闭式 |
| two_state_control | 双状态、每状态两动作 | 显式生成元 Euler |
| two_state_risk | 非零方差与 beta | 显式生成元 Euler |
| three_state_control_risk | 三状态控制、稀有非零转移 | 显式生成元 Euler |
| risk_boundary | beta M=1 与下盒面等号 | 显式生成元 Euler |
| three_state_zero_rates | qbar=0 与多个确定动作 | 显式生成元 Euler |

全部参数和生成元行在 cases.py 逐字固定；没有随机种子、采样或训练。输入十进制字符串只接受长度不超过 24 的有限普通十进制，非浮点传入。域检查采用本资格声明的**充分子域** R <= (rho-lambda) M；它比理论精确条件 R <= rho M-lambda logcosh M 保守。故本包不是理论完整可行域的判定器，也不将其拒绝当作理论反例。

正式离散网格 N=(2,4,8,16,32,64)，delta=T/N；每行 p_ij=delta q_ij，p_ii=1-delta sum q。qbar=0 时 delta_max=1，否则 min(1,1/qbar)。零概率原子保留，非零稀有事件不删除。独立参考 Euler 步长为 1/4096；这不是调用旧 delta>=.001 的 implementation。正式 NDU 网格均不小于 .001，但该事实不改变原合同。

## 3. 固定 108 例与调用上限

资格案例精确为：48 个模型/网格局部加全局比较；8 个次序/收缩/盒面案例（每个 5 个向量与 10 对）；16 个双状态两层完整 Markov 策略；12 个累积误差案例；18 个实际域拒绝；6 个语义正反例。合计 108，不能只以汇总 passed 替代逐条记录。

16 个策略是每个剩余层、每个状态独立选择两个动作的全部 2^4 种。必须逐一不超过 DP 值，而且 DP 实际选择的策略在该枚举中逐坐标取得相同值。这里的枚举不覆盖连续动作或不同观测结构的策略。

12 个偏差案例固定 c=.01，每个网格分别在实际备份之后加 eta=c delta 或 c delta^2。必须记录全部路径、始终在负盒内、没有投影激活；验证闭式离散偏差。第一类的非零极限为 c/rho(1-exp(-rho T))，第二类上界 c T delta。有限网格不冒充极限证明，证明见封存理论 V2。

18 个拒绝由 16 个逐项模型变异及 delta=0、delta qbar>1 组成；原输入先封存，再调用实际 validator，并严格核 ValueError 的确切文本。拒绝前后所有数值调用计数必须相同。超预算/超时不属于预期拒绝案例。

6 个语义案例固定检查：隐式时间组合非半群（差 1/18）；风险与折扣不交换；私有选择与未观测混合律不同且最佳纯动作支配；在 beta M>1 的域外唯一根不保证单调；域外过大 R 破坏盒不变；delta qbar>1 不是概率核。域外例只用独立闭式，不绕过正式 Kernel 的准入。

实际成功调用数必须为：3725 个 action backup，其中 2553 个非线性反演、1172 个 lambda=0 闭式反演；24584 个生成元向量评价，其中 24576 个独立参考 Euler 步。派生式为 26*(2+4+8+16+32+64)+5*26+16*2*2+2*(2+4+8+16+32+64)+3。非线性计数相应为 19*126+19*5+64。根内部迭代数实际记录，不预先声称其数值。

硬诊断上限为 backup 4200、非线性反演 2800、闭式反演 1500、根迭代 300000、生成元向量评价 26000、参考步 24576。计数先增再检查，故触发拒绝的一次尝试包含在失败计数中。它们不是 MAC、FLOP、native work、总 CPU 指令或收费单位。验证、文件 I/O、序列化、常数计算及每个超越函数的内部成本均在实际墙钟内，未被这组诊断计数穷尽。

## 4. 数值方法、参考隔离和固定门

使用 Decimal 96 位、ROUND_HALF_EVEN；FloatOperation、InvalidOperation、DivisionByZero、Overflow 设 trap。非线性 h 反演采用封存的 [-M,0] 夹逼 safeguarded Newton，最多 96 次，只有真实 Decimal 方程残差绝对值 <=1e-70 才返回。lambda=0 使用闭式。正式 kernel 对每个实际输入检查非负概率和、合法盒、三个 moment 恒等式、根残差及输出盒；完整中间量逐条写入。

均值、方差恒等式为 mu=v_i+delta b、Var/delta=Gamma-delta b^2、Var=m2-mu^2。每项固定观察容差 1e-55。这里的 Decimal 残差和容差**不是完整严格舍入界**。报告 roundoff_bound 必须为 null，不能把 Decimal 自带精度称作实数误差保证。

阶段 A 完成所有离散网格、probe、策略枚举、偏差、拒绝、语义例并 fsync DISCRETE_STAGE_SEAL.json 后，才允许 import reference_flow。预先导入该模块立即失败。封存记录实际离散证据身份和计数。阶段 B 不再调用 Kernel 或改变策略；它只计算两个独立闭式及六个独立生成元 Euler 参考，读取阶段 A 原值。

参考模块不导入 decimal_backup。它用独立的 cosh 表达式和生成元公式，固定 4096 步；逐步检查盒、预声明 hL<=1、场界 B，保存完整路径并每 128 步追加检查点。闭式两状态参考从生成元的平稳加衰减分解求得，不使用原离散备份。全部输入和案例此前已固定，不根据参考值选点。

每个模型按理论原公式计算 B,E,L,C_T,C。对初始 g 的一步检查：
||T_delta(g)-g-delta H(g)||inf <= C_T delta^2 + 1e-55。
全局比较使用：
||V_N - reference||inf <= C delta^2 sum_{k=0}^{N-1} alpha^k
+ reference_truncation_bound + 1e-55，
其中 alpha=(1+kappa delta)^-1。参考精确算术离散界由 REFERENCE_EULER_BOUND_V1_ZH.md 单独证明；闭式参考的截断项为零。另核几何界不超过 C T delta，独立 B/L 计算一致、H(g) 在 B 内。

细化误差比可保存为诊断，但不要求每次减半或观察阶恰为 1：粗理论界与参考误差可能主导。不得用观察比值取代预先固定门，更不能看到结果后改比较阈值。

## 5. 真实资源、保留及总通过条件

拟定唯一科学进程：1 个实际 CPU affinity；每进程 RLIMIT_AS 256 MiB；RLIMIT_FSIZE 4 MiB；内部 110 s deadline，运输外层 120 s。程序实际读回 affinity/AS/文件限额；/proc/self/cgroup 仅作为观察，不据路径或请求声称整树内存已强制。本包没有子进程。运输应明确安装解释器身份、实际外层墙钟、返回码与终止；普通平台若合同不兼容，不通过拆多 job 或删证据适配。

证据目录总上限 24 MiB，每个逻辑文件上限 3 MiB，journal 达门后顺序分段；这两个上限是本地科学输出合同，不是任何 provider 自动批准的容量。所有分段及最终 manifest 全部算入同一次任务总量。任何容量错误原样失败。禁止覆盖已有 output；不删除失败/部分数据，也不再跑科学来“补齐”。

每个检查先存计算值、阈值、门再断言。主异常和完整 traceback 保留；后续源回核/报告保留错误列为 secondary，不能覆盖主异常。源前后逐字身份必须相同。部分失败的 journal、根现场及参考已产路径继续保留。成功需同时满足：科学 108 例、全部精确调用计数、源不变、资源读回、所有终态证据完整、唯一进程 exit0。QUALIFICATION 单独 passed 不足以覆盖其之后的 manifest/运输失败；最终 stdout 和外层返回码也要核验。

entry_through_science_and_source_after_seconds 只到源后核结束；receipt 另记录到其写入开始，最终 stdout 记录到其发出。都不冒称包含外层启动、回收和归档。各阶段墙钟包括本阶段的记录 I/O。0 模型、0 native、0 训练更新。

## 6. 固定入口及交付

源审与 RUN 冻结后由唯一执行者使用：
python3 -I -S -B <source>/qualify_jump.py --source-freeze <source>/SOURCE_FREEZE_V1.json
--freeze-sha256 <实际冻结 SHA> --output <全新唯一目录>

这里只是精确 argv 结构，当前未运行；不能把占位 SHA 当作已冻 RUN。冻结清单列所有八份 Python、两份协议/参考证明及两份原理论 basis。每个逻辑源码组少于 500 行；sourcefreeze 自身不递归哈希。最末必须交付原始 action/step/拒绝/语义/参考路径、离散 seal、逐例比较、source before/after、QUALIFICATION、RUN_RECEIPT、失败件（若有）和 ARTIFACT_MANIFEST。完整可追溯记录保留后才允许摘要。

科学结论最多是这些固定有限模型、参数与调用合同下的观察资格。未知严格舍入界保持 null；不能推出新 decoder 改进、HCSN 充分状态、样本外收益、CPU 加速或实际部署授权。
