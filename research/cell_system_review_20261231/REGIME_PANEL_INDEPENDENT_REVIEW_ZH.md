# Regime panel 原始记录独立复核

## 结论与范围

本次直接打开恢复的 **HCSN_Regime_Panel_Completed_20261231.zip**，独立重聚合全部 2,560 条记录、1,280 个 seed／符号镜像配对。归档、8 份冻结评价源码、原输入字节重构、14 个方法的终端计数、逐观察损失、调用计数和原统计门均一致。复核脚本实际退出 0；31,019 是字节、结构和算术断言数，不是新的科学样本或模型测试数。

**原候选仍不采用。** 新四类 regime 场景的有限均值改善没有消除旧 Markov 与高 hazard 两个门的失败。原协议本来就将此面板标为诊断性、不可提升生产资格；本次未更改协议、阈值、权重、样本或停止规则。

本报告关于这一个 panel 的数值来自 [REGIME_PANEL_SAVED_RECHECK.json](REGIME_PANEL_SAVED_RECHECK.json)。归档 SHA256 为 d3fae97045993bf4b274ae2d5de81f954fd51cc78360ac10668b1f41d8c340c2，670,011 字节。评价源按固定提交 [9e729709](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9e729709548e47714dac2fb6bd0cd24b0893f2f8/tools/hcsn/regime_belief_evaluation_20261231) 逐字节核对，实际 SHA256 与原协议 8 项 source manifest 全部相同。读取较晚提交不意味着重做较早实验。

## 原机制与实际收益

候选是明确构造的 12 假设 belief bank：保留原 168 个 F32 字，增加 12 个重抽样先验权重和一个每观察重抽样概率，共 181 个 F32 参数。重抽样概率固定为 1/128；假设重抽样保留 latent sign，然后依该假设转移 sign、发出观察。这个时钟是一条实际提供的观察，不是物理秒。参数没有使用梯度、优化器或训练样本拟合。观察后 belief 状态的变化也不是参数自我改写。

每族 256 条记录来自 128 个镜像对。下表的“base”是原 numeric bank，“fast”是原 HCSN fast；两者不能在观察结果后互换为更容易通过的比较对象。

| 预先固定的场景 | regime 正确数 / 256 | 相对 fast | 相对 base | 原 finite gate |
| --- | ---: | ---: | ---: | --- |
| static_iid | 230 | +21.875 pp | −0.78125 pp | 通过：相对 fast ≥ +5 pp |
| markov_iid | 192 | −4.6875 pp | −0.78125 pp | **失败：相对 fast ≥ −2 pp** |
| forced_iid | 242 | −0.78125 pp | 0 pp | 通过 |
| static_long_shift | 228 | +28.90625 pp | −2.34375 pp | 通过：相对 fast ≥ +5 pp |
| markov_high_hazard | 200 | −3.90625 pp | +0.78125 pp | **失败：相对 fast ≥ −2 pp** |
| double_switch | 246 | +1.5625 pp | −1.5625 pp | 通过 |
| regime_static_to_markov | 196 | +1.5625 pp | +9.375 pp | 通过：相对 base ≥ −2 pp |
| regime_markov_to_static | 256 | +6.25 pp | +0.78125 pp | 通过 |
| regime_reliability_drop | 170 | +2.34375 pp | +1.5625 pp | 通过 |
| regime_multiple | 222 | 0 pp | +1.5625 pp | 通过 |

新四族平均准确率相对 base 增加 **3.3203125 pp**；每条 episode 先除以其观察数，再按族等权平均，prequential NLL 改善 **0.01860134547006767 nats/观察**。这不是将不同长度序列的全部观察混为一个总体后再求平均。

十族整体相对 base 的准确率差为 **11/1280 = 0.00859375**，即 +0.859375 pp。候选在部分新场景修复的数量大于回退，同时旧族仍有回退。逐族 repair、regression、配对差分直方图和全部 14 个方法的计数保存在机器结果中，没有删除失败族或只报告净收益。

原 numeric base 与同一个固定 bank 的 unknown_bayes 在这 2,560 条记录上 **终端决策完全一致**。数值 score 并不逐字相等，最大绝对差约 0.000158887。这个事实说明当前 bank 的终端读出被忠实实现；不能据此证明该 bank 就是真实所有任务的正确概率模型。原场景包含 bank 网格外参数及强制切换，名称中的 Bayes 不构成这些实际任务的最优性证明。

## 配对、多重比较与不能推出的结论

本次核对完整输入序列和镜像身份：同一 pair 的 seed 相同、label 反号、每个观察符号反号；每族 pair 恰为 0 至 127，跨族 seed 偏移为 100,000。原输入的六个字段按原冻结 JSONL 序列化后，SHA256 精确复现 da8aa4b6c864b5260bcc7d288b78c890cc5504779913729e4fefbdf5aac10617。未重新生成 latent path，也没有调用原生成器。

