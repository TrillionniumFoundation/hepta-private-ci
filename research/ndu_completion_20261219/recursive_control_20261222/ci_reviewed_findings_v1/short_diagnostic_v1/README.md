# Codespell 单次短诊断：完整原件与限定结论

## 状态

原正式资格保持失败：18/18 tests 通过，含三个真正调用 Codespell 2.4.3 的 fixture；唯一全仓扫描达到原 900 秒限额后失败。原失败包 d226ecad7062a5770adb82bc4d01d6bd26195977（2,518,403 B / aa08db3b930fc3b16631faf8909967a654f6044a17b1e9509718f0bf2bc953f6）保持不可变。

本次只新起一个诊断 worker，没有重跑 18 tests、没有另一个正式全仓资格、没有新 clone、没有源码修改、没有 CI rerun/dispatch 或 refs 更新。诊断 H0 不等于 Codespell PASS。

## 固定来源和执行

先封诊断源码包 b1b6dc9a26b07c2601e8150a93057cd75a177f67：24,341 B / e5c1dda8eebbfb0f49c490bff21b10d8760137c0ca474ca7584c24a57fd7a178。其四成员为 SOURCE.py、CHILD.py、CONTRACT_ZH.md、完整 REQUEST.json。

真实 H 为 desktop / 1a2baafba69-49c7-34a1，request digest 364acdcdcd9bf16d91d3e4363b4937e503b080f5f47fd756eb34af01e3a96ff9，idempotency key ndu-codespell-review-8828-desktop-scan-diagnostic-v1。外层 90 秒、CPU quota 100%、2 GiB、nice 15。

同一私有 checkout / venv；实际 Git HEAD 仍 a09f6a410113eea200c5d4651d1c61d8dc7e0fea，23 个源码覆盖等效已发布 47eb21856141407325ff2097c3b71cb140cfe87e，再加五个 CI 候选。更新后的其他 branch 不属于本次范围。

native CLI argv 逐项来自已固定 qualification_v1/native/result.json，最后路径仍 "."，ignore-words/config/原 skip 列表不变。通过原 console script 的 runpy 路径增加被动 I/O audit、5 秒 faulthandler 和无缓冲输出，不改变 Codespell 参数或返回值、不增加 skip。

原主模块 51,447 B / c7d51df2fad3ea830080abb9d9bd258a24c4375b5913a948db5fe816e1409821。诊断前后均核主模块、28 个覆盖文件、56 个例外文件、两个配置及原规定缺席配置。28 文件前后清单完整保存且全等；其余验证是冻结 inputs() 正常完成，不冒称另有逐件输出清单。

## 真实终态

H succeeded / exit 0 / output_complete / output_durable；外层 stdout 405 B、stderr 0 B，双流完整。H0 表示诊断协议完成。

worker 在 35 秒门到达后被本协议向其独有进程组发送 SIGTERM，handler 保存状态并退出 124。cutoff_triggered=true，native_attempts=1，native_invocations=1，elapsed_seconds=39.92058744801034（包含终止和保存收尾）。无 kill_required 记录，未记录升级 SIGKILL。

worker STDOUT.txt / STDERR.txt 均为空。没有完整扫描结果，qualification_passed=false。

## 栈的实际位置

STACKS.txt 为 8,073 B / c3b954207054661335bf8a62917bb942509aa2e519ba8d85a27eecf185365c06：七个周期 Timeout 标题和一个显式终止栈。前六个周期在扫描中，末周期在终止保存中。

| 顺序 | 顶层位置 | 已读官方源语义 |
| --- | --- | --- |
| 1 | _codespell.py:292 open_with_internal | 打开文本文件 |
| 2 | _codespell.py:328 get_lines | f.readlines() |
| 3 | _codespell.py:292 open_with_internal | 打开文本文件 |
| 4 | _codespell.py:328 get_lines | f.readlines() |
| 5 | _codespell.py:805 is_text_file | 读前 1024 B 检查 NUL |
| 6 | CHILD.py:33 audit | 每 128 条记录的诊断 fsync |
| 终止 | CHILD.py:32 audit / os.walk | audit 写入中，末路径 docs/data |
| 末周期 | CHILD.py:13 summary | 终止后状态 fsync |

