# 区间终点修复与联合 Q：固定 241 世界

本目录保存一次预注册六臂机制实验。机械检查全部完成，四个新候选均未通过本轮严格研究质量门；生产 NDU 未获验证。C 的根平均任务收益提升是真实结果，新增构图、规划与策略表容量已单独计量。

- 177 个开发世界加已曝光旧 64 个世界；0 个新世界、0 次新 Actor。
- 241 次 exact C maxDP；完整二元兑现 PMF、canonical/legacy 两套全状态价值、每个合法 Bellman Q 的独立见证。
- C 两律均 183 个正根、0 个负根；independent 仍有 859 个 E6 负状态。
- C 两律各 70 个根的 CVaR95 比 E6 差、83 个比 R3 差。
- 正式运行 38.934075 child CPU 秒、39.038882974 wall 秒；全部原始成功/失败记录保留。

完整说明见 [Hepta_Interval_Endpoint_JointQ_241_20261221_0b80_ZH.md](Hepta_Interval_Endpoint_JointQ_241_20261221_0b80_ZH.md)。DISPLAY_SUMMARY.json 是浮点显示摘要；判定使用原始 Fraction exact 值。

## 完整证据

[Hepta_Interval_Endpoint_JointQ_241_20261221_0b80.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-57abd21c4368819193a4ce95458ffebb_8da960a3c0b48191a74898256d846263&account_id=personal)：60,317,117 字节，SHA256 `6187668bfe2542863ececf386aaa4d7326e8300d863e0a71af0cabb593335466`，15,808 个逻辑文件、9,906 个去重对象，全部读回核验。

包内包括原检查点、输入闭包、全部原始输出、所有 protocol、完整开文件审计、预算、stdout/stderr 和未执行 v1。LIBRARY_RECEIPT.json 固定保存身份与版本。完整费用/风险聚合补充包已保存，由 SUPPLEMENT_RECEIPT.json 固定身份；原包也含重新生成聚合所需的所有原始 exact 值。

## 验包与恢复

先用官方 Library materialize 流程得到原包，再运行本目录 unpack_bundle.py。省略 destination 时只验包，不运行模型；指定 destination 时必须是尚不存在的目录。

```bash
python unpack_bundle.py Hepta_Interval_Endpoint_JointQ_241_20261221_0b80.private.zip --expected-sha256 6187668bfe2542863ececf386aaa4d7326e8300d863e0a71af0cabb593335466
```

科学重放应从恢复包另建输入目录，去掉 candidate/、evaluation/、RUN_LEDGER_*、RUN_RECEIPT.json 与阶段 stdout/stderr，再在相同 Python 3.14 / NumPy 2.3.5 依赖布局下运行 `run_stage.py <新目录>`。原 protocol 会检查所有输入和源码身份，并以独占创建拒绝覆盖旧结果。不同依赖目录或库版本属于新数值 epoch，需独立迁移记录。不得把重放当成新的独立世界检验。

构造与评价分别读取 CANDIDATE_INPUT_MANIFEST.json / EVALUATION_INPUT_MANIFEST.json，前者不含 truth；原 manifest 和完整状态轴在包内。仓库仅列精简源与报告；完整 C 原图、V/Q/gap/bitset、策略、PMF 和逐根结果均保留。