设一个镜像对的准确率差为两个记录差的平均，取值在 [-1,1]。原协议对十个 family 差和一个 overall 差分配总 alpha = 0.05，每项 alpha = 1/220。单侧 Hoeffding 半径为：

\[
r_n=\sqrt{\frac{2\log(220)}{n}}.
\]

这里 family 的 n = 128，overall 的 n = 1280。独立脚本用 75 位 Decimal 重算 log 与 sqrt，并用 Fraction 重算计数与配对均值：

- family 半径约 **0.29030230865729545**；
- overall 下界约 **−0.08320790053622709**；
- 原 simultaneous adoption gate 为 false；
- promotion_eligible 与 production_adoption 均为 false。

因此，该 panel 不足以证明 2 pp 的逐族总体非劣性。用 256 条记录替代 128 个镜像对会错误地增加有效样本数。不同 seed cluster 的独立性仍是所声明生成模型的统计假设，并非读取文件就能证明真实开放环境独立同分布。原预定义合成家族的新 seed 结果也不等同于未见任务域的泛化资格。

## 恢复来源的精确边界

最终记录的前 362 条和后 2,198 条可以严格划分：分界位于 markov_iid 的 pair 52、mirror −1 与 pair 53、mirror +1 之间；两个区间不重叠、无缺失、没有重复的 family/pair/mirror 单位。完整 2,560 条输入又绑定到执行前原 INPUTS 哈希。因此，**最终分析没有把 prefix 与 recovery 重复算作新增样本**。

但当前 completed ZIP 没有包含原失败 gzip、原 prefix gzip 和各恢复 batch 原件。本次不能逐字节证明“前 362 条历史 baseline 输出就是失败前已保存的 362 条”。controller 的静态代码会验证原协议、源、原输入和每批区间，汇总时拒绝 gap／overlap；这支持其设计，不能代替缺失原件的独立来源比较。机器结果明确将 original_failed_prefix_and_batch_raw_equality_independently_verified 设为 false。

同样，本次没有重新打开 102 份历史依赖源码和两个实际模型 NPZ；只核对它们在原协议中的身份声明。已有独立原生资格应按其自己的 artifact 和 receipt 引用，不从本次记录复核继承。

## 成本与可复现性

从每条原记录独立求和，得到：

| 原科学记录的计数 | 合计 |
| --- | ---: |
| 提供的观察 | 385,024 |
| 两个 numeric 方法的 forward | 770,048 |
| 两个 numeric 方法的 forecast | 770,048 |
| 历史 HCSN 两核心调用，含终端静默查询 | 775,168 |

它们是原始记录的特定调用计数，不是涵盖所有 baseline 内部算子、进程启动、传输与归档的完整成本。completed receipt 的 elapsed_seconds = 0.0 是 finish 包装默认值，不能解读为整个实验零耗时。原 RESULT 保留 failed_original_runtime_seconds = null、end_to_end_runtime_comparable = false；本次也不作速度优势结论。

本次只运行标准库检查器，没有导入项目模型、运行 actor forward、生成新观察、拟合参数或调用 provider。NLL 采用保存的 binary64 值作为精确有理数再聚合，与原顺序浮点汇总最大差为 **4.440892098500626e−15**，不影响任何门。

复核方式：

~~~bash
python fetch_fixed_audit_sources.py \
  --review REGIME_PANEL_SAVED_RECHECK.json \
  --output SOURCE_READBACK.json

python recheck_regime_panel.py \
  --archive HCSN_Regime_Panel_Completed_20261231.zip \
  --source-readback SOURCE_READBACK.json \
  --output NEW_REGIME_PANEL_RECHECK.json
~~~

输出文件须尚不存在。下载辅助脚本只取机器结果中已固定 ref/path 的公开源码并核 bytes/SHA256/Git blob，不执行这些源码。它不会下载或重跑新的科学样本。

## 对后续机制研究的直接约束

此 panel 已足以排除“增加一个统一重抽样时钟就能保留全部旧任务”的判断。下一候选必须把任务指标、假设模型与数值实现分别检验：观察预测 NLL 改善、终端 latent sign 分类改善、带观察成本的停止策略改善是三个不同目标。

后续已经发生的 dense64、B/R renewal、精确整数 Bellman 与 stopping 进展应使用各自冻结结果；它们不能回写这个失败 panel。本次的 [当前路线矩阵](CURRENT_RESEARCH_STATE_MATRIX_ZH.md) 单独对照较晚进展与可检验的下一步，避免把已经执行并失败的扩库或 renewal 当成尚未尝试的新方案。
