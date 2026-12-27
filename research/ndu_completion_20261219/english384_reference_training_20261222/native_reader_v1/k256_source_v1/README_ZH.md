# K256 原生 Sequence Reader 源码后继

本包把已接受的 K256 Python 参数和固定 88 条公开输入接到既有 Rust HEAD loader 与 Sequence Reader kernel。两个扩展模块分别为 343、417 行；父 provider 的原 8 行注册保持原字。原 additive 入口与 ignored test 仍保留，K256 使用另名入口和测试。原 13 项、Cell scalar 路由、Cargo、原 loader 与 kernel 不变。本包没有编译、Rust H 或 Cell 执行。

## 原始结果与固定输入

Root 在普通提交 cf8f36692f44b95b373c1b744987e1a3dbdb1f18 接受同次 Python 的 32 个输出、8 typed exports、88 readouts。Root 报告 1006 项检查通过，88 条全部匹配、最小 margin 3890 Q24 ticks、clip 0，fit/encoder/oracle 均 0。0.393127 秒仅为该固定验收的实际用时，不作性能比较。

本作者只读取得原 24 个 MASTER/HEAD/EXPORT 与 OUTPUT_MANIFEST，25 件共 332640 B；逐件 whole SHA、大小、版本已保留，24 件精确接原 MF。原字封在 023f70a41812d8ac173a0dcbf9a9804548885259。两批文件读取并非原子目录快照；不据此重述 Root 全 32 件验收已经由本作者重复完成。

FIXED88_K256.json 普通发布 993d4125ac9d6a07903980597e603ff946c31649，552838 B，SHA256 0a957ce9220a4b69a9a98fb6f4e37505fe4c25d1389a043753ea0d63737646ba。本作者完整读取并核 Git ID/大小/SHA，191 个 JSON object 的重复键检查通过。8 HEAD 合计 49380 B，各 pin 与原输出 MF 及已读原字相等。scope、identity7、88 个唯一完整 800-word+legal4 输入、4 个 control C 边界均接合 Rust struct。

expected.interaction_q24 来自同次实际 row.cross.correction_q24，只作断言。Control 与各 expected 值的实际来源由 Root 已发布 fixture 绑定；本次静态接合不重新执行 Python 算术。Root review 与 fixture manifest 的完整 pin 列在 ACTUAL_INPUTS；本作者未另取这两文件全文。固定 scope 到期时间仍需在真实 Rust 准入和每行使用时检查，过期即失败，不自动延长。

## 固定算序和边界

令 Q=2^24，取 action1 已返回的两侧 projection l、r：

    J = -RNE(7 * (l + 8192) * (r + 8192) / 131072)

RNE 是有符号 nearest/ties-to-even，仅一次，之后取负。它为奇函数。原 kernel projection 在 [-8Q,8Q]，因此 offset 绝对值不超过 134225920，乘 7 后 numerator 绝对值不超过 126116183198924800 < 2^57，最大 |J| 恰为 962190118400。乘法使用 i128，通过域门后转 i64；结果中的 numerator 用十进制字符串，避免消费方经 double 丢失整数精度。

每槽先按原逻辑得到 b=left+right+RNE((bias*Q+Σcontrol*word)/Q)，保留原 |b|≤53Q/8 准入。之后仅 slot1 加 J、slot2 减 J；slots0/3 不变。融合值独立要求绝对值≤962469039616<2^40。该保守界取全 kernel 的 16Q、原 control/bias 的 5Q/8 和最大 |J|；旧 53Q/8 门不用于融合后值。最后仍按原 ±Q/16 clip、Q32=(clipped<<8)*64、合法动作唯一最大否则 slot3 的顺序。

原 C 仍约束基础 8 HEAD/control/bias；新的跨侧项扩展了模型表达式，不能因基础参数在原 C 内就把整体重命名为纯加性 affine。选择分数也不声称已校准为 NDU value。

## 工作和失败记录

新 test 实际调用 LoadedSequenceHeadV1 加载 8 次，原 evaluate_sequence_heads_v3 调用 176 次、返回 704 个 heads，再逐行比较 8 projections、J、4 Q32 scores、ties 与 selected。expected、audit ID 和目标 slot 不进入核心请求。source identity 只由完整公开 800 words 和 legal4 构造，fixture 断言摘要另行保留。

完整路径控制乘项 11264、control RNE 352、score words 352。K256 增加 88 个 J、176 次 offset 加、176 次乘法、88 次 J-RNE、176 次槽加减；每次 readout 只算一次 J。调用方拥有 progress，失败保留成功 side batches、交互 numerator/RNE/J 与各槽前缀；失败不标 complete，不授予使用权。

固定 fixture/HEAD 首末全文读取合计 1204436 B，原 loader 成功接受读取另计 49380 B，总 1253816 B。fixture cap 2 MiB，每 HEAD cap 64 KiB，序列化结果 JSON cap 262144 B。JSON cap 不含 marker、换行及 libtest 输出；既有 Owner 必须完整保存全部两流，不默把 JSON cap 当 stdout cap。cap fallback、输入首末改变、精确 test 没有运行或只有 exit0 均不足接受。

这些为算法逻辑操作与文件读取合同，不是 CPU 周期、能量、价格或实测服务时钟。新增算术的物理预算与 nominal fee/duration 仍待独立认定。numeric authority 保持 DENY_ALL，Cell dispatch 与 NDU effect grants 均为 0。

## 应用和单次测试

SOURCE_OVERLAY 主路径要求在新隔离源副本核 additive-parent 的三个文件，然后只替换两个模块。若 Root 明确选择原 checked worker-host tree，包中另列原 provider 前件与已有 8 行注册，并要求两模块路径原本不存在；这不是新增 K256 注册。不能静默覆盖不匹配源。

PARENT_DELTA 相对 additive 两模块为 18 hunks、+159/−24，正反逐字重构相等。现有 build pipeline 须重新冻结完整实际树；本三文件 overlay 不推算 workspace 总数。

唯一 K256 test 名称：

    sequence_reader_provider_v1::critic_native_tests::accepted_k256_eight_heads_and_88_keys_match_original_reader

INVOCATION.template 等待 Root 绑定已接受的 retained ELF、cwd、fixture 和 HEAD 目录；参数为该名称及 --ignored --exact --nocapture --test-threads=1。模板不派发，不重跑旧 13 或 additive test，不另建进程壳。Root 将来须接受原 Owner/H 完整终态、两流与实际 numeric record；source publication/build/native H/Cell/fee/clock 后件当前保持 null。
