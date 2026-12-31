# Pythia V2 真实失败：独立审阅

## 结论

V2 科学执行在 `identity` 阶段失败，准确异常是 `ValueError: lineage_protocol_exact_additions`。模型初始化、权重加载、完整 forward、token positions、候选构造、优化器更新均为 0；没有数组产物。本次没有模型、下载、forward、solver、旧资格或云端重跑，也没有派发 F32 数组审计。

这不是 checkpoint 与 Transformers 不兼容的实验结论：V2 尚未到达模型加载层。正常 Colab 记录明确 failed、云执行停止、COLLECTED、release confirmed。新的 stdlib 只读审阅 **212/212** 项通过，仅代表文件、来源、计数和原因核验通过，不改变原科学失败状态。

## 1. 原件与恢复

临时文件系统丢失后，从原 Library 版本恢复了实际 ZIP：56 成员、345,566 字节，SHA `cbec57a0db8a25d77e4bf1e4bdb33e6b9a44e5b6868ef73d0f150bbcb00d2f7f`。原资格 ZIP 为 76 成员、326,770 字节，SHA `526577800e4d9a84f7afe81bf3f4ccb4ff4f4090df14b39aa1ea76141e5b749a`。恢复仅取回原字节，没有重复执行。

逐项核对了实际 manifest 的 55 个成员、24 项 source payload 加 freeze 构成的 **25 项运行时来源**、来源 ZIP、12 个结果产物、原正常 execute/collect stdout 中的 JSON、另行读取的两份外日志，以及原资格的 33 项来源与结果。source before/source after/恢复后的原字节相等。原归档额外保存的一个 bytecode 缓存仅按字节保留，未导入或执行，不属于 25 项冻结运行来源。

结果 ZIP 为 21,007 字节，SHA `2e3d457c012156ecd0fe9b666e0325ab4d7533fa5da0dc3d0f594035432debe8`。13 个成员是 12 份 JSON/日志及目录清单；产物逻辑总量 17,276 字节，没有 NPZ、NPY 或 checkpoint。这些文件大小不是磁盘总 I/O 或网络总传输量。

## 2. 确定原因

冻结 `greedy_lineage.py` 第 47 行只允许两个扩展：

```python
set(protocol) == set(original) | {
    'execution_lineage', 'model_load_assets_manifest_sha256'
}
```

V2 又加入了 `loader_compatibility`、`prior_failed_source_sha256`、`scientific_thresholds_algorithm_and_caps_changed` 三个顶层字段，没有同步该白名单。实际异常位置、消息和摘要与这个集合不等直接吻合。本审阅只解析 AST、比较 JSON，没有重新执行生产函数复现错误。

原科学字段除允许更新的 source manifest 身份之外，值与类型全部相同。错误是跨文件协议衔接遗漏，不能通过忽略任意字段或改用 `strict=False` 解决。

## 3. 已做工作与范围

| 层次 | 已存事实 |
|---|---|
| 外层环境 | 完成发行 metadata 和三个官方类文件身份检查 |
| 新 checkpoint acquisition | 1 次成功，28,143,920 字节，完整 SHA 匹配 |
| HTTP | 2 次 open、1 次 redirect、28 次 read、27 次 write，无自动 retry/Range |
| 科学入口 | 子进程启动，在 identity 失败，exit 1 |
| config/init/to-F32/safetensors/strict load | 5 类 attempted/completed 共 10 计数全部 0 |
| 科学 checkpoint open | audit hook 为 0；runner 也记录未尝试访问、未读权重 |
| forward/positions/candidate/optimizer | 全部 0 |
| 质量门 | NOT_EVALUATED，无 margin、保护或 greedy 结果 |

科学权重访问为 0 不抹掉此前下载阶段的实际工作。fetch 已下载、写入、重哈希，supervisor 另有最终 checkpoint hash。原科学入口还在 lineage 前导入 `greedy_core`，可因此导入 NumPy；所以不能称整个科学子进程零数值库导入。Python audit event 是已审源码的补充，不是 OS/native 隔离证明。

## 4. 异常与原资格覆盖

本次完整保存 1,830 字节异常 JSON，SHA `7bff7550f08368fcb737d38bc2c5befe610ba0114fc10f638e7521d6ba296ff3`。原消息 32 字节、traceback 1,348 字节，均未截断、摘要匹配。公开仅提供错误、阶段、长度、SHA；含私有绝对路径的 traceback 留在私包。

执行代理另以正常文件 API 各读取一次外日志。stdout 20,807 字节，逐字等于原 OPERATOR；stderr 0 字节。本次空 stderr 不等于丢失原因，因为异常 JSON 已收齐。V1 的 RuntimeError 细节仍未恢复，不能由 V2 补造。

原资格确实是一次 **8/8 组、71/71 断言** 通过，包含 18 次 schema admission、4 次 mock strict 调用、3 次返回完成、3 次异常捕获。但测试 `actual_runner_main_integration` 把 `runner.perform` 换成了 `fake_perform`。它覆盖真实 main 的异常保存与 manifest，跳过了真实 perform 的 lineage。因此保留资格的有限结论，不能把它记为完整准入通过。

