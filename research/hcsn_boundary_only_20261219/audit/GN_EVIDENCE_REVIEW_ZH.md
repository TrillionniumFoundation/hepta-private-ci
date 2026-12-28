# ac23 已观察 BP/GN 开发资料的独立算术准入

## 1. 结论与范围

对 qvi_unknown_state_gn_v1/development_ac23_level0 和 development_ac23_level1 的现有原始资料检查后，两组的 evidence_status 均为 **valid**；BP、GN 共四个已报告 forecast endpoint gate 均由保存数组复算为通过。没有发现新的实质性原始资料矛盾。这里的 valid 表示下面明确列出的源码绑定、保存数组及记录之间的一致性通过，不表示重新执行了拟合或证明了完整执行历史。

本增量只新增本目录中的：

- [collect_saved_gn.py](collect_saved_gn.py)
- [test_saved_gn_evidence.py](test_saved_gn_evidence.py)
- [GN_EVIDENCE_REVIEW_ZH.md](GN_EVIDENCE_REVIEW_ZH.md)

没有运行优化器、模型前向、导数 replay、实验 RNG 或新的开发/资格实验。负控只改动内存中的已有记录副本，不改动已有证据。没有编辑当前或冻结的 fitter、测试、driver、protocol、snapshot，也没有提交或推送。

后续主代理对工作树 driver/protocol 的 v2 修正不参与本次准入。collector 固定读取 ac23 的 Git 对象及每组自己的 source_snapshot，没有把新 driver 的行为追溯赋予旧资料。

## 2. 身份绑定

| 身份 | 值 |
| --- | --- |
| 来源 commit | ac23f69e62cc1876ae1a5665ff242c9bf6bca516 |
| 来源 tree | ef47693d6d0ca6852d49fbceb354826cedc6168b |
| 保存 observations 字节数 | 81753 |
| 保存 observations SHA-256 | bf7c27fa316beb4ca98049c638a13c3b9e32d96a5415d7ce2bb3ff430e75a0ad |
| 复用的纯算术 helper | collect_unknown_state.py |
| helper SHA-256 | 33722478b06b85750cf0773e474193ca6ba6408623f97db28dc522db6400b496 |
| collector SHA-256 | 55226d0d3589466880a8bde762dd953690ec57b9662cbc84bde3c280d8020746 |
| audit test SHA-256 | 2dbb109350f167c349beec8b6a38ef2b456e46802f4bf402de52518fb4c28199 |

collector 从已提交 driver 的 AST 提取 SOURCE_PATHS，核对全部 17 项 manifest 覆盖、每份 snapshot 的字节数、SHA-256 及与本地 ac23 Git blob 的逐字节相等；receipt 中的 protocol 必须等于该 commit 的 protocol。记录的 publication tip 还须在本地 Git 中包含该 commit。这是本地对象及记录的绑定，不是对远端发布时间或运行时实际导入过程的独立证明。

observations 文件按固定字节身份准入；解析使用本次捕获的同一份 bytes，避免 collector 自己再发生“核验一个文件版本、解析另一个版本”的分离。JSON 拒绝重复键和非有限常量，NPZ 拒绝重复数组名、非数值及非有限数据。每个已消费原始文件和 snapshot 均在输出中列出路径、字节数和 SHA-256。

旧 fitter 两份源码仍为：

- fit_gn.py：c14d8b106c353bdf2f34c1403953a88f9dc52a12b22e560cfa3f06b78638c688
- test_fit_gn.py：0956f40fef0af07941a2b5b2841307fa7119f1507da0a4f92d775f51edf2ec61

## 3. 从保存资料复算什么

### 3.1 参数、两个起点与选择

每个联合训练向量必须是 65D：五个共享权重及三行各自的 20D 潜态。每个新轨迹校准必须单独保存 20D 向量，不把两个校准拼成一次优化或共同选择。全部起点、候选与成功 history 点按冻结 protocol 的显式 bounds 检查；两个起点必须与声明的初始化一致。

