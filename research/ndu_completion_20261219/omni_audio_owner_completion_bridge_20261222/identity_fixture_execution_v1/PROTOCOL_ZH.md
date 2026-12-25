# full_common.identity 四例有界入口

## 本次可执行范围

候选调用既有 full_common.identity，以真实私有临时文件核验四个已冻结案例。入口由实际 Python10 的 run_owner_fields.py 作 6 hunk、25 增/53 删的薄差分；read_pin、close、put、module_origins 及原输出回读结构复用。没有另建 process Owner。候选仍未执行，原 Python10 的实际 10/10 不计为本四例通过。

新根：/home/qian-qi/.cache/ndu-audio-full-common-identity-fixture-282018167c22-v1
source_v1 只须物化 MATERIALIZATION_MAP 的 4 件：入口、full_common.py、test_identity_read_bound.py、原修订清单的逐字副本 IDENTITY_REVISION_MANIFEST.json。这个原清单仅作为固定来源数据，不声称其全部 7 件都在运行目录；不调用其中 runtime/SOURCE_FREEZE 的模型准入。入口只加载前两业务 Python 模块。

使用固定 /usr/bin/python3.14（7477160 B，52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41），完整请求保留 -I -S -B。启动参数绑定入口自身 13871 B / 2dce8017df669dae8c0eeed1a474c342cfffda6f450bd7ab5076e4936086c377。源码首末核正文 SHA、长度和同次 dev/ino/mode/uid/gid/nlink/size/mtime/ctime，解释器也完整读两遍。Python 库只记录已加载文件路径且拒绝 site/dist-packages；这不是整个 stdlib/native 字节清单资格。

## 四个固定案例

1. test_identity_unchanged_file_at_cap：真实 64 B 文件、cap=64，摘要相同且返回 64 B。
2. test_identity_growth_after_stat_never_returns_over_cap：在初次 stat 后、实际 rb open 前真实追加 1 B 并 fsync；identity 只返回原 64 B，原末次身份门报 file_changed_during_identity。旧实现会先返回 65 B，因而此例区分旧缺口。
3. test_identity_empty_file_zero_cap：真实空文件、cap=0，返回 0 B。
4. test_identity_oversize_rejects_before_payload_open：真实 65 B 文件、cap=64，bounded_file_identity 且没有正文 open/read。

完整类名固定为 test_identity_read_bound.IdentityReadBoundCases，四个 method 的精确顺序在 CASE_PLAN。Path.open 的局部观察包装始终委托真实文件，增长只追加实际字节；finally 恢复 Path.open。临时文件仍由原 unittest/TemporaryDirectory 路线创建和收尾，父目录固定 fixture_files_v1、0700。既有源码不被覆盖。

## 费用、保存与终态

- 保留 work 20 s、final 27 s、外层 H 30 s；512 MiB、CPU100。没有网络、模型/AD、decoder、Rust 编译或额外子进程。
- 原源码读帽保持 64 read calls / 20 MiB。正常路径共 10 次文件尝试、34 次 read、15007078 B 返回，包括 4 runtime 文件与解释器的完整首末读取；这是源码 ledger，不冒称所有解释器内部 I/O。
- 正常四例总共写 194 B fixture payload；identity 返回 128 B，增长例另完整核其 65 B 原件，所以显式 fixture payload 读 193 B。临时文件/目录元数据和 stdlib 自有 I/O 不伪装成已逐 syscall 计费。上述 payload 界仅描述固定正常案例，测试失败仍记录实际错误。
- 原测试文本 cap 65536 B、RESULT cap 65536 B、OUTPUT_MANIFEST cap 8192 B；失败收尾附加 FINALIZATION_FAILED cap 65536 B，最高四件 204800 B。输出用 xb、flush/fsync、完整原字节回读及末次 pin/inventory；正常恰 TEST_OUTPUT.txt、RESULT.json、OUTPUT_MANIFEST.json。
- 每项先记 not_run，再 started；失败保首错、failfast，未开始项不报通过。普通源读/导入/断言/时间错误均产生 nonzero；started 未完成记 incomplete。收尾错误保留原三件及附加失败原件，H 非零，不把已有 RESULT.passed=true 当最终 H 通过。
- RESULT 保存全部源首末身份、每次读观察、部分费用、清理错误和完整四例状态；TEST_OUTPUT 保存原 unittest 输出。create-only 根/输出已存在时，先前原件不覆盖；创建前失败可能没有新 RESULT，真实 H 失败仍由 Root 保留。

## 证据边界

full_common.environment/verify、真实音频模型/权重、Python owner 生命周期和 Rust audio23 均不由这四例运行。原 SOURCE_FREEZE 的身份修订、模型 runtime 和联合 v6 仍属各自合同。只有这次真实 H 的整数退出值、完整/持久/终态、双 EOF 及全部原件到齐后才能登记四例 actual；当前所有实际字段为 null。
