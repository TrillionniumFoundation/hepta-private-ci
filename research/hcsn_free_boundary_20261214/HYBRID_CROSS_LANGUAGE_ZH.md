# 两单元 Python → Rust Hybrid V2 实例

## 已完成的工程连接

独立脚本 `produce_hybrid_recall.py` 实际调用已冻结的 `RecallModel("financial_endogenous_ridge")`，使用 2 个 recurrent units、16 条长度 12 的序列、3 次 SGD 更新。未修改 `recall_benchmark.py`、`recall_protocol.json` 或先前的三个 Rust V2 文件。

独立优化坐标为 26 个，派生 ridge 头为 3×2 共 6 个，总计 32 个。每步真实执行 PyTorch backward，检查每个参数的 `.grad` 存在且有限，并保存全部梯度值；每个 unit 对应 13 个坐标。最终在更新后的特征上重新求解 ridge 头，不复用最后一次更新前的头。

这是独立的平方和目标、SGD、无梯度裁剪的小型传输 fixture。原 benchmark 仍使用其已冻结的 /N 目标和 optimizer 协议，二者不能混称同一次 benchmark。

## 实际数值

| 阶段 | 平方和目标 | 独立梯度数 |
|---|---:|---:|
| 第 1 次更新前 | 10.137675633495327 | 26 |
| 第 2 次更新前 | 10.135366533364875 | 26 |
| 第 3 次更新前 | 10.132829915793803 | 26 |
| 最终 fresh ridge | 10.130047407681605 | 本阶段不再更新 |

独立参数变化范数为 0.014939455663149005。Python 最终正规方程逐元素残差最大值为 7.563394355258879e-16；Rust 从见证矩阵重新计算得到 4.440892098500626e-16，最大 residual/budget 比值为 3.975579771639521e-6。两语言乘加顺序不同，因此不要求残差数值逐位相同。

这些数值说明本次确实更新了独立参数并重新求解头；没有 held-out 质量、泛化、训练速度或能耗结论。

## 字节与身份

`hybrid_recall_fixture_v1/host/admitted.txt` 在 optimizer 更新前写入，保留来源、数据、图、layout、runtime、初始 checkpoint、形状和预设容差。`worker/` 恰好包含九份证据，每份以严格小写 hex 加一个换行运输，解码后为 V2 的原始字节。Hex 只为可审查文本运输，不改变 f64 或 SHA 身份。

Rust example `hcsn_hybrid_check` 不使用 Python encoder；它独立解析 host 文件，调用 Rust `canonical_digest()` 检查 Python 产生的 golden binding，再通过真实 V2 API 解码并核验原始 candidate/witness/receipt/handoff。

- Binding SHA256：`25b09cfca2bb1f4f9584b3c8905f772556948041bacf3c83da11900340bfa57a`
- Candidate SHA256：`f6b53e66651b9073018aff4f24f502ad27b96008f33918b38f12a5fec525c7d3`
- Witness SHA256：`964d5c76b36ac5d4a2e8667e2a7e1d137b91716d8797c59dd343df3a339c0747`
- Worker receipt SHA256：`9892fc682565ec1d38f377ed860e3d3fb8c6da338be09908423b11daebca8bbe`

完整 transport/raw 身份见 fixture manifest 和 `hybrid_cross_language_receipt_v1.json`。本次执行环境为 CPU / float64 / Torch 2.13.0+cpu / NumPy 2.3.5 / Python 3.12.16，单线程且启用确定性算法。

## 实际接受与拒绝

`cargo run --locked -p codex-hepta-learning-artifacts --example hcsn_hybrid_check -- FIXTURE_DIRECTORY` 编译并执行成功，返回 `pass` 和 `grants_authority=false`。

`check_hybrid_recall.py` 使用编译出的同一 binary，执行 1 个真实 fixture 和 9 个隔离临时副本探针，**10/10 通过**。源码变化、candidate/receipt 字节变化被拒；重新绑定摘要后的错误 W 因 `StationarityMismatch` 被拒；重新绑定后的尾字节或错误 cells 因 `InvalidWire` 被拒；非规范 hex、重复 host 字段、lambda/golden-binding 不一致也被拒。检查后原 fixture 每个文件的 SHA 均未改变。

新增 example 后首次请求 scoped crate gate 时，执行器断线并在创建进程阶段超时；该次未确认记录保留在 execution_v1.json。恢复后，`just test -p codex-hepta-learning-artifacts` 再次实际得到 **174 passed / 2 skipped**，raw log 与源码身份保存在 `hybrid_example_gates_v1.json`。其后的 Clippy 返回 255 且无 Rust 诊断，随后执行器重连；这一失败也完整保留。再次恢复后仅补 `just fix -p codex-hepta-learning-artifacts --example hcsn_hybrid_check` 和 `just fmt`，二者均返回 0，见 `hybrid_example_gate_followup_v2.json`。所有监测源码前后 SHA 完全一致；没有重复训练 fixture 或重复已经通过的 crate 测试。

## 复现入口与界限

用具有上述依赖的 Python 运行 `produce_hybrid_recall.py --output-dir FRESH_DIRECTORY`；再用上述 Cargo example 读取该目录；最后通过 `check_hybrid_recall.py --binary COMPILED_EXAMPLE --fixture DIRECTORY --output NEW_RECEIPT.json` 复查接受和拒绝。脚本拒绝覆盖已有 fixture 或检查回执。

本例 host 与 worker 的生成在一个本地 Python 进程中，虽然 expected 在更新前保留，也不等同于生产环境的权限分离或执行证明。Rust 数值核验仍然以供给的 H/Y 为条件，不重放 source/graph、不证明梯度是正确导数、不验证历次 ridge 求解，也不授予发布、选择或激活权限。这关闭的是小型实际 producer 到 V2 reader 的字节与数值连接缺口。
