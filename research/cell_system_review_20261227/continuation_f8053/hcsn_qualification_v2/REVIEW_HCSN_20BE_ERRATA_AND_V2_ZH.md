# HCSN 20be 勘误与 V2 失败记录：独立补审

## 结论

**旧三档 GPU 成功结果保留，但通过范围必须写清；V2 已取得可核对的历史 CPU 原件，不能再只称为代码实现。** 本次没有新增模型、训练、故障注入或单元测试执行。补审固定主线 `20be00585afe3f97c1dcabce32d63e714f314b15`，旧三档资格仍绑定冻结 `9f30703313a5e8f9f50860792524c18e8f3fc642`。八份重点源和原发布 ZIP 身份见 `HCSN_20BE_REVIEW_SOURCE_INDEX.json`。

## 1. 对旧 §5.4 的影响

三档各 18/18 项配置内功能检查通过，CPU/GPU 诊断也各自实际通过。v1 总 passed 没有汇总后者，不能用总标志代替直接检查诊断。实际最大跨设备误差仍为 7.450580596923828e-7、1.0132789611816406e-6、2.384185791015625e-6。

冷加载与回滚是默认初态的新 consumer 重放，不是在途 recurrent-state 会话的跨进程恢复，也没有验证生产 owner/generation fence 或 route cutover。局部锚点保护不等于任意旧任务保持。

v1 异常路径可能不保存已积累 raw；三档成功报告已经保存 raw，不因此失效。微型测试创建临时随机 Linear 再清零，不能被表述为整个测试进程没有产生随机权值，但不改变实际 checkpoint 的解析 CPU 赋值、meta→CPU 装载或零优化步事实。

## 2. V2 静态核对

实读 failure_recording、qualification_helpers、qualify 和 12 项测试方法。V2 提前积累数组，在统一收尾保存 NPZ，异常时保留失败状态与 traceback，JSON 用显式非有限标签；NPZ 压缩失败尝试逐数组 NPY fallback。该保证依赖存储可写及解释器继续执行，不覆盖 SIGKILL、主机丢失、存储不可写或再次中断。

对实际冻结 v1 与 V2 进行 AST 读取比较：19 个 checks 赋值节点、13 个选定数值调用节点保持相同。比较范围是赋值和 execute/frozen_inputs_v1/protected_head_candidate/qualify_small_block/forward_checked 调用，未声称整个控制流完全相同。数值协议、输入、阈值和目标没有因此改变；这是静态核对，不是新运行。

关键内容身份：

| 文件 | V2 SHA-256 |
|---|---|
| qualify.py | b441e4694b039f1a382c34c55cb661222c758b3019b1e3bfd4b8a7188558341b |
| qualification_helpers.py | 83cfe111c758fdbf7020b543b393686bb0786e9d9c3b597028df0f1ea11380d6 |
| failure_recording.py | 389e6c50f0ab58538ee524e025bf7e03554d5db28bfe0cc392ce4419bd644187 |
| test_failure_recording.py | a4519e93b12e63425eea6099b3f949ca4a9fd50798f71ba161438de87ad7f82d |

旧 v1 qualifier SHA-256 仍为 0551583b17a38c0348f281666d39126972b577301c2b0b0df7fd48d326c33075，不能以 V2 新源码追溯替换。

## 3. 从正确主机路径取得的历史原件

说明稿所链 `reporting_v2/integration_result.json` 在固定 Git 返回 404。新增 direct_event_reports.zip（139,788 字节，25 成员）也不包含 V2。限定 Pocket4 目录的 native 文件搜索发现，实际路径是：

`/home/alex/hcsn_direct_c7da57679085/qualification_v2/`

随后只读取回三份 JSON、两个原始 NPZ，以及 13 份实得 source_v2 源码/协议。完成时间为 2026-12-27 13:17:27 America/New_York（18:17:27 UTC）。原件保存在 `HCSN_V2_RETRIEVED_ORIGINALS/`，有逐文件版本、SHA-256、Git blob 和分块传输索引。

| 原件 | 字节数 | SHA-256 |
|---|---:|---|
| integration_result.json | 787 | c50f9b351046b05853a43e0acbe3161b6ed27d69776522e0977e9c2803620b4e |
| smoke_cpu.json | 58,921 | c1b3863b302e189cf26ebce912a1cf7f415ded70a8e018804183d4b6bb2ed2a7 |
| injected_failure.json | 18,776 | f1459a0052316265c18867447a57e6797665595bbc28798349e1a2d3aaac149d |
| smoke_cpu_artifacts/numerical_outputs.npz | 162,532 | a230f8431fd022bfc352b6a305f9f3f82215e69a3ffb5063faf810a1693bbd3a |
| injected_failure_artifacts/numerical_outputs.npz | 15,009 | 11c4bc2d377fe9290f1af9029989ba094e9650a84bd349bc971a4d167c0af24c |

正常报告为 37,212 参数 smoke 的 CPU 执行，18 项功能检查通过，保存 138 个数组。失败报告在已记录的 CPU 前向之后，于 protected_head_candidate 注入 RuntimeError，保存 10 个数组、完整 traceback 和 NaN 标签。两个 NPZ 的实际摘要、成员、NPY 头、dtype、shape 与数据长度匹配；失败的 10 个 NPY 成员与正常报告对应 CPU 成员逐字节相同，输入 payload 与冻结输入摘要相符。

13 份实得源码/协议全部匹配 20be Git blob，两份报告的 11 项 source pins 全部匹配这些文件。远端 source_v2/QUALIFICATION_SOURCE_MANIFEST.json 仍是遗留 v1 清单，本次原样保存以说明差异；没有把它当作 V2 身份。原件的新取回不改变其原执行身份，也不表示旧 Git 已经归档这些证据。

## 4. 尚不能计入的主张

本次没有取得 12 项故障单元测试的原始运行报告或日志；代码中的 12 个方法和说明稿的“通过”不能被独立静态审阅自动升级为新实测。原 durable-process 库存读取超时，没有取得相应进程终态或日志；本次证据限于原报告、实得源码与原始数值的一致性，不是新的硬件执行证明。

V2 的 CPU 正常/异常原件不等于三档 GPU 已用 V2 重跑。失败记录改进也不增加语义、任务效用、NDU、生产 owner、HIA 全骨干或 RSI 证据。

## 5. 建议修订

`ARCHITECTURE_ERRATA_20BE_ZH.md` 提供可直接替换的 §5.4 GPU 段、V2 追加段和 E9/S17/S18 索引。修正错误 reporting_v2 引用时应保留“此前发布路径有误、本次新取回原件”的事实，不覆盖或假装旧提交已包含历史回执。
