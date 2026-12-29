# 固定策略区间决策的两次复算

对 [原研究](../../ndu_portfolio_continuation_20261229/rust_moment_ndu/POLICY_INTERVAL_README_ZH.md) 以 a809850338fd53a8474991415adb501df5b9981e 为锚点。复用原始 576 条 Decimal 策略根记录与同一冻结输入，分别调用保留的探针、集成树上从源码构建的探针。两次都实际执行资格程序。每次另求 144 个独立标量参考。源程序规定的宽度目标全部通过，54 组中的 18 组触发 66 个动作替换。正常策略和相同策略重复配置没有替换。组数包含重复控制，且仅有 36 种不同的模型与策略组合。训练步数和自然模型调用次数均为零。

原探针 SHA-256 为 185c396f7ba7d630dd069ca54f86522417ceb2c6918a3212c8c6c1d64414b66d。候选集成树的 codex-rs 对象为 0894cd63a0ca5c30ead72e4c90a5ba147f83d42b，重新构建的探针为 573bcd664530296ee8a4a6696e17b1cd17761feddd77d4cb0b17fc12133c5d56。两台设备由同一研究方控制。

## 先核验原始记录，再拆开时间和结果

原始逐字节比较在 RUST_OUTPUT.tsv 处失败。保留这个结果。[比较程序](compare_policy.py) 对每次记录检查决策、输入和探针输出与各自的封存摘要相符。逐行核对 TSV 第六列与相应决策的 elapsed_ns 相等且为正，然后去掉两处计时，并从整份资格记录中去掉 elapsed_seconds。输入、备份参考和比较明细三份文件保持原始字节完全一致。其余所有数值、动作、工作计数与判定归一后的共同 SHA-256 为 80523b8cce23404b7b1ed38ee129d318b20ab7f6284115bfb2b5de835eaf1ddc。逐行时间和逐文件原摘要保留在 [原探针复跑](report.json) 与 [重新构建复跑](independent.json) 中。

## 复算入口

在本目录用 `python3 -BS review.py .` 检查两次记录一致性。若持有相应冻结数据，可另用以下命令复跑。STAGE5 应含 INPUTS.json、RUST_OUTPUT.tsv、DECIMAL_ROOTS.json 和 QUALIFICATION.json。最后两份需要完整的前阶段记录。每轮使用全新输出目录。SRC 指向上述研究目录。限制为一个处理器、512 MiB 地址空间与 120 秒。

~~~sh
(
  ulimit -v 524288
  timeout 120 taskset -c "$CPU" python3 -B "$SRC/qualify_policy_interval.py" \
    --probe "$PROBE" --source-freeze "$SRC/POLICY_INTERVAL_SOURCE_FREEZE_V1.json" \
    --stage5-root "$STAGE5" --stage5-freeze "$SRC/STATIONARY_ENCLOSURE_SOURCE_FREEZE_V1.json" \
    --input-manifest "$SRC/actual_policy_interval_v1/INPUT_MANIFEST.json" --output "$NEW"
)
python3 -BS compare_policy.py "$SAVED" "$NEW"
~~~

离线收据检查不能替代原始记录重算。这次复核支持已知有限模型上区间决策的可复现性，不能由此推出真实训练收益或真实市场结算资格。
