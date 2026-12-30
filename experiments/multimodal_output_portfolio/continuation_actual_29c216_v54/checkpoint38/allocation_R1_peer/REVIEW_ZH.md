# Allocation early-bounds R1：独立数学与完整执行接线源审

## 1. 结论与精确身份

**结论：ADMIT_SOURCE_ONLY_NEW_EARLY_STOP_BOUNDS_AND_SAVED_CHECKER。本次完整阅读范围内没有发现必须修正项。**

这里的准入仅指冻结源码在所声明的固定八例、同一条件目标及原资源门内，可以交 root 作独立审阅和实际调度；不是 producer、saved reader 或新提前停止效果已经实际通过。本审阅没有导入或调用任何项目、solver、checker、模型、H、HIA 或云函数，没有改任何 Git ref，也没有替 root 填执行批准。

| 对象 | 完整字节数 | SHA-256 |
|---|---:|---|
| 数学 SOURCE_MANIFEST.json | 6436 | `03e8aea347a2ce85eaac45849180f48373c94fcf774e1eebb28165cf770b64fc` |
| 数学完整 ZIP | 108257 | `9060f4d548d08d31e71d6e4bd237eacf783a84317d78385112b547e62d76b4a4` |
| 宿主 SOURCE_MANIFEST.json | 2834 | `483e94600fe02651f4fe5a730264d8f051ec9786ea2626a2c27a3ce3930a11ec` |
| 宿主完整 ZIP | 200428 | `b1ae9489353e61b9eac9932a483169dbb04e6805767b93841c60a8368d2f3832` |
| 外部 INSTALL_SOURCE.py | 13551 | `0bbbad9593ec16f38481a5bc06d4f3db7e82d80ceb474cb294db321084aea193` |

原作者位置是 `runtime_hia/four_modal_allocation_early_bounds_v1/{math_source,source_package}`，完整交付在同前缀 `_delivery`。本 peer 的 `readset/` 保存本次读取的 73 个完整原件、共 1,701,554 字节；`READSET.json` 列每件来源、全文 SHA、字节数和九字段 stat token。最终再次读取作者原件，全文和原 token 均与初始快照一致。

独立 metadata 程序只做源码、ZIP、AST、字段和有限循环计数关系：**618 项通过**。它没有计算任何未来案例结果。数学 ZIP 是 36 payload 加 manifest，共 37 件；宿主是 13 payload 加 manifest，共 14 件。数学全部 10 个 Python 文件、宿主两个 Python 文件及外部 installer 共 13 份 AST 均可解析；其中部分是原 provenance，不能将 AST 数当新数学实现数。

## 2. 阅读范围和父本关系

已全文读三份数学活跃源 `allocation_core.py`、`allocation_run.py`、`check_saved.py`，完整 `HOST_RUN.py` 和外部 `INSTALL_SOURCE.py`，合计 **106,102 字节、1,932 行**。另全文读新旧数学理论、八例原输入、运行合同、宿主资源/顺序文稿、三个正式请求的全部控制字段、两个输入模板、父本差分、LINEAGE 与来源清单。安装 normal 的长内嵌源码和 base64 原包没有用摘要替代：逐字核到已读 installer、完整 packet 和完整 14 件 ZIP。

没有把 `PREPARE_MATH_SOURCE_ONLY.py` 等作者封装脚本或 provenance 中其他历史报告全部列为语义全文审计；它们在本 peer 中属于完整原字、hash、ZIP/AST 范围。具体划分见 `READING_SCOPE.json`。本报告也没有声称全仓语义审计。

原数学 MF `3dd6aca0…` 的 16 件完整原文仍保留。原 `CASES.json` 全字未变，四模态父 law 原件未变。42 个声明保持的 core/checker 函数均由本次独立按函数全文比对，内容与各自记录的原 SHA 一致。runner 的变化精确等于两处结果 schema 的替换；原资源、关闭、输出和调用逻辑未改。

