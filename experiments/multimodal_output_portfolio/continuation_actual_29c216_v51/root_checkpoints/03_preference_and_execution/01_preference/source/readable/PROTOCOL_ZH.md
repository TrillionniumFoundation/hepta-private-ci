# 两个保存词偏好切口：可执行 outer，当前仅源码

## 唯一执行矩阵

本包不改 `state_preference_cut_v1`。其输入库 `preference_cut.py`、方法全文及全部原件原字保留；新 outer 只调用它一次来构造两个新输入。随后恰好两次调用原 `strict_n2.evaluate.evaluate`，最后一次精确有理区间 consumer。作者没有调用构造器、evaluator、consumer、outer、模型、native、codec 或 H。

两份固定底层原件是 baseline 12,530 B / `b3c8001c7a548eb4360294384cc88f3747ab8ad943b3c10965cd6facd71d86a0` 与 Jpriority 12,511 B / `03789da4495c570ea67c4b0c1db5e1b33a8ba4c65b0e2e6cfc73e4292e4831d7`。不接受另一端点、另一 hard 表或 NDU-only 五标量。

固定顺序：

1. `wh = K(r1,u0,nu0)`：trial controls、baseline hard、baseline preference。
2. `w1 = K(r1,u1,nu0)`：trial controls、trial hard、baseline preference。

所有非偏好 controls、费用数值与位置、raw q/p、increment、quality/event/context log 原字保持。八组三元系数从 baseline 对应 row/mode 赋值；`rn64_one_plus_rho` 不变。严格核实际重新建立 a、当前 mean/z、风险项与根，不复用旧 C0 数字。

## 已实际旧三个角如何进入

`historical/ATTRIBUTION.original.zip` 是 517,925 B / `6c80ef8f185f56e56a9ba326d68b9ddbd4c7da7ea5156424aa7a93fce66e402b` 的完整实际 attribution 原档。保留其原 normal 四件、696 B receipt、完整 root 归档核验原件；真实 job 为 `1a2bee58d97-49c7-dca8`，源 f028。新 outer 核完整 normal/job/成功状态/两流、原 ZIP 每成员 CRC/EOF/SHA、内嵌 input/source ZIP、source before/after、三角 record index→结果和原 root full-archive review。

它调用**原字** `attribution_admission.admit` 的来源检查，不调用旧 `interval_split.analyse` 或任何旧角点求值。三旧结果直接来自已保存的 `baseline.result`、`trial_control_baseline_hard.result`、`trial_actual.result`。旧三个大科学归档不在本次重复读取；其既有完整 readback 是明确的 root 来源信任边界，原证据一并保存，并由本次 root review 再确认可用于此反事实解释。不能把本次小归档核验写成重新审计了旧三档全部数值轨迹。

原 f3148 Q192 十文件全部逐字继承，并在执行时与旧 ce498 已实际 source ZIP 中对应十文件比较。没有新的 exp/log/cubic 算法，没有默认更换精度；旧通用 same-family `compare` 不调用。新 family 与干预效用定义明确不同于历史整个状态依赖目标，不据新结果更改旧 ACCEPT/HOLD。

## 两个完整 retention 账户

每次 evaluator 各自拥有独立的 300-record、320 MiB 总原始记录、单条 2 MiB 硬门。不是两次共享320 MiB。正常 literal5 每次136条原记录（135前缀加 result），原件包括每次请求、完整 primitive trace、返回与耐久 ACK；两次成功为272条。失败的部分写入计入尝试预算，不能补发 ACK 或再次求值。

每次原核固定计数是260 exp intervals、520 exp endpoint calls、96 log intervals、192 log endpoint calls、1 ln2 series、8 cubic intervals、3104 endpoint bisection steps、2 row、6 context、8 C0、48 CE、18 literal terminals；每次20,000,000核心ops门保持。只有实际返回才能填实际 ops、字节和耗时。两个结果都保存原六列（J_raw/J_normalized/四H）；解释 consumer 使用原目标 J_raw 和四H。

## 输出与解释

`run/cut0`、`run/cut1` 各含完整 INPUT、DERIVATION、EVALUATE_REQUEST、136记录、RECORD_INDEX、RESULT。`run/RESULT.json` 包含两个完整 evaluator 返回和精确区间 consumer；三个旧角点原结果也独立保存，五值各自有原 bytes/SHA 引用。

consumer 固定计算 P0=vh−wh、P1=v1−w1、A0=w1−wh、D0=wh−v0，以及 interaction=P1−P0=(v1−vh)−A0。所有端点按原有理整数精确相减相加，不用浮点显示数。分别报告严格正、严格负、精确零或 `unknown_interval_not_separated_from_zero`。它核 telescoping enclosure，不从相互依赖的宽区间虚造零宽证明，不据正贡献指控偏好操纵，不声称唯一因果分解或最优。

四H各保留两组负对照。新旧完整 H 参数（terminal H、policy、event quality log、context log）相同，原 H 程序不含偏好/C0/现金费，因此实数偏好差结构上为零。consumer 同时保留各自区间相减的宽 enclosure；若任何一组排除零则失败。是否返回完全相同端点词另报告，不能把四H结构结论解释为 W 改变时 H 不变。

## 来源与真实准入

`ROOT_REVIEW.template.json` 的五项审阅 flag 初始均 false，source SHA 待根填写，`origin_originals` 初始为空；工具不补 true、不造成功。根必须提供可完整读取的真实 source/origin review 原件 descriptor，并明确授权此新反事实解释。`BUILD_REQUEST.py` 只验证/保存这些真实 bytes 后建立新 BINDING 和冻结 normal；它不构造输入或做算术。

当前新实验 actual result/normal 均不存在。已打包的历史成功不是新的两切口成功。新 scientific result 必须与新 normal 成功、完整 stdout receipt、完整原档共同准入。

## 关闭、完整归档和失败

绝对工作1200s、每次 evaluator 最多600s；共同关闭最多240s，总绝对1440s。全部准备/来源读回/consumer 也在共同工作期限内，不能因两次调用延长。每次工作CPU最多480s，总 soft960/hard1200；AS1536 MiB，normal MemoryMax2 GiB/timeout1500s/单CPU。关闭在抛出 work 异常前武装固定绝对截止；到期 `os._exit(124)`，不让 ZipFile/finalizer 获得额外时间。成功/失败结尾也保留 timer 并直接 `_exit`。

原始记录两份最多640 MiB，额外完整元数据最多16 MiB，STORED最终档最多660 MiB，启动free至少1600 MiB。每条实际返回先完整 fsync、父目录 fsync、全字回读才 ACK。关闭独立同步任何失败前缀，核同一 inode 后才能把它计为耐久；完整归档逐成员 CRC/EOF/原字对照及whole SHA。硬CPU/墙钟截止只承诺此前已耐久前缀，不承诺来得及生成 receipt。

最终 `ORIGINALS.zip` 包含 run 全部现存原件，外部 `RECEIPT.json` 绑定整档和 RESULT。receipt 不被嵌入自己的被哈希归档。根保存新normal四原件后，可用本包 `READ_SAVED.py` 做一次全档 metadata/ACK/有理分析核验；该入口不调用 Q192 求值，只重复精确有理区间 consumer。它的输入模板不预填任何未来返回。

## 明确不做的事

不重生模型/codec输出，不读目标正文，不新建native context，不重算旧三个角，不改矩阵/步长/接受规则，不从 NDU-only 五数反演十八叶/八C0，不修改 running FULL94/迭代/N1 或旧任何档案。
