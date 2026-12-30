# 97 个追加提交的增量审计

对比 [db55ef2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/db55ef2e792dd03a86b890ce6ad3e177fbaa083f) 和 [9665106](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9665106b544c28e3c32345b34993aaf3250e19b0)。GitHub 比较页的文件列表截断在 300。逐层树和本地固定提交的完整差分均显示 780 项新增、零删除、零更改。全部落在 research/ndu_portfolio_continuation_20261229 下。708 个不同 Git 对象，含 232 个 Python 路径、49 个 Markdown 路径。其余 499 个路径有对象标识，未将它们算作全文检索。

已读正文 255 个不同对象，1,680,383 字节。168 个从 Git 对象库取得，87 个补取固定提交的公开原始字节，均用 Git 对象标识校验。其中 33 个包含 HCSN，5 个包含 theta 或 θ，零个命中独立的 PFT 或 parameter field。只表示字面检索，不能单凭命中判断数学等价。相对[前一区间](AUDIT_NDU_ZH.md)新增 244 个不同对象，总计 16,727。该数字限于已列范围内的正文对象，既非训练样本量，也不包括未访问仓库或所有版本历史。

| 增量子树 | 路径数 | 与基座的关系 |
|---|---:|---|
| natural_inputs | 666 | 原窗口资格与运行记录不能替代多来源能力。保留旧失败和未走到的分支 |
| continuation_moment_residual_v1 | 45 | 用联合矩和残差界比较候选和保留项。需要共同的支撑、费用和观察者 |
| hcsn_cost_reset_sensitivity_v1 | 23 | 记录实际重置、执行代价和耦合。换状态空间或改重置时须重新论证 |
| conditional_calibration_v2 | 15 | 校准需要说明条件集合和未覆盖事件 |
| continuation_moment_calibration_theory_v1 | 11 | 均值和二阶矩必须来自同一条件分布 |
| encoder_control_reduction_v1 | 11 | 编码压缩是否改变可行动作及条件控制核需要独立验证 |
| continuous_residual_policy_v1 | 9 | 固定策略的连续极限和离散残差不能直接当作新架构的收益 |

另见[主线细读与独立有限支撑探针](main_delta_zh.md)。新增数学条件可帮助筛掉不可行的控制值。没有同资源、相同任务的实测证据支持用这批控制推导替换现有事件基座。对话端的两种状态与单一模式仍按外部结果判断。

## 复核

[核查器](verify_delta97.py)和同目录的五份分片 delta97_0.tsv 至 delta97_4.tsv 各记 156 个路径。无参数核查摘要、分片和去重。有两端完整历史和对象时，可加 `--repo`。若源程序由独立缓存提供，再加 `--objects`，目录内按 Git 对象标识命名。核查会重读原始字节，核对 Git 标识、SHA-256、长度和正文词项计数。
