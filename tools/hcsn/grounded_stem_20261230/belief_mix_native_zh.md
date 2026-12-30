# 宽后验单点分解的 Python 原核补验

[上一版](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ca645c12d80dfcac6e36eb3ef49a7df4361e18a7/tools/hcsn/grounded_stem_20261230) 冻结时只执行了 V8 独立算术验证。现在已用两个独立的 Python 3.12.3 进程运行同版 [试验](belief_mix_trial.py) 与 [适配器](belief_mix.py)，以固定摘要载入主线 [三份原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f1ed9b4708b50828590ca4a82996b8d679c01470/research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_core_recovered_v1/science_repo/exact_finite_belief_v1)。未修改原合同、原核或先前冻结件。两份输出均为 32,863 字节，SHA-256 为 `773f61149a2b583843d77f5b3e4018053c2b2f406b9302e7c8bb4a9e6a67df7b`。保留一份 [逐步记录](belief_mix_native.json)。文件名中的 native 指原仓 Python 核，使用 CPython 解释执行。

**19 个逻辑步全部与独立公分母算法相符。** 原核实际执行 57 次，另有 9 次负控尝试，计数按一次完整试验报告。各步都核对每个联合结果的预测概率、可达条件后验、实际观察与下一状态。还逐步对照 [V8 向量](belief_mix_vectors.json) 的状态、概率、条件后验与工作量，并检查 [计数公式](belief_mix_counts.json)。各路径使用相同的合成定义。早先的 500 组半格枚举仍只在 V8 中执行。

| 组别 | 逻辑步 | 原核调用 | 宿主运算 | 宿主约分前、后峰值位数 | 实测条件后验 |
|---|---:|---:|---:|---|---|
| wide65 | 2 | 4 | 56 | 255、128 | 两步分母均为 65 位 |
| rare | 2 | 6 | 98 | 253、127 | 第一步分母 126 位，第二步精确为 $(1/4,3/4,0)$ |
| joint | 12 | 35 | 1,492 | 372、188 | 分母最大位数由第 1 步的 11 增至第 12 步的 186 |
| absent | 1 | 2 | 20 | 3、2 | 联合观察质量为 0，停止 |
| predict | 1 | 2 | 20 | 3、2 | 未给实际观察，只作预测 |
| max | 1 | 8 | 2,584 | 21、11 | 8 个状态，8 个动作，16 个联合结果 |
| 合计或峰值 | 19 | 57 | 4,270 | 372、188 | 17 步更新成功，2 步无下一状态 |

57 次原核调用中 52 次为 `UPDATED`、3 次为 `SUPPORT_MISMATCH`、2 次为 `PREDICTED_ONLY`。其中 `rare` 第二步在第三个单点上报告支持不匹配，另两个单点均有正质量，故合并后仍能更新。`absent` 两支均无质量。计算和归一化顺序见 [分解证明](belief_mix_zh.md)。

## 工作量与拒绝条件

原核主试验记录 81,351 次分数加、9,624 次乘和 1,488 次除，68,431 次系数检查，1,156 次归一化检查，296 次支持检查。原核记录的结果位宽峰值为 64。共 342 次序列化及同数目的摘要调用，两项各计 1,917,158 字节。宿主另有 2,202 次分数加、1,774 次乘和 294 次除，展开为 10,742 次整数乘和 2,202 次整数加，另做 4,270 次分数构造约分。这里未把整数比较、取整除、对象分配、外层摘要和独立参考验算折算成原核工作量。

15 项负控均按预期停止。其中 6 项在调用原核前拒绝，9 项实际尝试一次原核。后者包括 2 项将宽后验直接送入原核的 `INPUT_BITS` 拒绝，2 项成功完成首支后因宿主运算预算或原始乘积位宽不足而停止，以及 5 项原核对缺来源、未知观察、未知动作、超界步号、未选动作下零先验行含超宽系数的拒绝。没有发布部分合并结果。负控原核另计分数加 56、乘 16、除 8，12 次序列化共 8,746 字节。

在独立目录执行，进程地址空间上限 256 MiB，CPU 上限 60 秒。两次进程 CPU 读数约 0.632 与 0.659 秒，进程峰值常驻集 24,356 与 24,300 KiB。数字包括检查、参考验算和输出，不代表纯核推理吞吐。时间与内存不写入可重放摘要。

## 复验与边界

从本组目录运行下列命令，`REPO` 指向已持有固定主线提交的只读本地 Git 仓。只提取三份原件，适配器先核验原件摘要，再从同一份字节加载。

~~~sh
set -eu
umask 077
sha256sum -c belief_mix.sha256
sha256sum -c belief_mix_native.sha256
RUN=$(mktemp -d)
C=f1ed9b4708b50828590ca4a82996b8d679c01470
P=research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_core_recovered_v1/science_repo/exact_finite_belief_v1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
for f in __init__.py contract.py exact_update.py
do
  git -C "$REPO" cat-file blob "$C:$P/$f" > "$RUN/$f"
done
python3 -IB belief_mix_trial.py "$RUN" > "$RUN/trace.json"
cmp belief_mix_native.json "$RUN/trace.json"
~~~

独立验算只覆盖给定合成向量。每逻辑步最多 8 次核调用、4,096 次宿主分数运算、宿主原始及约分后位宽上限 4,096 位。每支都要付出完整核调用成本。此适配器无法放宽原输入核系数、原核逐支预算或无限制容纳增长中的分母。证据未涉及原仓 28 项资格、真实业务、同一预算下单次调用等价性或发布授权。`formal_qualification` 保持为 `false`。
