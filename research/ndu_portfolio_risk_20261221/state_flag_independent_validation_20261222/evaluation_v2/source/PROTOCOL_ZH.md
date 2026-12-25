# 固定两元素编辑：MNIST 新域完整树评测入口

## 状态与固定问题

SOURCE ONLY：仅写源码、读旧源和 AST；没有导入本候选、下载/解码 MNIST、生成模型输出、评分或重新训练。来源/适配器设计已在 `b33845e8e5d2865cad3ad77206630e19673e9a1d` 发布。这里补齐可执行的导出与保存数组评分入口；完成运行时/预算冻结及源码资格后执行，不重新请求用户授权。原 candidate_v1、99 个训练网格结果和全部 `c_accept=0` 保留。

输入是原 STEP600 的三组 generator/actor/checkpoint，固定 `(seed,c)=(7103,-10),(8207,-8),(9301,-8)`，各与同 seed 的 `c=0` 配对。c 从旧训练数据事后发现，不能根据本轮 MNIST 再挑选。新域是真实 MNIST test 的确定性适配，并非新 UCI IID 样本、writer-disjoint 证明或全研究历史未见数据。沿已发布全部 10000 行、原序、不择样协议。

## 两个显式阶段

`run_once.py --request <固定 JSON> --request-sha256 <SHA256>` 每次只执行 `export` 或 `score`；不自动启动后继，不启动科学子进程，不调用 sampler/RNG/optimizer。由既有 H process_start 直接拥有唯一 Python 进程；保留原 request/start/terminal/read 的真实 OS 退出及完整双流。内部 `complete` 不能替代外部退出。

启动用原 CPU venv 的 Python3.14.4、`-I -B -X pycache_prefix=<本次 fresh 空目录>`，不加 `-O`；NumPy2.3.5、Torch2.14.0+cpu。沿原已发布 `state_flag_gate.snapshot/runtime_check` 的精确解释器、链接、入口/原生库、STEP600 和真实旧训练退出门，运行前后重新读取。它覆盖原 RUNTIME 明列文件，不宣称整个安装的全 RECORD 或全部动态加载闭包。评分只导入 NumPy/stdlib，明确拒绝已加载 Torch/旧科学模块。

新 source 目录先逐成员核对 SOURCE_FREEZE，再导入本地模块；拒绝额外文件、symlink、错误 SHA、错误发布收据。旧闭合源根仍是原 frozen_v2，不写入缓存或新的工具锁。新输出和 cache 必须 fresh、与 source/数据/旧根分离；不覆盖 partial、失败或原件。

## 数据和实际准备绑定

根任务独占适配器资格及真实数据准备。本入口消费其固定 `inputs.npz/targets.npz/RESULT.json/MANIFEST.json`，逐成员全 hash，核两个官方 test gzip 的固定身份、adapter SHA、10000 行及新 id 范围。准备产物只保存 sigma 数组身份；不宣称 sigma 向量在 NPZ 中。每个 H 准备结果的 request/start/terminal/read 原件由固定请求指定，必须同 job、真实 succeeded/0、无 timeout/cancel、完整 durable/confirmed 和双 EOF。

`export` 只解码 inputs 的 x/id；为完整 manifest 可读 targets 的文件字节作 SHA，但不解码目标数组。`score` 先核整个 export manifest、所有 seed/batch 记录、内部 complete、原 H 真实 0、export 请求 SHA 及同一数据/源/模型绑定，之后才解码 targets。新数据实际身份及准备收据未得到前，请求不能填成 ready；不虚构当前存在的输入。

## 固定导出

复用旧 `load_model` 对 actor/generator 与 STEP600 每参数/每 buffer 核对，完整原文件不改。每次先恢复原 alpha/beta，再严格按旧 `edit_from_original` 修改 `alpha[90,2]` 和 `beta[2]`；c=0 不加零。保存四个标准 actor 数组，重新构造 JointLowCost 并核全部参数/buffer 身份。原 generator、其余 287 个 alpha、beta[:2]、mean/scale 不变；finally 恢复并核原模型。

每 seed 固定 312 个 batch32 和一个 batch16，共 313；三 seed 共 939。每批只生成一次原完整 tree，两个 actor 分别运行原 action_probabilities 和独立 logits 位检查。保存实际节点 P、成功 CDF/counts、失败节点原 probability/CDF、P 叶律、有效时的 q 叶律，以及图像。draft 和 TI 图像的重复维度仅在实际位相等后压缩；否则失败，不静默选取一份。

