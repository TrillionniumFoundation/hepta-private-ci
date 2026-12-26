# ARM Mac 与三个 x86-64 Linux 端的复核

[前三个端](RUST.md) · [Mac 训练回执](rust_mac.json) · [库测试](rust_mac_suite.json) · [结果](rust_four.json) · [核对](rust_four.py) · [依赖准备](rust_offline.py) · [驱动附加](rust_attach.py) · [测试](test_rust_offline.py)

**四个端全部重算通过。** ARM Mac 从同一份 358,270 字节公开数值输入重新计算，20 组训练统计、120 个 Q24 头、两头的 860,160 个原始分数与所选 430,080 个分数和分支判定的摘要逐项相同。Rust 示例的离线构建、执行、格式和自身严格 Clippy 全部成功。四个端仍属同一控制方，不足以证明独立验证者、独立数据来源或有用性。

### 补齐缺包时的边界

先前的两次 Mac 测试均停在解析 libc。第一次临时依赖准备把原工作区无关的 Git 来源也当作投影依赖，拒绝继续。修正后只从原锁文件取 crates.io 发布项做包含检查，缩减后的 24 个依赖中任何其他来源仍拒绝。第一次明确查出还缺 5 个包。将其他执行端已有的 6 个公开发布包复制到独立临时目录，每个包逐字节匹配原校验值。没有更换版本，没有改变系统 Cargo 包配置。每次在新目录创建完整的离线依赖源，依赖清单和各文件校验由构建程序读取。[最终清单](rust_four.json)保留了外补版本和摘要。没有提交第三方源码包和机器路径。

Mac 另一次对三个库运行 115 + 301 + 90 = 506 个默认测试，全部通过，显式调用的原有忽略项也通过。Linux 多出的两项在同一源版本的 [journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e/codex-rs/hepta-neuron/src/journal_tests.rs) 第 398 与 421 行受 Linux 条件编译控制。Mac 库格式通过，严格 Clippy 同样报告 SequenceFeatureCacheV3 缺少 is_empty。原始运行失败记录保留在[第一轮](rust_first.json)与[第二轮](rust_second.json)。

### 重做

在上述三个 Linux 端所用的同一投影上，先按 [原方法](RUST.md) 生成 replay.py。设 PUBLIC_CRATES 为仅存放所需公开 .crate 包的临时目录。脚本优先检查此目录，再检查本机标准 crates.io 缓存。若来源不同，staged 可能不同，比较数值时使用 rust_compare.verify_worker。核验已归档回执时 rust_four.py 另要求与本次额外来源清单完全一致。

~~~sh
python3 rust_attach.py replay.py "$PUBLIC_CRATES" isolated_replay.py
python3 -B isolated_replay.py > local_isolated.json
python3 -c 'import json, rust_compare as r; print(r.verify_worker(json.load(open("local_isolated.json")), json.load(open("rust_expected.json"))["expected"]))'
python3 -m unittest test_rust_offline
python3 rust_four.py | cmp - rust_four.json
~~~
