# 用冻结 T4 权重在 Rust 进程内重放整台 PenDigits 相位网络

当前模型从原始八点笔迹计算 10 类 logits。24 个神经元的投影、两路价格增益、真实阈值命中和复位、末端与均值读出全部参与计算。一次运行即可重建测试集 3,498 行，不需要 Python 训练进程或预先生成的神经元特征。独立实现的 CPU ATen 后端使用原始 FP32 算子，全部 34,980 个 logits 与同版本 Python/PyTorch CPU 回放逐位相同，全部 3,498 行的分类和事件数相同。线上策略执行权仍需对应所有者的另行接入与验证。

## 模型与计算

| 记录 | 内容 |
|---|---|
| 上游训练 | `../gpu_pen/gpu_result.json`，Tesla T4、PyTorch 2.11.0+cu130，文件 SHA-256 为 `f67c781382b84e8aaed0591099fff1be5e93700d2f2e1779ea2ca183c8611392` |
| 原始图 | `../gpu_pen/experiment.py` 的 `Net("phase")`。原始数据为 UCI Pen-Based Recognition of Handwritten Digits，7,494 训练、3,498 测试，按官方隔离写者划分 |
| 冻结模型 | `phase.bin` 共 10,664 字节，SHA-256 为 `2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74` |
| 二进制 | ASCII 标记 `HCSNPD01` 后跟 2,664 个连续小端 FP32。顺序为均值 2 个、总体标准差 2 个、价格表 1,025×2，随后为 24×2 embedding 权重、24 个 bias、2×24 增益原始值、10×48 分类权重、10 个截距。共 610 个训练参数 |
| 训练集归一化 | X/Y 均值约为 49.975113 和 51.428795，总体标准差约为 33.881889 和 35.169395。模型已包含 FP32 字节 |
| 数值环境 | 标量版使用 Rust 1.96。ATen 版使用同一 Rust 接口，固定 C++17 计算图，CPU libtorch 2.6.0+cpu、MKL、单线程，512 笔一批，最后一批 426 笔。测试机为 x86-64 |

每一步先将二维归一化坐标线性投影到 24 维，再对 sigmoid 结果线性插值同一份归一化股权与有限期信用损失价格表。设神经元驱动为 $d=0.15+1.7\sigma(g_L L-g_E E)$，两种增益由各自的 softplus 参数给出。一步持续 0.2，未复位的末端电压为 $u=d+(v-d)e^{-0.2}$。若 $u\geq0.5$，命中后剩余时间为 $r=0.2-\log[(d-v)/(d-0.5)]$，末端电压更新为 $-d\operatorname{expm1}(-r)$，滤波事件通道增加 $e^{-r}$。因 $d\leq1.85$，从零再次命中至少需要 $\log(1.85/1.35)>0.2$，每步至多发生一次复位。输出由事件滤波、复位后相位 $2v$ 与相位形状项合成，八次输出的均值和最后一次输出拼为 48 维再分类。此模型的解析命中时刻与有限期价格表具有不同职责，详见原始网络源码。

## 原生 CPU 冷重放

| T4 已冻结权重，3,498 行 | 纯 Rust 标量 | Rust + CPU ATen |
|---|---:|---:|
| 与独立 PyTorch CPU 分类相同 | 3,497 | 3,498 |
| 与独立 PyTorch CPU 的逐行事件数相同 | 3,498 | 3,498 |
| 预测正确 | 2,880 | 2,879 |
| 总事件 | 109,134 | 109,134 |
| 与独立 PyTorch CPU 的最大绝对 logit 误差 | 0.009765625 | 0 |
| 绝对误差 ≤ 0.003 的 logits | 33,763 / 34,980 | 34,980 / 34,980 |
| 同一实现的两个独立冷进程输出 | 每字节相同 | 每字节相同 |

倒数第二个胜出类别非常接近时，有限精度决策可能改变。测试索引 1313（从 0 起）在 CPU ATen 中类别 3 与 9 分别为 3.4482421875、3.44873046875，纯标量中同为 3.44921875，按预先固定的首个最大值规则选择 3。PyTorch CPU 参考选 9，真实标签为 3。整份训练产物中的首 25 行 T4 快照对两种 CPU 实现的分类均为 25/25，ATen 的 250 个数相对 T4 最大差为 0.0078125。跨设备比较与同设备/同库严格等价分别计量。直接使用公式的标量核心在约 40 毫秒内完成一次整组本机冷进程重放；加载共享库的 ATen 冷进程时间见各自 JSON。该延迟包含进程启动与输入输出，不能用于推定训练提速。

