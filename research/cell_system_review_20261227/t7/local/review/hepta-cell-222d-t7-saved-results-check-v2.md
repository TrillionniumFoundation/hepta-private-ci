# T7 独立复核 v2：明确支持真实本地执行记录

## 变更原因与冻结身份

在任何 T7 科学数据生成或拟合之前，根代理确认可选 Colab 账户繁忙或已有不属于本任务的 runtime，Kaggle 入口返回 HTTP_ERROR。相应云尝试没有启动本次科学实验。因此，唯一实际 attempt 改由同一源码锁内既有的 `run_bounded.py` 在本地执行。

旧检查器 `hepta-cell-222d-t7-saved-results-check.py` 完整保留，SHA256 为 `7c4169b1f150c98c9a15de5929db66f51e6fefb499710625e551bb3fa7291784`。新增 v2 的 SHA256 为 `6364cc51fe5c4614947cd69b2853919cc0c3db9cb1f79566f216ee145b69c8b7`。补充计划 `hepta-cell-222d-t7-saved-results-verifier-plan-local.json` 的 SHA256 为 `d938a9748421c95ed3b5f5879a8611830473409e4dd9c1ae7eadbdf60f876521`。

这次变更只扩展输入来源和执行记录核验。AST 比较显示只有 `verify_source`、`verify_provider`、`main` 三个顶层函数改变，另外 52 个定义完全一致，包括独立 80 位区间模型、整数 oracle、接受门、逐候选决策与成本检查和全部 assessment 计算。CPU 180 秒、wall 300 秒、11000 个唯一保存 world／参数状态的预算也未改变。

## 本地归档约定

本地 tar.gz 恰有 18 个 regular relative members：

| 成员组 | 数量 | 来源 |
|---|---:|---|
| EXECUTION_PLAN.json、EXECUTION.json、child.stdout、child.stderr | 4 | `run_bounded.py` 的原始文件 |
| results/ 下全部原始研究输出 | 11 | 原始 child 直接保存的文件 |
| t7/SOURCE_LOCK.json、t7/PROTOCOL.json | 2 | 打包时明确加入的冻结源文件副本 |
| OUTPUT_MANIFEST.json | 1 | 打包时生成的逐文件字节长度／SHA 清单 |

清单是打包记录。它不是执行记录，不能代替原始 runner 的计划或结果。归档不含 `CLOUD_EXECUTION.json`、`PAYLOAD_MANIFEST.json`，也不附 cloud receipt。

11 个 results 成员为：`CHILD_ENVIRONMENT.json`、`INTERVAL_CHECKS.json`、`TRAINING_INPUTS.json`、`FIT_RESULTS.json`、`FIT_RESULTS.jsonl`、`NATIVE_CALLS.jsonl`、`NATIVE_RECEIPT.json`、`CANDIDATE_CURVES.jsonl`、`PREASSESSMENT_BARRIER.json`、`ASSESSMENT_INPUTS.json`、`RESULT.json`。任何不完整 attempt 都应原样保存，不补造缺失文件或宣称完成。

## 命令

```bash
python -B hepta-cell-222d-t7-saved-results-check-v2.py \
  --execution-mode local-bounded \
  --repo /absolute/path/to/hepta-private-ci \
  --artifact /absolute/path/to/hepta_t7_local_artifacts.tar.gz \
  --plan /absolute/path/to/hepta-cell-222d-t7-saved-results-verifier-plan-local.json \
  --output /absolute/path/outside/repo/t7-independent-review.json
```

该模式验证原始 `EXECUTION_PLAN` 的 commit、source lock、protocol、资源上限、`retry=false` 和禁止协议变更；验证 `EXECUTION` 保留同一计划，成功退出、未超时、结果存在、源未改变。child 必须自报 `direct-local-process` 并实际拥有协议声明的资源限制。报告明确写 `execution_mode=local-bounded`，不声称 Colab／Kaggle 执行、云端分配或释放。

工具仍核对冻结 cloud entry 及其嵌入源的字节身份，因为它们属于事前冻结包；报告同时明确 `cloud_entry_executed=false`。这些未执行的入口身份不能作为云运行证据。

## 数值范围与准备检查

数学方法、舍入语义、诊断容差、严格门检查、计费规则、未决符号和已知模型限制与 v1 说明相同。工具不导入研究程序、不生成新 world、不调用 native，也不重放 RNG。

v2 固定检查通过，检查本身 CPU 约 0.122 秒、wall 约 0.123 秒，读取科学结果和模型 world 评价均为零。一次内联预检驱动在生成报告时复用了变量，产生 TypeError；它发生于算术断言完成后，没有改动检查器、读取科学结果或运行 native。该准备阶段错误及修正后的完整检查均写入 `hepta-cell-222d-t7-saved-results-check-v2.preflight.json`，没有删除失败记录或计为科学重试。

同行仅静态审查了未变的数值核心，未发现数学或成本阻塞。其指出：本次标准化使 eligibility 为 ±S、modulator 为 −S、scale 为 S，实际整数乘法可整除，因此本次记录不能新增通用非整除边界的实验证据。此外，旧检查器部分 journal 字段的相等比较未排除 Python 的 bool/int 相等语义。v2 保持冻结，另以低成本只读字段类型检查验证实际保存的 sequence、expected、value 确实都是整数；不改变实验或重跑模型。

完整结果核验等待根代理提供唯一实际 attempt 的原始归档后执行。结果另存，冻结源和旧版工具保持不变。