此前独立静态审阅也集中在 schema、head 唯一角色和异常保全，漏掉这项跨文件协议冲突。该审阅漏项应随历史保存，不能事后扩大旧资格范围或归因模型。

## 5. 费用和计量边界

原 owned-child wait4 的 user+system CPU、完整 child 墙钟和各自峰值 RSS 如下。墙钟包括正常等待及有界清理，RSS 不能相加当作同时峰值。

| 动作 | CPU 秒 | 墙钟秒 | RSS KiB | 终态 |
|---|---:|---:|---:|---|
| 原 V2 8/71 资格 child | 0.209071 | 0.245273534 | 21,700 | exit 0 |
| V2 新 fetch child | 0.478488 | 0.850585127 | 26,040 | exit 0 |
| V2 science child | 0.235934 | 0.242730893 | 35,956 | exit 1 |

V2 两个实际 child 的已知 CPU 合计 **0.714422 秒**。二者均取得正常终态和完整 wait4 费用，cleanup 完成，kill attempted/sent 为 0。监督进程另报写 receipt 前自身 CPU **0.228850587 秒**、墙钟 **1.321698934 秒**、自身 RSS **111,808 KiB**。该墙钟已包含等待 child 的时间，不能再与 child 墙钟求和称为总耗时。它也是写 receipt 前的前缀，不是完整云计费或控制器成本。

科学 RESULTS 内部 0.109233105 秒是较短计时前缀，不能加到完整 child 墙钟上。原资格监督进程另有前缀 CPU **0.021190047 秒**、墙钟 **0.251995818 秒**；同样不重复累计墙钟。

本次 stdlib 只读检查 CPU **0.061753373 秒**、墙钟 **0.061752347 秒**、RSS **16,420 KiB**，范围截至结果写出之前，排除此前人工读源、Library 恢复、结果写出、远端和控制器成本，不计入模型实验。

V1 历史费用继续单列：fetch child CPU 0.410170 秒、墙钟 0.868307106 秒；science child CPU 14.801436 秒、墙钟 19.399756367 秒。此为前次独立报告（SHA `b7b516666ea8d2d3e83675920da5e9b3c7ab05e51bc20f295b22d0e45d5da033`）的已核记录，本次未重复 V1 审计。V1 已到 strict load，可能部分复制匹配 tensor，详情未知；不能用 V2 零加载回填 V1。

V1/V2 各有一次成功 acquisition，已知完成应用层 body 合计 56,287,840 字节。原 UNKNOWN fetch 的成本仍未知。TLS/header/DNS 总字节、云计费、完整控制器 CPU、丢失的一次 running 状态读取费用均未计量，不能填零。

## 6. 后续修补验收

V3 应冻结新增字段的确切集合、值和 JSON 类型，保留全部原科学字段比较，拒绝未知额外项、缺项和类型替换。Python 的 `False == 0`、`True == 1` 表明普通字典相等不足以表达类型严格相同。

新的限定资格应使用真实冻结 protocol、inputs、assets、preparation、preflight、source manifest，调用真实 lineage，再覆盖真实 perform 从入口到第一次 NumPy/Torch 导入之前的 stdlib 前缀。不能再次以替换 perform 的 stub 作为准入链通过证据。checkpoint 完整 schema、唯一 head 映射与 `strict=True` 均保持；实际严格加载成功前不宣称模型兼容。

本审阅没有运行 V3。原 V1/V2 来源和失败结果不改，原 UNKNOWN fetch 不因另一 acquisition 成功而关闭。

## 7. 交付和剩余证据限制

公开清单包括本报告、只读检查源/协议/freeze/结果、原安全公开 JSON、异常摘要投影、关键 lineage/协议和原 mock 测试源。私包保留实际/资格原 ZIP、provider 账号与任务标识、完整 raw receipts、原 traceback、外日志读取原响应。发布只能逐项采用公开 manifest，不能递归上传私包目录。

一次 transient running 状态原响应在 functions runtime 重置时丢失，原包已明确记录；后续终态及原结果完整，这不允许把丢失读回的成本或内容写成零。环境恢复后的 Library 取回不是原实验重跑。公开说明不暴露完整私有路径或原 traceback。

主要身份：OPERATOR `d1209676853133c389a6bb04171fe9743add41b618e39a4d3d97e0a2f56ec19f`；RESULTS `b43b5112907af2e101f5ef3e3fe8efb6642702b0fff504f578ff30bc1f3bd9bd`；科学协议 `fc21440e1be62172b4473489f54bfcdb728ac46c169c26a801af2c7ffa57cec8`；运行 freeze `698992c1814f6030e610949204fb64d8c8d517f42ffc84dd4037ecade58d7751`。逐成员身份和全部检查见机器结果。
