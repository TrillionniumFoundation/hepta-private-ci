# 三臂共同来源、后续读回与公平成本

本页在任何三臂 W trial 结果出现前固定读回规则。它只整理已冻结源码的执行含义，不改变三臂矩阵、方向、步长、精度、费用或接受条件。源码准入不等于实际 F／N2／R／候选成功；各阶段真实状态由完整原件决定。

## 1. 三层身份不能合并

1. 同点 N2 源固定为 `58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353`。两行依次为原 development 02、03；不是新 holdout。
2. 本轮 F 与 R 的执行 provider 固定 V5 `08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a`。
3. 实际 prepared Python／包环境来自成功的 V4 准备，源 `026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145`，原 preparation job `1a2bcb607c7-49c7-8869`。不能把这项来源改写为 V5 preparation，也不能把旧失败 V4 F 接入新 baseline。

Root 已报告两个 V5 F 成功。当前正在进行的 N2／后续十 R 仍须各自真实 normal、完整返回与来源准入；这里不预测其结果。

## 2. Baseline N2 与十 R 的准入

同一 baseline 需要同一旧共享 W、两原输入 packet、完整原 58 数组、同一合格 native worker、实际当前环境、两 F 原票据和全量 hidden/mask 缓存。必须保留原 hard 输出、72 payloads 的封存／读回、旧三份 exposed export 的释放顺序、实际条件 law、state-dependent ψ 和原费用。

N2 入口生成的首批小原件相对 output 根是：

- `RECEIPT.json`、`ARCHIVE_REPORT.json`、`ORIGINALS.zip`；
- `run/RESULT.json`、`run/PROCESS.json`、`run/RETENTION_CLOSE.json`；
- `run/SOURCE_BEFORE.json`、`run/SOURCE_AFTER.json`、`run/ADMISSION.json`、`run/BINDING.original.json`、`run/REQUEST.json`；
- `run/evidence/INDEX.json`；
- `run/tickets/{J,H_T,H_I,H_A,H_V}/row{0,1}.COTANGENT.json`；
- `run/replay_templates/{J,H_T,H_I,H_A,H_V}/row{0,1}.json`。

不存在名为 OUTER 的固定小文件；实际票据描述以 RESULT 的 `replay_files` 为准。旧 N2 的普通 metadata writer 为单件 64 MiB、128 件／合计 128 MiB 硬门，receipt 另为 2 MiB；这不是预计小文件实际大小。

共享 W baseline 消费者会核一个 fixed_profile、一个 native_actual_binding、一个 actual_same_point_objective、一个 complete_same_point_return 和两份 gc.J.row 的保存连接；这些紧凑连接不替代 root 对完整来源／normal／typed archive 的独立准入。

真实 N2 正常完成还须原 8 LINEARIZE、8 VJP、18 native 命令及同点 handle 生命周期闭合；不能用六命令 worker 资格、Joint 或 active-mask 的 PASS 替代。

十 R 按列 J、H_T、H_I、H_A、H_V，每列 row0→02、row1→03。每个 R 必须是本轮原 F 与本轮原 N2 产生的真实 seed；完整原 ACK、F ticket、W identity、input identity、source、normal、journal 和 gradient_reference 均相接。单个 R 是既定九调用：四 Linear、四 pool、一次共享 W VJP。不能伪造旧 ACK、拿不同列或不同行替代，也不能把五列合为一次旧 R。

每列共享 W 梯度是两行真实返回直接相加。全局 context 的 posterior 已在原 N2 seed 中；聚合时不再额外除以 2。现有五列是 hard-terminal-held-fixed 条件伴随，不是 changing hard codec 的完整梯度。

## 3. 三臂分别从相同 W0 出发

| 臂 | 固定方向／落点 | trial 前过滤 | 完整新端点采用条件 |
|---|---|---|---|
| Equal-five V1R3 | 五原列各按原规则缩放，F64 等权混合；唯一 1/16 步与 F32 落点 | 有限值及实际词变化；斜率只诊断 | J 严格增，四 H 各不低于同一初始 baseline |
| J-priority V1R1 | 五 dyadic20 代理、原有限 Gram／QP；原共同缩放、唯一 1/16 与 F32 | 原 J 对实际位移严格正；四原 H 词斜率弱非负 | 同上 |
| NDU-only V1 | 仅 J 的 dyadic20 代理；同一 1/16 与 F32 | 原 J 对实际位移严格正；H 词斜率仅报告 | 完整实际 J 严格增；四 H 全报告但不作本臂否决门 |

