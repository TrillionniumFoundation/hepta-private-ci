# portable_runner 独立审查补充

日期：2027-01-02，美东时间。本文是新增的单独补充，未修改原 `SAVED_LOSS_INDEPENDENT_REVIEW_ZH.md`、被审科学源码或两个已完成的冻结请求。

## 结论

**新增 portable_runner 已通过本轮要求的实际 import 身份、历史输入关联、失败退出和一次性启动检查。** 12 项独立 fixture 测试全部通过，unittest 耗时 4.926 秒，外层含 Python 启动与收集的墙钟约 5.220 秒。

可移植性的精确范围是：**代码 checkout 搬到新目录后，可从该目录实际导入的 core 和指定的 frozen scale 创建新的请求。已经 prepare 的请求仍绑定原始绝对路径，不能直接解释为可任意搬移的自包含执行包。** 该边界已经通过 fixture 实测，并告知实现者。

测试只使用独立临时目录中的四 token、一个 component、两条观测。没有重新执行 50k 实验，没有访问远端，没有改动原候选、原数据或已冻结请求。所有 fixture 创建于本审查目录下，测试结束后清理自己的临时文件。

## 被审版本

| 文件 | SHA-256 |
|---|---|
| portable_runner.py | `0f7f9e0a36caf83a239117aa06207fb4fcafd66ec09bc9747c978ce2fc5fcf92` |
| test_portable_review.py | `e063d0b9713653b33246a3a6e0449cf0612528bc1f4fd32b3cdd95211ff83651` |
| 原 runner.py，保持不变 | `b53af3c09110d89a147b5a4d83e34699005d9657715bbee189c8b66cbc04ac18` |
| 原独立审查报告，保持不变 | `061c235f448299dd625b4808498b33e7e03a8fe9c79a56da81bcc04cc8ac50f6` |

完整执行观察见 `portable_test_receipt.json`、`portable_tests_stdout.log`、`portable_tests_stderr.log`。`portable_baseline_manifest.json` 记录了开展此次审查前的原报告、五个原 package 文件和两次原请求的 protocol/result 身份。

## 核查与测试结果

| 检查 | 结果与依据 |
|---|---|
| 实际 import 目录 | `configure()` 从实际已导入模块的 `__file__` 推导 CORE；孤立 checkout 中返回的路径与实际文件逐项一致，未沿用旧绝对 CORE 常量。 |
| 模块同源 | `imported_core()` 要求五个 core 模块来自同一 core 目录及对应 `.py` 文件，拒绝不一致 origin。 |
| 实际源码 = 冻结源码 | `verify_imported_core()` 同时比对实际导入路径上的源码与 request 的 execution_source 快照。改动任一份 arithmetic.py 后都在启动标记创建前拒绝。 |
| wrapper 自身冻结 | 新 prepare 将 portable_runner.py 加入 PACKAGE_FILES；execute 校验实际 wrapper、冻结 snapshot 与 ready 记录的摘要。 |
| 历史 manifest/result | `verify_historical_bundle()` 核对 result 中的 frozen_manifest 身份、frozen_files 完整列表、manifest 的各个文件及唯一 candidate artifact。 |
| 历史输入篡改 | 独立修改 samples、candidate 或 manifest 后，新 prepare 全部返回非零；没有产生可执行 ready 请求。 |
| prepare 前后检查 | 新 prepare 前后都重查历史 bundle，并核对复制到新请求的输入与 candidate 身份。ready 将 protocol 与历史检查回执绑定。 |
| 失败退出 | 小 fixture 触发未修改旧 runner 的实际 `frozen model shape` Refusal，生成 `budget_or_validity_refusal` 后 wrapper 返回非零。 |
| 完成状态映射 | 仅 production_saved_not_yet_verified 与 certified_saved_loss_decrease 对应零退出；increase、zero、inconclusive、budget refusal、unexpected failure、identity failure 均为非零。 |
| O_EXCL 单次开始 | 六个并发进程向同一新请求创建开始标记，恰好一个成功，其余五个为 FileExistsError。 |
| 失败后不重启 | 上述真实 fixture 失败后开始标记保留；再 execute 被拒绝，原结果和标记的字节哈希不变。 |
| 搬移后创建新请求 | 整个代码 checkout 在 prepare 之前搬到另一目录，inspect/prepare 成功，协议记录的是新目录的实际 import 路径。 |
| 显式数据路径 | `--scale-dir` 指向独立的 frozen scale 目录时，prepare 成功。 |

12 个测试方法将表中相关检查合并执行。测试源码自行复制了冻结科学模块到隔离 checkout；所有变异只发生在这些 fixture 副本内。

## 可移植性限制的实测

当一个请求已经 prepare，然后把包含代码和请求的整个目录改名，`verify_imported_core` 仍可验证新位置的同内容模块，但旧 runner 的 `check_frozen` 会访问 protocol 中的绝对 `sources[*].original` 和 `original_input_locations[*].path`。原目录不存在时，执行返回非零，并且尚未创建 `portable_started.json`。

这是保守拒绝，不是静默换源；当前 wrapper 顶层描述也限定为“new requests”。因此当前可以宣称“可从新 checkout 创建来源绑定的新请求”，不能宣称“已冻结请求可离开原来源路径直接重放”。若需要后一功能，应设计新的搬移/再冻结合同，以内容身份关联旧证据并记录新来源，不修改原已完成协议。

## 对前一轮发现的影响

对于使用 portable_runner 新建并执行的请求，前一轮报告中的三项接口缺口已获得直接实现和测试证据：历史 manifest/result 关联、非成功状态非零退出、O_EXCL 开始标记。

这些新保障不追溯改变旧 runner 或旧两次请求的执行历史。原 16 项数学/预算测试、实际 saved-loss 证书和 2,620,553 次两请求总成本保持原结论；新 wrapper 没有把生产与验证合并成单一端到端 2m 预算，也没有改变严格损失下降与全局 ε 门的关系。

`O_EXCL` 在本机文件系统提供了实测的一次开始边界。该标记不是分布式共识或跨文件系统事务承诺。当前任务只要求本地同一请求目录避免重复执行，测试覆盖了这个范围。

## 建议采用方式

新流程应从 `portable_runner` 的 prepare/execute 入口进入，并依然消费结构化 result.status。保留原冻结请求，原 runner 不作原地修改。发布说明应同时给出上述两类可移植性的区别，避免把目录搬移支持写得比实际合同更宽。

本次审查没有留下必要的数值或一次性执行阻断。后续是否支持已冻结请求迁移，由新的任务合同决定。
