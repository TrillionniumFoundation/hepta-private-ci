# 原生 Hepta 多模态干细胞投影与三库复测

**已运行原始 Rust 投影。** 采用 [4c8fa72 的 hepta-neuron](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4c8fa723be90f21e03e30f4b4538df6048e3f9b4/codex-rs/hepta-neuron) 与同提交 hepta-types、hepta-infer-core。离线构建目录保留这三个包的源码、包清单、测试和所需样例，共 234 个 Git 对象、5,177,499 字节。逐一以 Git 身份和长度核验。隔离顶层 workspace 并固定依赖版本，未编译主仓其他 crate，未更改原始库或启动 Agentd。

## 从手填权到原生接口

[入口](av_rust.py) 复跑[二值反馈任务](AV_ORGAN_ZH.md)。252 个场景来自 18 个子体。每个场景取 0.1B 载体实际恢复的帧，把七行 HIA 读出的列地址编成三组 7×7 Q24 置换矩阵。每组读取一个音高事件。另两组投影保留视觉高亮和坐标，以及受控指令编出的指针序列。此处图像和语言输入均为已解析字段。

[Rust 示例](av_native.rs) 构造真实 ModalityProjectorV1 和 MultimodalStemProjectionV1。先对比原始库的特征、缺失掩码、代次、来源、清单与输出摘要，再从 Rust 返回的数值解出图标和坐标。独立 HIA 读出作为一致性检查。实际点击调用仍由本应用的 Qt 层执行。没有实际用户输入、外部工具执行或授权提升。

| 检查 | 结果 |
|---|---:|
| 七种非空模态子集与独立 Python 逐项相同 | 1,764 / 1,764 |
| 改变输入排列仍保持摘要 | 1,764 / 1,764 |
| 上游投影保留缺失标记，动作层暂停 | 1,512 / 1,512 |
| 错误来源、清单、代次和全部缺失，原生层拒绝 | 5,544 / 5,544 |
| 使用原生库数值生成动作的任务 | 252 / 252 |
| 逐项匹配的 Qt 点击 | 672 |

[完整结果](results/av_rust.json) 中的 252 个场景是原任务重跑，不累计为新样本。七种非空子集包括三模态齐全与 6 种不完整输入。全部缺失另算。来源摘要核对可以发现不一致，本身不能授予权限。

## 原库验证

[测试回执](results/native_suite.json) 记录 596 项默认通过、0 项失败。另行指定默认忽略的单写者磁盘历史试验，通过第 597 项。三个检查点为 32、256、1,024 个请求，最后保持 1,024 个请求，记录占用 241,641 字节。测试覆盖本地文件系统和单写者排他，当前记录指出没有并发写入和压缩实现。测量为有并发负载的机器上的一次观测，不能作为延迟承诺。原生库通过测试也不能替代真实生产主体、接收凭据、持续塑性和跨版本恢复验证。

## 复算

用固定提交中的 codex-rs 目录，或与[身份表](native_objects.json)完全对应的目录。需要 Linux x86-64、AVX2/FMA、Rust 1.95、[锁定依赖](native/Cargo.lock)的离线缓存、GCC/OpenMP、NumPy、PyQt5，以及 [hia_q38.py](hia_q38.py) 指定的 HEPTA_Q38_ELF。构建程序在全新工作目录使用[三包清单](native/Cargo.toml)，核对并展开[固定 CPU 角色包](results/role_time_exact.zip)。输出目录必须尚不存在。首次复核脚本仅在隔离目录运行。

~~~sh
python -I -B native_replay.py /path/to/codex-rs /tmp/hepta-native-validation --tests
~~~

去掉 --tests 可仅检查、构建并核对投影任务。重跑收据要求所有动作与结果完全一致。原生输出 SHA-256 覆盖固定版本的 JSON 序列化。其他编译环境如改变输出，须先单独比较数值与摘要。
