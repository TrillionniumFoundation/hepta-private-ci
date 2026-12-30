# WSP 原始 95 项控制的独立修复回归

## 本轮结果

固定上游提交：`62a978739b5d64685309c4c3f2dfed6d117d64a9`。

本轮在独立目录运行未改动的原 95 项合成控制：**95/95 符合预期**，无失败，进程 exit 0，完整进程墙钟 0.111672225000 秒，实际行情行数为 0。

这是一份新执行回执。历史原版 44/95、首轮修复 91/95、上游最终针对性 9/9 的记录全部原样保留，没有把历史结果改写成新结果。

## 执行前确认

逐行审阅 `independent_prospective_review.py`、`review_evidence/final_targeted_review.py` 和当前 `prospective.py` 后确认：原 95 脚本只构造内存元数据，调用离线校验函数，写一个临时 JSON 溢出夹具及显式输出文件。没有模型加载、训练、行情采集、网络调用、交易或外部命令。

被测源码一次读取后编译为非 `__main__` 模块，因此不启动被测模块自己的 CLI。`qualify_prospective.py` 仅为记录源码摘要而读取，未执行。已经通过的上游 9 项针对性检查只作来源审查，未重复运行。

原探针 SHA-256 为 `0cd0accb652e3a746896b861ab18611d8273a68a3d091e3790c50733626dd2b6`，与历史两份 95 项回执一致。当前被测源码 SHA-256 为 `31da38f816ee1808c18af1f631a6bd1a42d29e85cbf8af28d22c82dcac8cc3ec`，与上游 9/9 修复回执绑定的源码相同。

95 个案例的名称、预期值及预期 Python 类型与历史两次 95 集合逐项相同。本轮运行前后所有冻结输入文件摘要不变。被测修复源码有意不同于历史旧版本；没有为得到通过结果修改探针、预期值、协议或输入来源。

## 冻结与输出

- `PRE_EXECUTION_PLAN.json`：执行前保存的提交、逐文件 Git blob/字节数/SHA-256、原样命令、工作目录、运行时和数据角色；另保存原案例预期指纹、被测模块 fixture 常量指纹。
- `inputs/`：上述固定提交的不可变副本及三份历史回执。源码取回发生在准备阶段；检查执行本身全部使用本地标准库和本地字节。
- `execute_plan.py`：独立执行器，运行前后核对冻结输入，保存 stdout/stderr，不改探针。
- `outputs/full95.current.results.json`：原脚本实际输出的全部 95 项结果。
- `outputs/stdout.log`、`outputs/stderr.log`：原命令实际进程日志，空 stderr 也保留。
- `outputs/EXECUTION_RECEIPT.json`：实际开始/结束、用时、命令、源身份及结果判定。
- `ARTIFACT_MANIFEST.json`：本目录除清单自身外所有归档文件的摘要。

探针中的 fixture/run 代码和固定被测模块常量构成可重复的合成输入；没有另外加载市场或模型数据文件。测试的临时 JSON 被限定到本目录的 `tmp/`。运行命令使用 Python `-I -S -B`，不依赖用户 Python path、site 包或字节码写入。

原探针即使存在不符项也可能 exit 0，因此本轮没有仅依据退出码判断通过。独立执行器同时要求原 95 项身份一致、全部 `matched_expectation=true`、源文件未变化。

## 原始执行命令与归档后复现

原始命令（绝对路径保持运行时身份，不应为了搬动归档而改写旧计划/回执）：

```text
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python -I -S -B /home/agent/wsp-regression-review-62a9787-v1/inputs/independent_prospective_review.py --source /home/agent/wsp-regression-review-62a9787-v1/inputs/prospective.py --output /home/agent/wsp-regression-review-62a9787-v1/outputs/full95.current.results.json
```

归档到其他位置后，在归档根目录使用新的输出位置即可原样重放探针：

```bash
python -I -S -B inputs/independent_prospective_review.py --source inputs/prospective.py --output replay/full95.current.results.json
```

这条便携命令仍运行同一个探针和 subject，不使用作者模型或旧结果作输入。需要隔离临时夹具时，预先建立独立临时目录并将该次进程的 TMPDIR 指向它。新输出会记录实际源码和探针 SHA；须另检查 `case_count=95`、`matched_expectations=95` 及每项结果，不能只看 exit 0。

`execute_plan.py` 保留本轮原始绝对路径，并拒绝覆盖已经存在的执行结果。再次验证应使用新输出目录和新执行身份，不能覆盖本轮或上游回执。

## 证据边界

本轮关闭的是“最终修复后原 95 项控制是否全部回归”的具体缺口。95/95 不证明任意输入都正确，不认证调用方时间或摘要，不证明样本独立，不运行 checkpoint，不产生行情收益，不改变晋级权限，也不建立 BP 替代优势。

主线、已发布研究文件和上游文档/证据未修改。已有 HCSN 两组独立 Fraction 检查保持原件，原路径为 `/home/agent/hepta-r2-readonly-review-62a9787/READ_ONLY_REVIEW.json`；它们是另一组检查，不计入本文件的 95 项。
