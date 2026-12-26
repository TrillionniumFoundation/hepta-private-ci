# SequenceFeatureCacheV3 的独立补丁和三库回归

[未改库诊断](RUST_FOUR.md) · [补丁](sequence_empty.patch) · [生成投影](rust_just.py) · [驱动](rust_just_worker.py) · [回执检查](rust_just_verify.py) · [归档目录](rust_just_check.json) · [测试](test_rust_just.py)

在同一份临时三库投影上补充 is_empty，并在既有缓存测试的创建、插入、按代撤销三个位置加入断言。两台 Linux 端各两次完成 509 项、零跳过，格式和工作区库目标的严格 Clippy 都通过。原本缺少的 is_empty 属于库接口规范问题，不能把修正它算为训练质量进步。本提交仅在研究目录保存补丁和证据。产品工作区与主线源码未改动。

## 证据边界

取[固定三库](RUST.md)原公开源和[编排脚本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/113d455d8a9c2365f1a107788b589d474d428015)。工作区成员与依赖锁沿用此前投影，库内代码除一个文件外不变。脚本验证原文件 Git 对象 685d53563195dcee0db482c67fbc1c15c4ffc6b2，先做 git apply --check，再应用补丁，核对对象 d3df036cf5a1d0dbf7d86bd1a8c6f695c260736f。格式检查后复核所有输入文件。将配置投影到这三个包时，仅移除 10 条以另外七个包为正向前置条件的过滤规则。每次用一个测试线程并显式包含原来默认忽略的测试。

| 运行 | 调用方式 | 每次默认时限 | 含构建的测试时间 | 最慢项 | 逐项回执 |
|---|---|---:|---:|---:|---|
| 0 端 | 直接用仓库 run-nextest.py 和 format.py | 60 秒 | 23.894 秒 | 1.865 秒 | [509 条](rust_just_fast.json) |
| 1 端 | just test 和 just fmt | 360 秒 | 133.532 秒 | 34.991 秒 | [509 条](rust_just_extended.json) |

两份报告的 509 个名称集合完全相同。JUnit 明细与测试日志的条数相等。1 端最慢项核对待处理收据占用的预算与释放，次慢项核对单写入者历史与恢复曲线，耗时 30.455 秒。在延时设置下观测到它们各自小于 60 秒，不能替代原时限的同机通过证据。[最初两次三库回执](rust_just_suite.json)已通过，但在固定路径未找到 JUnit 文件。先前的 errors 用全日志子串检索，包含 abort 的测试名也会命中。现在只识别实际状态行，在临时工作目录范围内查找 JUnit，再以两份带逐项明细的独立重跑作准。

## 保留原失败

* [首试](rust_just_first.json)使用原始全仓 nextest 配置。缺少无关包时配置解析错误，退出 96。
* [第二次](rust_just_scoped.json)使用投影配置，测试总时限 140 秒耗尽。
* [核心库重试](rust_just_result.json)与[明确单线程](rust_just_serial.json)均为 116 项中通过 114 项，退出 100。单线程回执明确两项超时。早期日志不支持把这两项确认为后来最慢的两项。
* 两次独立的核心库启动请求以及 1 端恢复默认时限的三库启动请求尚无可核对的完成回执。查询任务清单时超过了设备接口返回限额。通信超时既不作为执行成功也不作为断言失败。上述所有结果仍只是三库投影，不能代表完整工作区、生产部署或外部验证人。

### 复现

RBASE 为上面固定三库版本的 codex-rs 目录。RTOOLS 为编排脚本固定版本的仓库根。需要 Rust 1.96.0、原锁依赖的本地缓存、nextest、Clippy、格式工具和 Git。源文件及依赖校验失败时不继续。生成的驱动只在新临时目录离线执行，时间随机器变化。两次构造的最终两份驱动各自逐字节相同。归档检查针对已固定的回执。

~~~sh
python3 -m unittest test_rust_just
python3 rust_just_verify.py | cmp - rust_just_check.json
python3 rust_just.py "$RBASE" "$RTOOLS" short.py scoped suite
python3 rust_just.py "$RBASE" "$RTOOLS" long.py long suite
python3 -B short.py > new_short.json
python3 -B long.py > new_long.json
~~~
