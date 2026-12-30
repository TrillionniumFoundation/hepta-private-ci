# 直接赋权、既有训练与保留回执分开核验

## 恢复到 24 个模型快照

从 [CREMA 权重分片](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/crema/evidence/gpu_crema_parts) 的 P1223 至 P1237 重组 7,071,204 字节。重新计算 Git 对象身份 f94cae05d1dbe6810a4af775a1755e85ae58e23b，与独立登记的[整包 P1222](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/crema/evidence/gpu_crema/weights.zip) 完全相同。分片与整包共有 16 个不同 Git 身份，实际只含一组快照。外层 SHA-256 为 aee02ef21f499e73122ce8c0567b9ebe0f27a3696f52d3fee9d0b005c88e0996。按同包封存摘要重新验证 24 个检查点。只读取内层 ZIP 编号存储块，未反序列化 pickle。封存元数据记载 12 组拟合均有非零梯度，故这些快照不能计作纯手填模型。

| 上游结构 | 78 步开发 NLL | 12 秒档开发 NLL | 12 秒档步数 | 12 秒档开发 Top-1 |
|---|---:|---:|---:|---:|
| lif | 4.11586 | 3.70308 | 619–622 | 9.85% |
| literal | 3.94287 | 3.66030 | 380–421 | 9.82% |
| smooth | 3.94488 | 3.66666 | 394–402 | 10.06% |
| sdpa | 3.89864 | 3.48277 | 1,093–1,180 | 13.28% |

每栏是从封存开发统计重算的三个种子均值或范围，未重训、未读留出标签或复算预测。两种计量下 literal 均落后 sdpa，NLL 差分别为 0.04423 和 0.17753。12 秒档更新次数相差较大，不能把等时差额全部归因于表达能力。封存的 ridge 开发 NLL 为 3.92646，比 78 步的 literal 还低 0.01640。

相同种子两时点按内部编号比对，literal 和 smooth 各有 9/54 块未变，合计 327,884 字节，全部块共 433,132 字节。单一最大块就有 327,760 字节。元数据只报告 26,312 个参数。文件大小与参数量不能直接互换，也不能把大块相等解释成大部分可训练权重被保留。没有反序列化参数映射，未对存储块的语义作猜测。

## 参数场实际写出和定点偏差

[物化结果包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/parameter_field/v2/pocket4/EVIDENCE.tar.gz) P1242 内有两份不同层次的资格记录。第一份可直接比较 4×65 的数值表，只有零基坐标 (1,63)、(2,63)、(3,63) 变化。27 个小例的报告均为零梯度、零优化步。第二份实际 provider 的记录中，事件成本改价后 emit 不再可行，hold 的值从 1.197139 降到 0.779450，选中动作仍为 hold。这里核查数据和参数，未执行 SQLite、provider 或原始日志。

用每个二进制浮点数代表的精确分数计算 $b+2s+10e+r$。数值表端点恰好等于报告的 binary64 目标 0.22999999999999998。provider 物化端点与 binary64 的 0.8 相差 $-5/2^{56}$。[另一份说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/parameter_field/provider_integration/README_ZH.md) 列出的最后两项末位略异，差为 $-12/2^{56}$。两版本在这个端点相差 $7/2^{56}$，按精确分数扣费的相等边界可能因选择版本而变化。不能仅凭说明与记录的数值差断定同一运行出错。

逐系数最近舍入到 Q24 后，两种任务的端点都比最近目标少 4 个刻度。保持零偏置且要修复这个端点，需 $2a+10b+c=4$。若每项至多改 1 个刻度，$b=0$ 时最大为 3，$b=1$ 时最小为 7，$b=-1$ 也不可能。限每项至多 2 个刻度，穷举后按二范数最小唯一选取 $(2,0,0)$。因此同时适用的局部修复是给时间价格增加两个刻度。这只解决单一端点，未验证原参数场完整度量下的驻点、信任域、其他资源负载或真实策略收益。

## 保留测试的证据边界

[保留测试包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d13bd356ab9bff648b1549a0a7c99fee26bfbcbb/qualification/hcsn_sustained_20261128/crema/retention) P8412 和 P8413 都注明使用合成工程夹具。各自的五项测试通过记录含 101 文件归档往返零错配，但两份基线同时列出缺失的 12 个检查点。严格版旧格式恢复记录明确没有补造其分数。不能从这两次往返完整性测试推出旧模型任务保留有效，也不能将它们与上述 24 个快照合并计算独立成绩。

本批净增 19 个 Git 身份。目录 cache 需存入 15 个分片和 P1242、P8412、P8413，按 Git 身份命名。P1222 的身份从分片重建即可。

~~~sh
python3 -I -B history_coldcheck_index.py ledger.jsonl history_batches_9366.json --output cold_map.json --inventory cold_gaps.json
python3 -I -B history_coldcheck.py cold_map.json cache
~~~
