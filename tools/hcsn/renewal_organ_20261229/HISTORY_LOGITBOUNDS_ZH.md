# 仅改末端能否胜过改动全体，以及旧版正确项是否保住

本轮净增 41 个不同 Git 对象。其中 39 个检查点逐件验证外层身份和 SHA-256，静态检查 1,665 个 ZIP 编号存储块。另两件是可独立重读的原生开发集 logits。对照四份以前核验的结果记录，不重复计数。未反序列化 pickle、运行历史代码、下载标签或训练。

## CREMA 的 24 个可定位快照

[原始目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/crema/evidence/fisher) 中，R10191 的 24 项选择候选能逐项连接到 P2564 至 P2610 中的 24 个未审检查点。检查 16 和 128 步两个状态。各检查点有 7 个编号块，前六块每块 30,720 字节，第七块 98,304 字节。三个种子中，head 从 16 到 128 步只改变第七块。full、shuffled 和 bp 三种方法在两个时点间七块全变。这个差异与报告中写入 read 和 projection 的计数模式相符。未解析对象图，因此按报告解释块角色时仍须保留条件。

根据 R10191 各自的开发选择回查 R10193 各候选的已存冷启动分数。两版选择不是总指向相同检查点，full 和 shuffled 各有一个种子改变步数。R10192 引用的终验摘要和 R10193 引用的选择摘要分别与实际文件吻合。下表是重新汇总的三个种子均值，未重跑预测。

| 方法 | 原始 NLL | 原始 Top-1 | 温度先验 NLL | 温度先验 Top-1 |
|---|---:|---:|---:|---:|
| full | 4.276097 | 4.475% | 4.204171 | 4.704% |
| shuffled | 4.276199 | 3.255% | 4.204424 | 4.653% |
| head | 4.274109 | 4.170% | 4.200837 | 5.034% |
| bp | 4.129707 | 3.483% | 4.046616 | 6.178% |

两列 NLL 中，仅改末端的 head 都略好于 full，bp 均更低。原始 Top-1 排序不同。这批证据没有显示全体改写在两种评分设置上都值得增加写入量。没有检验差异显著性，也不能把旧实验中有监督的写入过程当作直接手填。另 12 个 [CREMA 快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/crema/evidence/run)和 3 个早期成本测试对象只计入完整性核验。

## 原生笔迹读出的精度证据

按[原生测试格式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/tests/trained_predictions.rs)重读 P1309、P1310。每件含 1,495 行、10 类、小端 binary64，全部有限。[导出说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/export_trained.py)表明是历史训练模型的开发集结果。raw 和 anchored 使用不同检查点，不能把两者差异全部归给读出折叠。

| 系统 | 上游原生正确数 | 上游相对 Torch 最大逐项误差 | 本轮最小首二名分差 | 本轮中位分差 |
|---|---:|---:|---:|---:|
| raw | 1,135 | 0.00002080 | 0.00004926 | 1.18550 |
| anchored_folded | 1,357 | 0.00012104 | 0.00320083 | 3.68402 |

两个系统每一行的首二名分差都大于各自上游最大误差的两倍。若上游误差界成立，三角不等式保证替换为对应 Torch 输出不会改变任何一行首选项。该交叉检查独立使用了实际 logits。误差界和正确数仍取自[原回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/results/NATIVE_QVI_RESULT.json)，没有读入 Torch 输出或原始标签。

## 净增 222 项并不能推出零退化

逐行比较两个原生系统，有 360 行首选项不同，1,135 行相同。若两个正确数在同一批标签上计算，令 $L$ 是旧版正确、新版错误的项数。两版相异且新版获益的项数是 $L+222$，相异且都错的是 $138-2L$，相同且都对的是 $1135-L$，相同且都错的是 $L$。非负约束给出

$$0\le L\le69,\qquad 222\le L+222\le291.$$

对每一个这样的整数都能分配真实类别使计数相符，两个首选项不同时还有八个第三类可选。这是锐界。只凭整体进步和置信度不能证明旧版所有正确项得到保留。

若只在 360 行相异项里切换任意 $k$ 行，最差净变化是

$$\min_{L=0,\ldots,69}\{\max(0,k-(360-L-222))-\min(k,L)\}.$$

遍历得到 $k=138$ 时最差恰为 0，$k=139$ 时最差为 1。这是已知总数约束下对现有两份输出的组合结论，不提供新输入的策略保证。没有按标签挑选子集，也没有据此更改评测模型。

## 复核

默认重读所有对象。附带结果由回执模式生成，复用初次逐件静态检查的存储块摘要，重新读取两个原生输出和 R10191、R10192、R10193、R12169。若要独立重算全部 ZIP 存储签名，应使用默认模式。

~~~sh
python3 -I -B history_logitbounds_index.py ledger.jsonl history_batches_9366.json --output bounds_map.json --inventory bounds_gaps.json
OPENBLAS_NUM_THREADS=1 python3 -I -B history_logitbounds.py bounds_map.json cache
OPENBLAS_NUM_THREADS=1 python3 -I -B history_logitbounds.py bounds_map.json cache --receipt
~~~