每个 fit 的两个 attempt 均须保留。candidate 可以是有界、有限的预算停止点；optimizer_success=False 不被改写成收敛，也不因此删除其工作。选择必须是两个合法 endpoint 中最小的前缀 loss，且记录的选中向量和 loss 不得在后续阶段变化。

校准的 fixed_parameters 与联合训练选中向量的前五维按 canonical binary64 字节比较，包括 signed zero；一个 ULP 的改变也会拒绝。该检查证明已保存记录的冻结权重相等；没有逐次重放每次模型调用来重新证明运行时调用参数。

### 3.2 未知初态解码与预测

沿用固定的三个状态块大小 6、7、8，各块最后 logit 为零；18 个自由 logits 作稳定 softmax，再拼接两个自由初始边界。b0[2] 不进入向量，解码值为 0.6。保存 forecast 的 x0/b0 必须与选中向量的解码相符。

collector 核对保存 observation 的形状、teacher initial state、teacher event/target 相等和 cell mass；然后从 forecast 数组独立计算：

- future RMSE；
- clean prefix RMSE；
- 最大 cell mass 偏差；
- 解码初态与保存 teacher 初态之间的平均 L1 距离；
- 用实际观察前缀计算的选中训练/逐行校准 loss。

保存 forecast 只提供每步三组 cell mass，并没有保存全部预测状态轨迹。因此这里检查的是保存的 mass 和事件非负性，不声称重新证明了每个内部队列分量的演化。

### 3.3 GN 归一化与 QA

令全部前缀观察条目数为 \(M\)，冻结 loss_scale 为 \(s=0.02\)。从保存预测、clean target 及保存 normalized noise 构造

\[
r=\frac{\operatorname{vec}(\widehat E-Y_{\mathrm{clean}}-\sigma Z)}{s\sqrt M},
\qquad
\mathcal L=\tfrac12 r^\mathsf Tr.
\]

collector 直接用这个归一化 residual 计算联合 loss，并与 \(\tfrac12\operatorname{mean}((\widehat E-Y)^2)/s^2\) 交叉核对。校准逐行复算。与保存选中 loss 比较采用 rtol=2e-12、atol=1e-25，避免通用 1e-15 绝对误差门把几乎为零的 GN loss 的明显比例错误放过。

GN QA 另检查三个确定性 cosine 方向、起点和正负探针向量、保存的 \(Jv\) 与 residual 中心差分数组之间的逐项最大误差、单探针/全局最大值和声明的 QA gate。保存 history 中的梯度还独立与保存探针 loss 检查

\[
v^\mathsf T g\ \simeq\
\frac{\mathcal L(z+hv)-\mathcal L(z-hv)}{2h},
\qquad g\text{ 为归档的 }J^\mathsf Tr.
\]

此额外标量一致性检查使用冻结的 2e-8 绝对阈值，不能把它解释为与 residual QA 相同量纲的实验协议。两组训练的两个冷起点还分别核对 BP 独立执行所得的完整 65D gradient 与 GN 归档 gradient，以及对应 loss；共四个跨方法起点比较通过。

**可验证范围的限制：** GN 没有持久化完整 QA residual 或 Jacobian。因此，不能仅凭这些档案重新计算完整 \(J^\mathsf Tr\)、重算每个 Jacobian digest 或重新推导归档的 residual 中心差分。这里核对保存的方向量及 loss 关系，并借助独立 BP 记录检查共同冷起点。未选中 endpoint 和中间 history loss 也只作内部一致性检查，不能冒充独立 forward 重算。digest 可检查格式和同点缓存身份，不能补出被有意省略的矩阵。

## 4. 工作、缓存与失败分类

GN 每个请求的计数从 history 的 evaluated/cached/rejected 状态及每行 forward/block_jacobian/assembly/complete 阶段重新相加。核对内容包括：

- 请求、末尾点缓存命中和实际配对求值次数；
- 成功/尝试的 forward 与 block Jacobian 调用；
- 每个完成行的三个 cell × 步数；
- 25 列联合切向或 20 列冻结校准切向的 local_tangent_steps；
- batched_cell_steps、root-iteration 记录及各层和；
- optimizer 的 residual/Jacobian callback 数、endpoint 检查及两次启动；
- QA + 两个 attempt = fit 总计，之后再累加两个独立校准与 forecast。

