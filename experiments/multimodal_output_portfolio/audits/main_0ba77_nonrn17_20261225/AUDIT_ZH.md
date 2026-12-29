# Main 0ba77 非 RN 增量独立审读

## 结论与覆盖

固定审读区间为 \`11d2197b359893bd3294b83feee5c4ff7626490e → 0ba77fe1205dcee1074c200341fbf7996fa9bb68\`。本提交共 46 路径；本报告完整覆盖分工中的 17 路径，RN-F32 的 29 路径由 runtime_hia 另审，不能把本报告写成整提交 46 路径已由一人全审。

这 17 路径包含实际九源八臂数值比较、保存数据审计及失败历史、状态势/事件概率纠正，以及 862 行跨阶段汇总。新增数值比较的源码、保存结果和公开口径基本一致，负结果与成本差异均保留。建议按固定 blob 原样合入研究分支，并同时保留本审计的措辞纠正和证据边界；这不等于生产接受、未见数据的有效性或全局 NDU 最优性闭合。

本次没有执行原科学源码、Torch/NumPy、模型、优化器、HIA、oracle、LP 或旧资格。独立标准库读取公开 JSON，重算已有汇总的标量算术；没有取得或解码私有预测/权重 NPZ/PT。原私有 ZIP 的保存数据审计是被审读的既有证据，不冒充本次重新跑过的审计。

## 可直接核验的身份

- 目标提交根树：\`b2f5e51dc216909ba77b97c4b886590f4375ad58\`。
- research 树：\`43073acfeac93e7f85c4fa14c4269289f8276a6f\`。
- WSP 子树：\`1f853a2580048c6c8b077c0fb74c179e401d9e1d\`；递归返回 460 条，\`truncated=false\`。
- 本分工 17 个原文共 390,751 字节、7,062 行，每件核 Git blob；源只写独立审计目录。
- 两个修改件的原基线 blob 分别是 README 的 \`ad7dea56fee9da62ac8f4ece9369e7b4d90aae02\` 和 POTENTIAL_RESULTS 的 \`3ee34fe4c851f7a8bf6818c42e5e02c3f236871e\`。合并时应核当前对应路径是否仍是这两个基线，保留其他并行修改。
- 额外全文只读上游固定提交 \`76a4b00513e4d1abb55794efd6617ce3dbd22168\` 的 methods.py、numerics.py、baselines.py，核其 hash 与本研究原协议及审计输入相同；不运行上游。

机器清单见 MERGE_PLAN.json，逐成员 SHA/长度见 REVIEW.json。完整原 source、compare、子树及补充上游源随审计归档保留；修改和删除远端 ref 均为零。

## 实际九源八臂：闭合了什么

[RUN_NUMERICAL.public.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/research/wsp_continuation_20261225_3b67/diagnosis_numerical/RUN_NUMERICAL.public.py) 和 [原冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/research/wsp_continuation_20261225_3b67/diagnosis_numerical/SCIENCE_PROTOCOL.json) 对应九个已公开小 MLP：MNIST 目标7、Fashion-MNIST 目标9及2，各三个固定 seed。固定 200 个 repair 样本、原验证与测试、原选择规则；特征和 bias 冻结。定位行只有 32 权重，全行消融320，不能写成训练整个模型。

八个菜单全部预先列出；每菜单含 source 的验证预算不超过10。排序沿用 round14 的验证 BA、原330坐标L2和固定候选次序；正 BA 及每类 recall 损失最多0.02的门失败即回退。解析方案计算固定特征的 ridge/pseudoinverse 方向；错误行和全行消融保留。QP 用 SLSQP 做有限数值提案，然后检查原保护约束和序列化 F32 候选；没有精确全局 QP 证明。Adam 同一行固定1000 epochs、每轮4批，共36,000次 backward，没有因当前测试结果提前停或改菜单。

全部九源的选择记录、44个所选非source checkpoint、224项 seal 在实际测试 tensor 构建与推理前完成。随后只测试所选序列化模型。源码初始身份核验仍会不透明读取并 hash 测试 IDX 原件，因此“测试前封存”的准确口径是没有先用测试标签/预测做选择，不能扩写成“测试文件字节从未读取”。日志顺序与 hash seal 也不是独立可信时间戳。

以下从保存的72行公开测试记录及已有审计汇总独立对账，单位为百分点，九源等权，包含 fallback 的零值：

| 方法 | 验证接受 | 原测试门 | 平均测试 BA 增益 | 平均最差类 recall 损失 |
|---|---:|---:|---:|---:|
| 定位解析，全强度 | 8/9 | 8/9 | 3.220919 | 0.565742 |
| 定位解析，阻尼 | 9/9 | 9/9 | 3.517586 | 0.732409 |
| 全行解析，全强度 | 3/9 | 3/9 | 1.341631 | 0.315749 |
| 全行解析，阻尼 | 8/9 | 5/9 | 2.101631 | 1.315749 |
| 错误行解析，阻尼 | 6/9 | 3/9 | 0.023799 | 0.466465 |
| QP，全强度 | 0/9 | 0/9 | 0 | 0 |
| QP，阻尼 | 9/9 | 9/9 | 3.347935 | 0.821867 |
| Adam，同一行 | 9/9 | 8/9 | 3.600680 | 1.206686 |

定位解析阻尼减 Adam 的九点平均为 −0.0830940749 pp，4胜5负；QP 阻尼为 −0.2527451306 pp，3胜6负。后两种直接方法在这批固定样本的最差类门上较好，但平均 BA 增益未超过 Adam；不能选择性将它们写成普遍优于 BP。QP 全强度九例全部退回 source 是真实负结果。

[SCIENCE_PUBLIC_RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/research/wsp_continuation_20261225_3b67/diagnosis_numerical/SCIENCE_PUBLIC_RESULT.json) 的333个唯一候选、378菜单条目、45复用、72次选择、44个非source选择身份和53测试向量之间没有发现计数矛盾。本次实际重算8组摘要、72个对 Adam 的标量差、157条计时的分组和公开身份关联；未独立重算私有预测标签准确率。

## 保存数据审计及官方对照的边界

[AUDIT_SOURCE.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/research/wsp_continuation_20261225_3b67/diagnosis_numerical/AUDIT_SOURCE.py) 的标准库 NPY/NPZ 解析覆盖固定 little-endian i8、UTF32LE 名称和官方 Fortran 布尔矩阵，不反序列化 PT、不导入 Torch/NumPy。它以保存标签/预测重算737组指标、选择/回退、72菜单，复制原 NumPy1.26.4 十项 mean 规约和原 Python 左折叠顺序，避免把末位加法顺序差当科学差异。

已保存审计核249原载荷加manifest、224 seals、24上游文件，并在前后绑定36个输入。它报告36组 × 10,000个官方 correctness 位完全相同，来自 SOURCE、Adam、定位解析阻尼及QP阻尼。这里相同的是“预测是否正确”，不是完整 logits、错误类别ID或权重。ASTRA只核名称/列顺序，没有重演会话。

本次独立读回核对36条公开 OFFICIAL_COMPARISONS、360,000个 reported elements、各记录 zero mismatch、正确数与向量身份一致。实际360,000个原布尔数组没有被本次重新解码。norm、tensor support、QP几何/求解过程继续依赖原运行记录和 opaque PT/seal；原审计也明确没有独立再求它们。

RUN_NUMERICAL.public.py 只替换任务根路径，是未执行的公开投影；其 SHA 不能冒充实际运行原 source：
\`39600f4baadb7e88e99878285daeffb5a56492f5661a26867cbd44dd803b8ef4\`。
AUDIT_SOURCE 保留实际审计 source 身份
\`61b3f2640ffef7161bd07b8466317afb4d3c6f335bd0e820ae1ef4ae65a3cfa6\`。
PROJECTION_MAP 对替换位置和原/公开 SHA 有明确记录。

## 成本和失败不能被均值掩盖

原科学计时8.848845375秒，CPU12.6532888秒，峰值RSS441,492KiB；37,403次线性调用、4,605,263个线性样本处理、36,000次 backward、9,000个 epoch 输出。157段计时及所有共享特征/方向计算保留。共享计算和缓存不会反复归给每个臂，单个构造段与Adam段之比不能作为独立端到端速度比。

实际环境为 Python3.11.15、Torch2.8.0+cpu、Torchvision0.23.0+cpu、NumPy1.26.4、SciPy1.15.3；Torch threads2、interop1。外层请求200%CPU/2GiB/nice19，实际affinity0…31；记录没有声称绑两核或保存运行中cgroup测量。

以下旧失败均未改成成功：

1. 环境准备原256MiB单文件门容纳不了固定 libtorch_cpu.so；首失败156.576698秒，独立 overlay 在正确固定文件门下8.443795秒恢复。不是修改生产环境。
2. 历史 repair.npz 容器SHA不匹配，原失败保留；原参考容器仍缺。新语义合同固定IDX/indices及精确F32 RN(v/255)，原 data_for 的 dtype/array_equal/raw array SHA门通过，但不能从数组一致推出旧NPZ容器字节一致。
3. 保存数据审计v1查错旧82项清单，在指标前KeyError；其原字仍在当时离线的本地环境，远端包没有假称恢复。v2是绑定正确24输入的独立重建审计，不是旧v1字节恢复。
4. staging曾严格拒绝折行base64，随后只去ASCII空白再严格解码/核SHA；未更改数值输入。

新增数值源码尚有已声明范围内的失败保全边界：head_predict 在返回后先有限性检查，部分候选数组在整个case结束前仍在内存；发生异常时有已完成metrics/history前缀，却不能保证当前返回的每个logit原字已保存。此点不否定已完成成功结果，也不能把独立 F32 retention helper 的资格误当成本新数值入口已接入。若未来要求逐算子返回保全，需要独立版本接线；本次不重跑科学。

## 状态势纠正是必要且准确的

[CORRECTION.zh.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/research/wsp_continuation_20261225_3b67/law_observation_scope/CORRECTION.zh.md) 把432条成立关系限定为
\(\rho(v)P_0(v\mid u,a)=\rho(u)P_1(v\mid u,a)\)，这不推出两条件事件概率相同。

保存的 root READ→node1 WAIT→node3/tick2，两law概率Q64区间分别为
[8363196593743459003,8363196593743459004] 和
[8355151386269099262,8355151386269099263]。
第一下界减第二上界是 \`8045207474359740/2^64\`，严格超过 \`18433/2^64\` 的终端缺陷预算。用这两段已发布整数作只读精确减法，即可拒绝“直到tick6不可分辨”及“轨迹TV由五条终端势残差控制”的扩写。

原加权占用势和15变量终端外放松仍按其定义成立，未被这个纠正取消。概率不同也不等于一次观测完美识别；是否可利用须由政策真正可见历史决定。此审没有重算396节点图或取私有原结果片段。

## 需要与原报告一同保留的两项说明

**一、§5.1的单F64预算措辞仍不准确。** 新汇总第367行把
\`75660473739824333/72057594037927936\`
称作“保存F64的精确值”。该分数约分后分母 \(2^{56}\)、分子奇数且落在(1,2)，不可能是单一binary64数的精确as_integer_ratio；该区间F64网格是 \(2^{-52}\)。此前来源解释应沿用“保存F64输入转精确有理数后运算得到的预算”，不改原分数，更不能四舍五入为21/20。本次未改原报告，建议附加说明或另立文字维护提交。

**二、汇总中的新增结果不全有本提交的原件闭包。** §13.5记两次低/高η LP、负Q64上界及低区间仅数值infeasible，§13.7记新的Pocket4现场状态。它们在本轮17件和完整WSP460条树中没有相应本次新源/结果闭包可供本审计逐字核验；原有 two_law_eta1_lp 与 all_eta_readonly_screen 是旧切片，不能静默充当新增运行原件。因此这些是报告来源声明，不列为本审计已独立确认的新成功。将“数值infeasible≠精确反证”、全域仍保留P兜底的逻辑表述保持是正确的。root若要将新LP/现场结果计入闭合，应取得明确原件pin后另审，不需重跑。

## 合并建议

15个新增和2个修改的本分工源码/结果可以作为明确范围的研究证据原样保留，合并清单使用已存在Git blob，不重构科学源码。两修改路径要核原基线；其他研究并行修改由root保留。RN29件等待runtime_hia单独审查，不借本报告背书。

真正新增的是九个公开小模型的实际固定数值比较及它的独立保存数据核验；没有训练自然四模态大模型、没有证明BP可普遍替代、没有解除同输入受预算约束的生成动力学问题，也没有把状态势关系提升为观测无差别定理。后续应按这些具体边界推进。

本报告和 PUBLIC_METADATA_READBACK 仅产生只读审计运算。原模型、旧144头、72头、原九源八臂、592记录、HIA及RN原语均没有再次执行。