三臂不得接续使用另一臂的新 W；不得看新端点后改变 precision、step、方向、质量门或重试。共用 baseline 和同点十 R 是明确缓存复用，不算三次训练数据。各臂的 source、binding、key、output、完整提案与新端点相互独立。

四 H floor 是额外规范目标；NDU-only 保留原 NDU 成本／风险偏好下可能合法的质量取舍。J 上升而某 H 下降既不等于 NDU 理论错误，也不能被写成质量改善。当前偏好未获普适用户校准，所有原指标和取舍保留。

## 4. 从新 W 到完整新 N2

project 用两个 F 保存的完整固定 tower hidden/mask，对新 W 真正执行八 Linear 与八 pool；保存新 W、实际 hidden／pool 返回和两个新 source/run-bound ticket。没有新 foundation forward，也没有新 autograd。新票据不是旧 F 的改名，也不能送进旧 R 假称同点。

trial 必须使用 baseline 相同的当前 NDU 解释器／模块，不能默认用 Torch project 解释器。它重新执行两行完整 physical/raw/output/control/C0 图，重算条件事件 law 与 ψ，生成 18 bundles／72 payloads，先完整 seal/readback 再读取三份旧 exposed exports。原费用按原位置扣一次。不能使用旧 hard payoff、旧 native handle 或旧 selected output 冒充新图。

实际比较是保留有限 F64 端点词对应的精确有理差；它不宣称 libm／全 IEEE 对潜在实数目标的误差包围。J 使用同一已冻结实际 raw-log 递归定义；四 H 使用该图的 normalized gross-quality 定义。数字消费者的另一 normalized J 不得偷偷替换本轮 J。

每个实际阶段都须 success/exit0/full/durable、完整 source before/after、无缺失保存、资源门及实际 origin 对账。源码 `passed` 或正 J 不能掩盖 normal／archive 失败。HOLD、NO_WORD_CHANGE、失败与负端点均保留；不改 checkpoint，不自动部署。

## 5. 成本分账

公共基线成本只算一次并单列：两个原 F 各十二科学调用、合计八模态 tower；一次同点 N2 的 8 LINEARIZE／8 VJP；十 R 的 90 科学调用（40 Linear、40 pool、10 VJP）。它们不因后续三臂共用而消失，也不在各臂重复记为新计算。

每臂 project 都真实读取十 R 全 journal、做五列聚合及自己的词运算，费用不能按“已有梯度”省略读回。只有通过提案过滤的臂才执行其新八 Linear／八 pool。三个方向算法的实际算术、CPU、保全 I/O 不相同；相同参数容量、baseline、1/16 和整体资源门不等于相同实际运行成本。

每个真正启动的 trial 固定计数：

| 项目 | 单臂完整 trial |
|---|---:|
| N2 行／root／initial | 2 / 2 / 2 |
| 原 common actuator／实际 child candidate | 8 / 16 |
| physical ticks | 256 |
| readout-head pair／actor feature／event-law 调用 | 18 / 16 / 16 |
| critic／policy | 2 / 2 |
| terminal provider／CE cells／raw CE | 18 / 47 / 94 |
| native HELLO／LINEARIZE／VJP／QUIT | 1 / 8 / 0 / 1 |
| native commands／callbacks | 10 / 39 |
| hard bundle／hard reward／payload serialize | 18 / 18 / 72 |
| decode（含八原观察）／visible | 152 / 144 |
| 旧 export body read／新 target read／SSE | 3 / 0 / 0 |

原 project 2400+600／absolute3000／normal3300s、16GiB AS；trial 3600+900／absolute4500／normal4800s、3GiB AS；CPU、单核、free64GiB、evidence24GiB、raw23GiB、archive25GiB 门不变。没有公共云600s适配或压缩率保证。

每臂报告实际进入的最深阶段、实际返回／payload／native 数、CPU user/system、wall、RSS、字节与完整 normal。未执行 trial 的臂不能填一个伪造的零增益端点；只报告其过滤结论和真实消耗。失败重启若另获授权须另身份披露；不把失败成本移出比较。wall−CPU 的差不能无实测分解成单一 I/O 原因。

## 6. 解释边界

这是一组旧 development 两输入上的固定单步方法比较，不是泛化或全模型训练。只有共享最后 projection W 更新；固定 tower、缺失模态补全、encoder sufficiency、hard codec 的边界梯度仍有明确范围。当前采用门只检验一个新实现端点；它不证明方向局部最优、全局 NDU 最优或后续迭代收敛。

本页没有任何新模型／词核／interval／FD／native／H 实际调用，也不授权自动执行三臂。