cache hit 必须命中同一 evaluator 的最后一个成功精确点，向量、loss、gradient、Jacobian 形状及 digest 均相同，且不能再计 primitive 工作。失败调用之前已完成的行必须保留。失败 forward/block 调用对应 incomplete_work_calls；primitive_work_complete 必须与它一致。底层没有返回的失败内部 root iterations 保持未知，不能补零或把失败工作当作未发生。

BP 的正常工作关系、QA、两个起点和 endpoint 选择复用已发布的纯算术 helper，并增加冻结权重字节比较及 QA 与首个保存 gradient 的方向一致性检查。helper 不导入 fitter、模型或 SciPy。

输出分开处理：

| 状态 | 含义 |
| --- | --- |
| evidence_status=valid，gate 通过 | 必要记录齐全，一致性及科学门通过 |
| evidence_status=valid，gate 失败/记录拒绝 | 已保存的数值结果确实不过门，或保留了停止阶段、错误与工作；不能删除或改作缺失样本 |
| evidence_status=incomplete | 必需文件/字段缺失，或本地 provenance 对象不可用；不推断科学成功或失败 |
| evidence_status=invalid | 字节身份、结构、数值、选择、计数或指标等存在矛盾/损坏 |

已报告的 root iterations、时钟及实际模型调用仍是原运行记录，不是本 collector 独立计时或重放的观测。汇总中 GN 特有的 forward_calls/cache_hits 等只覆盖 GN fitter；旧 forecast wrapper 和 BP 没有这些键，不能把该小计说成整个流程所有调用的计数。

## 5. 两个 level 的复算指标

下表均来自已有原始数组的算术复算；不是新训练结果。

| level | 方法 | 选中联合前缀 loss | train future RMSE | new future RMSE | 两组最大 mass error |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | BP | 8.231533966079606e-08 | 2.072287490301377e-06 | 4.919175560629837e-06 | 1.3322676295501878e-15 |
| 0 | GN | 4.18464935977817e-15 | 6.761997995872769e-10 | 5.903353437345228e-09 | 1.5543122344752192e-15 |
| 1 | BP | 1.979374992978564e-07 | 1.166464527070732e-06 | 2.769341630410841e-06 | 1.1102230246251565e-15 |
| 1 | GN | 1.0471037000307903e-07 | 1.9040665788497977e-06 | 1.5058644190166851e-06 | 1.1102230246251565e-15 |

level 0/1 的 RMSE 门分别为 1e-5 / 3e-5，mass 门为 3e-13。每行校准的保存选中 loss 也全部通过原始前缀复算，未用两个新轨迹的均值替代单行验证。

GN 归档 residual QA 的最大差异为 1.1766363924858858e-11；新增 \(v^\mathsf Tg\) 对 loss 中心差分检查的全局最大差异为 2.6921433832205466e-12。联合训练及两个校准的选中 attempt 顺序如下：

| level | BP | GN |
| --- | --- | --- |
| 0 | [0, 1, 0] | [1, 0, 0] |
| 1 | [1, 1, 0] | [1, 1, 1] |

最大权重误差从保存选中权重复算：level 0 为 BP 0.5598920357683707、GN 0.00011449827226817089；level 1 为 BP 0.13802844823216576、GN 0.22583603955323694。这些差异不支持普遍恢复真参数或全局优化的结论；两方法的 optimizer、QA 和预算定义本来就不同。

## 6. 旧 ac23 的成本缺口与 TOCTOU

| level | BP reported inclusive 秒 | GN reported inclusive 秒 | reported common + 两 exclusive 秒 | process before final save 秒 | 未分配差额秒 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 144.23816487699514 | 98.26696385399555 | 241.80116452099173 | 241.8044282560004 | 0.0032637350086588413 |
| 1 | 163.6592652380059 | 126.79165375899902 | 289.41481726799975 | 289.42020280900033 | 0.005385541000578087 |

未分配差额严格定义为保存的 process_wall_seconds_before_final_save 减去 common_seconds_per_arm 与两项 exclusive_seconds 之和。不把它分摊成猜测的 template 时间，也不把它直接加到某一方法来宣称完整 standalone 时间。

