# 复核入口

工作目录为 hepta-private-ci 的 `qualification/pft-anchored-head-20261210/continuation`。保留上一级的 `exact_head.cjs`。数值试验在托管 V8 调用 CommonJS 模块的导出函数完成。下方是使用 Node.js 内置模块的命令行入口。浮点求解的最后几位可能依赖数学库和运行时。位级比较应限定到声明的字节、整数输入和相同舍入规则。代码只针对已知 SHA-256 的小型 NPZ 归档。

## 输入

设 PFT_A 和 PFT_B 为 hepta-papers 两份独立只读工作树的绝对路径，分别固定到 [8f67964b87d35f58ab2471caf88c5aebac16d7e7](https://github.com/TrillionniumFoundation/hepta-papers/tree/8f67964b87d35f58ab2471caf88c5aebac16d7e7) 和 [19274c5d4b09a18fa5ebae7d94149c4d83c0a2f2](https://github.com/TrillionniumFoundation/hepta-papers/tree/19274c5d4b09a18fa5ebae7d94149c4d83c0a2f2)。无需在上述工作树中写入文件。下列命令把结果打印到标准输出。

```sh
rootA="$PFT_A/papers/LLM_theory/experiments/decentralized_field"
rootB="$PFT_B/papers/LLM_theory/experiments/decentralized_field"
caseRoot="$rootA/inverse_observations_61a4/endpoint_margin_20261202"
negative="$rootA/endpoint_decisions_dacb/peers/field-states.npz"
eight="$rootA/endpoint_decisions_dacb/native-mlp/unrestricted/responses.npz"
physical="$rootA/endpoint_decisions_dacb/native-mlp/full-layer/physical"
odds="$rootA/native_gate_cd8b/interior_inverse/evidence"
heads="$rootA/feedback_identification_3b045/observation_model"
tokens="$rootB/boundary_learning_fb00_20261127/continuation_c065/confirmation_control"
node boundary.cjs
node cold.cjs "$physical"
node design.cjs "$eight" "$physical"
node nonlinear.cjs "$eight"
node real.cjs "$odds"
node stable.cjs "$odds"
node balanced.cjs "$odds"
node attention.cjs "$heads"
node attention_selected.cjs "$heads"
node replay.cjs "$tokens"
node erasure.cjs "$tokens"
node cached.cjs "$caseRoot"
node spectra.cjs "$caseRoot"
node path.cjs "$caseRoot"
node hidden.cjs "$caseRoot" "$negative"
node cells.cjs "$caseRoot" "$negative"
node cells.cjs "$caseRoot" "$negative" "" project
node cells.cjs "$caseRoot" "$negative" "" both
node stream.cjs "$caseRoot" "$negative"
node stream.cjs "$caseRoot" "$negative" two
node compare_pairs.cjs "$caseRoot"
node split.cjs "$caseRoot" "$negative"
node split.cjs "$caseRoot" "$negative" exact
node compression.cjs "$caseRoot" "$negative"
node voting.cjs "$caseRoot"
node margin.cjs "$caseRoot"
node training.cjs "$caseRoot"
node ordered.cjs "$caseRoot"
node multi.cjs "$caseRoot"
node verify.cjs
node recheck.cjs "$caseRoot" "$negative"
node cube.cjs "$caseRoot"
node audit/negatives.cjs "$rootA"
node audit/ordered-fit.cjs "$rootA"
node audit/coherence.cjs "$rootA"
node audit/causal.cjs "$rootA"
node panel.cjs "$caseRoot" "$negative" "$rootA/positive_weight_paths_918c/direct-certificate/observations.npz"
node inferred.cjs "$caseRoot" "$negative" "$heads/captured.npz" "$odds/public_observations.npz"
pieces="$rootA/sampled_2a50/continued_c1ed/constructive/archive"
node archive.cjs "$caseRoot" "$negative" "$pieces"
node quant.cjs "$pieces" check
node preserve.cjs "$rootA"
node weighted.cjs "$rootA"
node weighted_f32.cjs "$rootA" check
node clip.cjs "$rootA"
node field.cjs "$rootA"
node calibrate.cjs "$pieces"
node route.cjs "$rootA"
```

- `archive.cjs` 会从头执行对偶求解。只复核已提交权重可以使用 `quant.cjs "$pieces" check`，其整数检验使用已保存的乘子与原始边界包。`weighted_f32.cjs` 重新计算协方差解，核对两份载荷和整数界。浮点路径的逐位相等需要相同求值环境。`clip.cjs` 评估条件输出，使用第二个 F32 工件和同一父模型的特征。
- `real.cjs` 按已知几何重建词对顺序。后验方法使用 `native_results.json` 中固定的 511 个索引。八列模型的完整归档进入同一进程，估计器只拿被筛选的行和读数。独立评分在拟合完成后读取教师权重。
- `nonlinear.cjs` 的三种初始尺度取已知残差尺度的 1、0.9、1.1 倍。输入是从真实或理想内部状态得到的正交投影，未把原生 logits 伪装成这些投影。
- `replay.cjs` 先校准并与 `fit_locked.json` 比较，然后读取保留标签。字节包和恢复过程都在内存中。训练名册和包摘要由同一试验提供，不具备第三方节点身份认证。
- `cells.cjs` 第三个参数若为非空的新文件路径，将以排他创建方式导出参数与样例。第四个参数 `project` 扣除保护方向，`both` 使用全部非首词方向。通过 `stream.cjs` 的 `two` 参数选用第五个首词头做分歧拒绝。输入必须来自相同骨干，第一步由组内历史校准，后续走门与两个后续子头。原生模型在错误轨迹上会生成的内容无法从已有缓存推断。
- `owner0.f32le.b64` 与 `owner1.f32le.b64` 是两个 47×256 的小端 F32 矩阵。前 46 行跟随 cache.npz 的 used 词表顺序，最后一行为路由。只适用于给定父头哈希的加性增量，不能替换整个词表矩阵。冷重开按实测哈希绑定。另两项单侧试验重新求解了各自的权重。
- Q24 参数在 `hepta-parity` 下。每个 JSON 的 weights 数组先存 action、value、uncertainty 的行优先整数矩阵，再接偏置向量。每项按有符号 64 位大端编码后核验 SHA-256。该摘要仅覆盖权重和偏置字节。Rust 另外按 Cell ID、世代和编码器计算原生绑定。preprocess.json 记录激活中心和训练尺度。权重、偏置和预处理参数应作为同一版本采用。

## 原生与云端状态

下列 Rust 程序在本次可用环境中没有编译或执行。其代码调用原始 SharedEncoderOwnerV1 和 CellHeadV1，覆盖五个物理布局的 20 个向量和 260 个分数。静态样例以独立整数计算核对过。它使用隔离的身份和预计算特征，不能代替生产授权、真实编码器和真实模型前向。

```sh
cargo run --manifest-path hepta-parity/Cargo.toml
```

`q24_hepta_compute.py` 是可独立提交的 Python 标准库程序，覆盖五个布局的 20 个向量与 260 个分数。源文件 225,893 字节，SHA-256 为 `f5320c83d45ba734f98786854f322af17866f2fa77f663e978d45269dc21fc14`。本轮在 V8 独立解包，260 个统一截断分数全同，分片先截断有 129 项变化。未运行 Python 或启动云作业。该作业只核对整数算术。它不能代替云端训练、Rust 编译或新原生采样。

以下命令依赖已经配置的 HeptaRuntime Linux 工作机。使用尚未占用的同一请求 ID 寻址一项工作。已绑定的请求先 inspect 再按原身份执行或回收，不另开重复作业。切换提供商前先确认原请求未绑定，分别记录请求身份和回执。没有把下列示例记作已提交结果。

```sh
hepta-compute evaluate --provider colab --accelerator cpu --json
hepta-compute evaluate --provider kaggle --accelerator cpu --json
hepta-compute plan --request-id "$PFT_REQUEST" --source "$PWD/q24_hepta_compute.py" --provider "$PFT_PROVIDER" --accelerator cpu --timeout 300 --artifact q24_receipt.json --json
hepta-compute inspect --request-id "$PFT_REQUEST"
hepta-compute execute --request-id "$PFT_REQUEST"
hepta-compute collect --request-id "$PFT_REQUEST"
```

两个提供商均需核对资格和剩余配额。此处的 Python 程序不需要用户凭据或外网下载。若要验证新模型前向和多机训练，仍需原生权重、激活采集、一致的模型世代与实际跨节点通信记录。