宿主与原 `b70b577a…` 比较，无新增函数，26 个顶层函数/类全字不变。仅 `math_outputs` 的两处 schema、`prior_actual` 与 `main` 的数学成员数/说明，以及顶层 profile、root/key、数学 pins 改变。该最小变化和完整现版都已阅读。原更新分支在父差分中保持；新函数只增加上界和对应保存关系，未另选起点、步长、梯度或费用。

## 3. 切空间强凹上界成立的条件与证明

审阅对象始终是同一固定模型的四维单纯形：

\[
H(a)=k+(r-d)^Ta+\tfrac12a^T(B-C)a
-\max_j(a_j^Ta+b_j)+c\beta(1-\sqrt{1+a^TQa/c}),
\]

其中 \(a\ge0,\mathbf1^Ta=1\)，\(-B,C,Q\succeq0\)，\(c>0,\beta\ge0\)。原模型逐项验证输入、对称性和全部主子式。固定 canonical law 切片为 \(u=(1/2)^4\)，不是将一般无理相关矩阵擅自有理化。

在已保存可行点 \(x\)，设真实值在 \([l,u]\)，原选定活动费用平面给合法超梯度 \(g\)，且 \(\|g-\hat g\|_\infty\le e\)。若父本的 \(\mu>0\) 确实是整个单纯形切空间的强凹下界，令

\[
Pz=z-\tfrac14(\mathbf1^Tz)\mathbf1.
\]

任意可行 \(y\) 的 \(d=y-x\) 满足 \(\mathbf1^Td=0,\|d\|_1\le2\)，所以

\[
H(y)\le u+(P\hat g)^Td-\tfrac\mu2\|d\|_2^2+2e
\le u+\frac{\|P\hat g\|_2^2}{2\mu}+2e.
\]

因此新 `strong_tangent.upper` 是合法全局条件上界。它没有使用错误的“边界梯度为零”假设；同一完成平方证明对单纯形边界及原有限 max-affine 非光滑项也成立。误差是 \(2e\)，不是把区间中点当精确梯度，也没有漏掉超梯度误差。

producer 用四个中心化平方；reader 用独立恒等式

\[
\|P\hat g\|_2^2=\tfrac14\sum_{i<j}(\hat g_i-\hat g_j)^2
\]

重核，并把均值、四坐标投影、零和、原 \(\mu,u,e\) 与整条 point 精确连接。不是仅比较新报告自述的上界。

\(\mu=0\) 分支明确保存 `strong_tangent=null`，reader 要求恰为 null，不做除法。\(\mu=0\) 只表示本界不可用，既不宣称最优点不唯一，也不发明小正数曲率。

父曲率下界也重新查过：风险 Hessian 的正部分

\[
T_a=Q/A-(Qa)(Qa)^T/(cA^3),\quad A=\sqrt{1+a^TQa/c},
\]

满足 \(Q/A^3\preceq T_a\preceq Q\)。由 PSD Cauchy–Schwarz 及 \(1/A-q/(cA^3)=1/A^3\) 得下界，不能额外漏乘或多乘 \(c\)。单纯形上 \(q\le\max_iQ_{ii}\)，故原有向 Amax 上端给保守 \(\mu\)。四个非零方向用 \((27/32)\min s_i^2\)；恰一个零方向利用切空间关系得 \((27/128)\min_{s_i\ne0}s_i^2\)；两个以上零方向不凭风险虚报正下界。费用/负二次项的 Gershgorin 下界仍按原值加入。

## 4. 所有费用平面的上界与累计最小值

对每个原输入平面 \(j\)，

\[
B_j=k-b_j+\max_i(r_i-d_i-a_{ji})
\]

是合法上界。原因分别是：max-affine 费用至少为该平面；\(B-C\preceq0\) 使二次项非正；\(Q\succeq0,c>0,\beta\ge0\) 使风险项非正；最后的线性函数在完整四顶点取最大。该证明不要求平面当前活动。

producer 保留每个原索引、全部四系数、上界。reader 重建同一原费用系数，要求保存上界支配四个顶点且至少一个等号；这是对最大值的另一实现核验。它核全部原平面，顺序不变，没有删掉不利费用或加入新 plane。