可据此说短窗主要观察到文件打开、文本读取、类型判断和遍历，也观察到诊断日志本身的成本。没有采样显示逐词正则持续挂住；没有证明原 900 秒进程停在相同位置。

## I/O 原记录

IO.jsonl 完整 74,733 B / 26e701f1e8f19845978a171076690970eaba3ec4976176ea9c0aa187152766f7。两次 binary_read 各不超过 64 KiB，同 expected_version；offset、单块 SHA、EOF、总字节和整 SHA 全核。

实际 442 完整行：库 open 7，checkout open 386，checkout scandir 49。checkout 不同 open 路径 193 个，其中 192 个取得 stat；setup.cfg 按原设计缺席。唯一文件 stat 大小之和 2,829,951 B，这是文件大小，不是读字节计数。

每个 5 秒段都有新事件；末条为 elapsed_seconds 34.857804637998925 的 docs/data scandir。相邻已记录事件最长间隔约 1.108 秒，含程序、调度及观察工作，不能直接当成 I/O 延迟。

已见 checkout 最大文件 docs/modules/MODULE_DOCS.json 为 111,932 B；库词典 data/dictionary.txt 为 1,496,821 B。这只覆盖本短窗所见，不能排除未访问部分的大文件或特殊输入。IO_ANALYSIS.json 是缓存原日志的确定性汇总，没有再调 native CLI。

## 终止快照并非原子计数

OBSERVER.json 的 events=442、logged_events=441、logged_bytes=74,628；原 JSONL 是 442 行 / 74,733 B，差恰为最后一行 105 B。observer_error=null，truncated=false。

冻结代码先 os.write，再增加 logged_*；终止栈也在该行。最后一行已经写入而 Python 后续计数未完成，是该中断位置允许的情况，与实际差异一致。本报告不改摘要、不把它伪称原子快照；完整内容以逐字 JSONL 和 SHA 为准。不为修这个观察计数重跑扫描。

## 因果与性能边界

audit 会额外 lstat、JSON 编码、写日志，并每 128 条 fsync；faulthandler/summary 也有成本。第六次采样正落在诊断 fsync。因此不能把短窗吞吐率外推为原无观察器全仓耗时，也不能据此确诊磁盘性能。

这不是原 900 秒进程的实时栈恢复，只是同输入的一次短诊断。现有材料没有把原超时唯一归因到磁盘、regex、单个大文件、Python 或固定目录。

## 最小处置

当前没有可据此实施的确定 Codespell 源级修复。新增 skip、全目录忽略、改 quiet 过滤、增加原 900 秒帽、改变扫描范围或把超时记成功，均不受本证据支持。

五文件候选的 18 项行为测试仍有效，full-scan 门仍未通过。Root 可将已审候选交给正常后续 PR CI 事件取得真实全仓结果，保持原 gate；本 agent 没有派发该事件，也不要求重放旧 workflow。如继续本地排障，应由 Root 另冻结具体 I/O 或快照运输方案。本次没有额外扫描、换主机扫描或改文件系统布局。

原 source candidate、完整失败证据及短诊断首次结果全部保留。

## Root 独立复核及后续

Root 对原包、22 成员、实际 H 身份、输出清单和 IO 汇总执行 41 项核验，全过；正式全仓资格仍为 false。
Root 检查器最初将请求省略的 cwd 与 H 规范化后的 null 当成不一致，已保留该检查结果并修正可选字段比较；没有改候选或追加扫描。
五个已审 CI 文件已经推到 PR 8828 的 ae965579f5998c2a8ca4fdea5cfbffa393da6b1b；正常远端检查已排队，尚无通过结论。