只特判原 PathFailure `Positive CDF interval disappeared`。发生 actor CDF 失败的 arm 整批 q 缺失；共享 physical 节点失败则两臂整批 q 缺失。另一 arm 的有效 q 仍保存，配对仅在两臂预定行全部有效时报告、不择交集；P 始终继续保留。原 helper 未改；这是新诊断入口对 baseline 失败的明确保留扩展，不追认旧 baseline 成功。其它异常保留首错/traceback/已保存批次/实际工作账并退出失败。整批缺失只表示该构造族未闭合，不把全批每行都写成已经定位的缺陷。

P 是原完整树 softmax 的 F64 权重；q52 是其 rounded CDF 的 2^52 中点 cell 律。保存整数 counts，独立核每行 Q 总数及整叶共同分母 Q^4。合法 P>0 的 q=0 可以存在，不 floor、不重分配。精确整数闭合不把 F64 叶乘法或 CE 数值声称为精确实数。

## 独立保存数组评分

`score_math.py` 不导入原 model/scorer；由保存节点重新组 STOP10/T100/TI100/I10/IT100，核对原保存叶律误差不超过旧固定 `2e-13`。该容差仅复核 F64 重组，不改变概率、CDF、counts、指标或负号。CDF 取实际保存的 Torch 结果，不用另一个数值库重做累加冒充位同；cell 数量以每个保存 F64 边界的 exact ratio 独立计算。

TI 图像按新 j，IT 图像按旧 i；每叶先算 `G=1[token=label]*(1-weighted_MSE)`，权重 `1+3*target`，然后期望。`R=G-5e-6*C`，`J=-log(E exp(-5R))/5`；逐输入独立 CE 后平均。用 NumPy/stdlib exp、math.fsum/log；不声称与原 Torch logsumexp 位同。并列保存 J/G/C/R、文本正确率和像素误差；C 是原逻辑路径 MAC，并非本次导出实际总费用。

每 seed×arm×law×input×metric 全表保存，缺失 q 的 value 为 NaN 且 valid=false；JSON 中不写 NaN。完整组才报 mean，缺失组保留 count/available/complete=false/null，不按交集均值代替主表。十类同样标范围；某一类完整不意味全测试 q 完整。

三 seed pooled 先对同一 input 的每项保存指标作均值，再进行 edited−baseline；不计算三 seed 混合律 CE。完整 16 汇总组、8 配对、160 类别组、80 类别配对；其中单 seed 为 12/6，pooled 为 4/2。每项均保存正/负/零、min/max，不按容差抹掉负值。PER_INPUT 有 120000 个 law-row 槽、每槽六指标；P 必须有 60000 个有效行，q 按原守卫实际记录。

## 成本、期限与完整失败

原逻辑路径成本为 `6080,9568,14496,11296,14496`，包含 STOP actor；full tree 的实际 Linear 账另记。每 seed body `10000*611872`，actor_actual 和 actor_audit 各 `10000*2*120*288`，三 seed 预期共 **22503360000** returned MAC；每项真实 call 仍有 attempted/returned，失败不能报全部完成。重新载入、CDF、保存数组、独立评分、哈希、日志和错误路径都消耗真实 wall，不能把未列入 Linear MAC 的部分称为免费。

候选固定 export 内部 1800 秒，H 外层建议 1920 秒/4GiB/CPU200/nice10；score 内部 900 秒，H 外层建议 960 秒/2GiB/CPU100/nice10。内部期限从 main 首行计，逐 batch 与首末门检查，最后封存后再检查；解释器启动还在 H 总范围内。不能抢占正在运行的 C/文件 I/O，真实 H 外层提供硬界。超期不改预算自动重跑。写出 complete 后若封存/最终期限失败，仍以 H 非零退出判失败。

全成功未压缩数组静态上界约 1299600000 B（不含 NPZ 头、JSON/日志；q 缺失会更小），压缩率不作保证。export 启动至少 2GiB 空闲、score 至少128MiB，每 checkpoint 保留64MiB；大输出仅 ROG。日志 write/flush/fsync 的每个错误锁存，最后 emit/close 也决定失败。任何异常/缺 gate/源变化不产生可消费成功；原 partial 不删。封存 manifest 与原 H streams、OS 终态一起保留，不伪装已经完成运行。

## 剩余语义边界

本候选只比较 fixed full-tree batch-layout P/q52，不能直接称旧 selected-only 的部署收益。selected 的 log_softmax().exp、活跃行布局、multinomial/中点算法、四坐标消费和 visited-only 失败域仍需逐接口资格；另一个新 exact-ratio midpoint profile 不在此入口中替换旧 q52。没有新 fallback 被执行、没有新 c_accept、没有部署采用、没有新 holdout 调参。