每点依次考虑原超梯度上界、原 FW 递推或投影平均上界、切空间上界、原序各费用平面。全局 upper 保留历史最小值，只有严格变小才换首次 owner；lower 只由实际 point 的 `value.lower` 严格改善，保留首次 best row。最小值中的每个候选都约束同一个目标，故累计 min 合法。任一阶段 lower 大于 upper 立即失败，未用浮点容差、clamp 或删界掩盖负 gap。

## 5. 最早停止与原更新轨迹

每个 iterate 在生成下一步以前计算所有上界和累计 gap：先判断 `TARGET_GAP`，其次判断 `MAX_UPDATES`，否则保存 `stop_reason=null` 并执行原更新。reader 用独立累计状态逐记录重建完全相同的顺序、上下界 owner、停止理由和整份 summary；停止后若又有 iterate/update 会拒绝。

原 FW 顶点使用当前近似梯度、原 first-tie、原 \(2/(t+2)\) 步长和误差递推。初值 `fw_bound=0` 没有被作为初点真实 regret 上界；首个 \(\gamma_0=1\) 消掉未知旧 regret 后，才使用递推。原 projected 路线仍按最大预算决定步长，保存的 projection 由 reader 独立 KKT 关系核验，不重跑投影算法。

新停止前的 iterate 因而与父算法相同步数的前缀一致。若投影已经更新至少一次，最终平均点仍只计算一次，并平均“实际用于更新”的点；更早停止可能使这个平均点与旧 333 点中的平均点不同。它被作为新实际点保存、核值和新界，不被伪称旧点。更新零次不制造平均点。

原 status、target、best row、全部八例和预算 HOLD 语义保持。上界证书更多会增加算术与保存成本，不能仅凭理论允许更早停止就声称 CPU、墙钟、归档字节或 normative fee 已下降。

## 6. 独立 saved reader 的完整范围

`check_saved.py` 没有导入 producer/core，也没有 `isqrt`、根搜索或另一轮 allocation 搜索。它读取完整十二个原输出和冻结数学源，验证：

- 所有八例及完整连续 trace，exact rational 类型与 canonical 字符串；不能用 bool/int/float 替代数学 Fraction。
- 独立排列行列式、原 PSD、相邻平方和精确根分支、同一 alpha 的 Qa/q、全部费用平面和 first active、值/有符号梯度区间、向下 dyadic 中点误差。
- 新强凹界、全部费用界、原 FW/投影关系、各步上下界历史和首次 owner、最早停止与平均覆盖。
- 完整 summary，包括原 target、best alpha、原 lower、gap、unique-optimum distance 仅在 \(\mu>0\) 时提供，以及每类新增界实际数量。
- source before/after、保存目录 token、输出完整 hash 的前后复核；报告并不把数学保存关系当作实际 process normal 的独立证明。

JSON tuple/list 边界沿原 `same` 的递归规则处理，标量类型仍严格。这里没有重复此前 tuple/list 直接 `==` 导致的 known ABI 错误。

## 7. 宿主、normal、安装与保存链

外层只接受一个 `producer` 或 `saved` 角色。三份请求已逐字段核过：`host=rog`、`/usr/bin/python3`、one CPU、512 MiB normal memory、nice15；install/producer/saved 各有独立固定 key；stdin 是完整原字，不是 `stdin_text` 别名。

安装 normal 精确嵌入已读的 13,551 字节 installer；完整 stdin 267,604 字节，小于 1 MiB，base64 解出的全 ZIP 与正式 host ZIP 相同。installer 先验证整体 SHA、全部成员/manifest/AST/嵌套 math ZIP，再创建新目录；O_EXCL、明确 fchmod0400、文件 fsync、目录链闭合、全字二读全部保留。不覆盖失败安装，不导入任何候选。

数学子进程通过 `-E -s -S -B -u` 使用固定 math 路径与最小 env，保留所需本地 `allocation_core` 搜索路径；没有误用会移除该脚本目录的 `-I`。外层本身采用 `-I -B -u`，不需要导入项目模块。