`gpu_rust_replay.json`、`gpu_aten_replay.json` 给出可追溯的模型、输入、结果哈希、分歧行明细、两次独立进程稳定性和预定通过条件。用 zlib 解压 `scalar_predictions.zlib` 或 `aten_predictions.zlib` 即得每行全部预测，两个文件均不含笔迹坐标。`cpu_preflight_replay.json` 对另一份 CPU 训练权重的标量试验也保留了一个分类分歧。

## 构建与重放

标量版仅依赖锁定的 Rust SHA-256 包。在本目录用 `cargo test --locked --release` 和 `cargo build --locked --release` 构建。ATen 版需提供 GNU/Linux 的 CPU libtorch 头文件和共享库、C++17 编译器、ar，并按该 libtorch 的 C++ ABI 设置变量。示例中的路径须换成实际安装位置。

```bash
export HEPTA_LIBTORCH=/path/to/verified/libtorch
export HEPTA_TORCH_CXX11_ABI=0
export LD_LIBRARY_PATH="$HEPTA_LIBTORCH/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
cargo test --locked --release --features aten
cargo build --locked --release --features aten
target/release/hepta-pen-phase-reader phase.bin \
  2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74 \
  < framed_rows > predictions
```

输入封包是 ASCII `PEN8RAW1`、一个小端 uint32 行数、每行精确 16 个 uint8（0 至 100）。输出是 ASCII `PENLOG01`、相同行数字段、每行 uint8 类别、uint16 事件总数与 10 个 FP32 logits，均为小端。每个请求允许 1 至 100,000 行，验证整批成功后才输出。命令行显式要求预置的 SHA-256。调用者应从独立来源获取该摘要。解析器对畸形长度、格式、坐标、非有限值、溢出、无效归一化、未排序价格等 19 种反例均以失败退出并输出零字节。`cargo test` 的闭式常驱动案例独立检验命中、复位、事件核与相位，恒定驱动在 1.6 模型时间里每个神经元有两次命中，24 个单元共计 48 次。

`qualify.py` 接受原始 UCI ZIP、冻结训练 JSON、编译后的 Rust CLI 和输出文件参数。依赖 NumPy、CPU PyTorch 及父目录的 `gpu_pen/build.py` 和价格函数。先构建与上游训练 SHA-256 相同的 fixture，再生成原始坐标封包，比较独立 Python/C++ 实现并运行畸形输入。为了在缺少 GPU 的机器上复核 GPU 收据，`compare_cuda.py` 只需 NumPy 及结果文件。重新生成云端离线任务可使用 `python build_gpu_replay.py /path/to/pendigits.zip /tmp/hcsn-cold-gpu.py`；脚本内嵌公开输入和冻结模型，推理选用实际 CUDA，保留全部 logits、类别、正确位、事件和原训练单独 25 行批次，不重新训练。

## 当前主线边界

[#7750 的固定源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3d8073bf2d190c2c276642ba2e7b8643399d1af/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs) 接受 7 项已经产生的 FP64 流特征，输出一个 ridge 标量，持有 DENY_ALL 权限。这里从 16 个原始坐标进入 24 个状态神经元并输出十分类，两者输入、训练对象、输出和数值域均不同。

[已核验的主线解码器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-bellman-operator/src/loaded.rs) 读取 `HEPTTB01` 表格 Bellman 格式并校验选定实体、目标、数据集、传感器核心、训练配置和 generation。核对该模块的 16 个源文件与固定提交 Git blob 完全相同后，复用了原生 consumer probe，向其提供真实 `phase.bin` 和独立正确 SHA。主线返回 `TabularPayloadError::Encoding`，预测调用 0 次，详见 `main_decoder.json`。主线生产接入还要由对应所有者定义和实现与网络语义相符的输入、版本、推理生效领域和回退行为，并取得真实部署任务的策略/效果证据。