已确认的旧版本限制全部保留：

1. training.configuration() 在 common 截止与 arm 计时启动之间执行。其 **3 次 scalar QVI root solve** 没进入阶段工作计数，耗时也不在两个 arm 的 reported inclusive 中。具体 template root iterations、耗时均未知。
2. 每个 arm 的 summary JSON 写入发生在其 exclusive 截止之后。这些写入和 template 构造包含在保存的 whole-process before-final-save 时钟内；最后 result.json 写入本身不在该时钟内。
3. full_standalone_cost_known=False。主代理另报的外部 launcher wall time 是另一测量范围，不替换内部保存时钟；本 collector 不估计两者差额属于何种开销。
4. 旧 driver 在核验、复制 observations bytes 后重新打开原输入路径。保存的固定 observations、重新计算的噪声前缀 loss 及 forecast 资料相互一致，支持这里报告的数值一致性，但不能排除原运行当时的 TOCTOU，也不能证明未记录的文件访问历史。
5. 旧 driver 在保存 fit/calibration 文件之后才把已完成工作写入 report 元数据。如果发生保存失败，缺失工作不能由 collector 恢复。必要资料缺失时明确 incomplete，不凭终止摘要补造 counts。
6. 文件名、mtime、receipt 和记录顺序均不构成完整 chronology 或未访问未来标签的证明。

已记录阶段的 primitive 小计如下；这些不是“含所有设置开销的总成本”：

| level | 方法 | scalar QVI solves | reported root iterations | local adjoint steps | local tangent steps |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | BP | 284016 | 14817632 | 277824 | 不适用 |
| 0 | GN | 184608 | 9617750 | 0 | 4344240 |
| 1 | BP | 309792 | 16170551 | 303600 | 不适用 |
| 1 | GN | 182400 | 9547951 | 0 | 4356240 |

## 7. 轻量负控与复核入口

本次新增 **13/13 单元测试通过**。这次 audit suite 的首次完整执行即通过；没有改动或删除旧失败记录。编写本文的首个工具请求遇到宿主 JavaScript 字符串引用错误，修改没有落盘；修正请求后成功写入。这不是科学测试或实验失败。

测试不运行模型，使用已有 level-0 资料的内存副本，验证：

- snapshot/receipt/observations 字节身份损坏会被拒绝；
- 缺失文件、坏 JSON、重复键、非有限值分别得到适当状态；
- 少一个起点、错误最小 endpoint、65/20 形状错误、越界或改动起点会被拒绝；
- 一个 ULP 的冻结权重变化及 signed-zero 字节变化会被拒绝；
- 非末尾 cache 冒充、digest 变化、row/tangent/count 和 completeness 矛盾会被拒绝；
- QA product、direction、gradient 或探针点损坏会被拒绝；
- 一致地记录 QA 失败、两个 not_run attempt 及已支付 QA 工作时，保留为有效的失败资料；
- 一个失败 forward 之前的完成行计数保留，失败内部工作标为未知；
- 内部 selection/history 同步篡改后的极小 GN loss，仍会被原始 prefix 检查拦下；
- 预测被改但指标未改属于 invalid；预测及指标一致且确实不过门则是 valid 的科学失败；
- 解码状态、边界、mass、BP 计数、process 时间关系及重复 case 准入受到检查。

复核命令在仓库根目录执行：

~~~bash
python3 -B -m unittest discover -s research/hcsn_boundary_only_20261219/audit -p test_saved_gn_evidence.py -v
python3 -B research/hcsn_boundary_only_20261219/audit/collect_saved_gn.py --case-dirs research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/development_ac23_level0 research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/development_ac23_level1
~~~

CLI 默认把完整审计 JSON 写到 stdout；可由主代理给 --output 指定一个尚不存在的输出文件，collector 使用独占创建防止覆盖。没有资料时不会生成新资料或启动拟合，测试会说明已有 raw bundle 缺失；collector 的缺失状态不被算作通过。代码和测试通过 AST、无 comment token、无单字母字母变量、无 __future__ 及尾随空白检查。