在 child 启动前，host 全读 source/数学 manifest 所列实际命名空间并保留字节和 token，保存 input/资源/请求，检查 root flags 和真实 cloud-priority 原件。producer 模板三 flags 都为 false；saved 模板四 flags 都为 false；所有 future actual pins 为 null。本 peer 不填这些字段。当前 ROG fallback 条件是 root 对真实云优先证据的批准，未虚构 Colab attestation。

saved 路线在启动独立算术 checker 前，完整核原 producer 的 stored ZIP、CRC、全部 local headers/EOF、FILE_INDEX、gzip 可逆 SHA、源全集、十二数学输出、PROCESS/receipt/summary、原 child 的 exit/完整 streams 和四份实际 normal。request 要与原 stdin/argv/key/resource 全等；start/status/logs 要指同一实际 job、reused=false、成功退出、无超时/取消/自动重试/截断，并将完整 stdout JSON 接回 receipt。随后核磁盘上的十二输出恰等于这些归档原件。不会只认 `passed` 字段或把失败前缀升成成功。

结束后再次核全部 source tokens/bytes 及所有已消费外部原件；完整工作目录入档、逐成员回读，并另外保留 gzip。原 producer 与 saved 各只能启动一个 child，不在失败后自动重试。真实新 producer 的数学 saved-checker 在其 own result 中仍明确 pending，待 saved 角色实际完成。

## 8. 有限资源与失败保全

| 环节 | 工作/关闭/绝对秒 | CPU soft/hard 秒 | AS | 外部 normal 秒 |
|---|---|---|---|---:|
| 安装 | 90/30/120 | 90/120 | 256 MiB | 150 |
| producer 数学 child | 120/30/150 | 110/140 | 256 MiB | child hard wall 180 |
| producer carrier | 195/45/240 | 180/210 | 256 MiB | 300 |
| saved 数学 child | 60/15/75 | 60/75 | 256 MiB | child hard wall 90 |
| saved carrier | 105/45/150 | 120/150 | 256 MiB | 210 |

关闭时 signal handler 使用 `os._exit(124)`；外层先 kill 唯一 child process group。工作超时进入一次关闭，不能反复延期。首次 argparse/导入前已有 240 秒硬闹钟。硬退出仅保证已经 fsync 的前缀，不承诺仍来得及生成完整 RESULT/ZIP；缺完整关闭是 FAIL。

数学 trace 每件 3 MiB、每行 65,536 字节、八 traces 加四小件；child stdout/stderr 各 4 MiB，host 全工作内容 40 MiB、ZIP/gzip 各 48 MiB、最多128成员，stdin1 MiB、source14/37等完整命名空间 gate 均保留。宿主先检查可用磁盘至少256 MiB。这些是硬帽，不是给定机器必能在期限内完成的证明；内存/容量/时间失败不映射为算法 `BUDGET_HOLD`，也不截断记录或省略 plane。

从固定输入结构核得最多969 point evaluations、960更新、977风险/Amax根区间，另有两次原整数预算 isqrt。四个正曲率案例各最多129点，切空间界最多516次；费用界最多 \(7\cdot129+5\cdot66=1233\) 次。producer 的中心化平方至多2064次，reader 六对差平方至多3096次。这些是静态上界，没有运行求解器推测实际步数。

一处继承的非阻断文案：`allocation_core.solve` docstring 的 “At most N+2 value enclosures” 中模块 `N=4`，不能拿这句作为总迭代界。实际循环、RUN_CONTRACT、完整理论与 host gate 使用各 case 的 max_updates，正确总上界是969；该旧 docstring 不参与任何数值或资源判断。

## 9. 实际准入与研究结论边界

新 R1 必须使用自己的 root/key/source、实际完整 normal、八例输出与 saved 检查结果。旧 333 点及事后 tightening 的成功原件可以解释新增数学界的来由，不能给 R1 补出实际步数、性能或通过状态。

本次准入不证明 shared-W、hard codec、真实终端质量、策略训练、HIA 后端或全 NDU 目标改善。它证明的是已读固定源的新增界、完整保存验证与有限执行合同没有发现必修缺陷。root 仍需独立决定 source flags、真实云优先/fallback、是否实际启动及后续所有证据的最终准入。

**必须修正：无。实际：null。作者冻结源及全部旧结果未修改。**
