# 构建和复核

[后续构建和数据复核](REPRODUCE_MORE.md)覆盖新增的 8 个 HIA 标量核、学习协调器、历史信用、公开轨迹和第二次全仓清点。下文为首轮复现条件。

## 1. 最短路径

以下命令在本分支仓库根目录执行。采用 Linux x86-64、CPython 3.12.16、NumPy 2.3.5、scikit-learn 1.8.0、SciPy 1.17.0、GNU ld 2.44。另需 Git、GNU patch、gzip 和 tar。`HEPTA` 指向 [Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923) 的干净检出。`DIGITS` 指向 [UCI 原始压缩包](https://archive.ics.uci.edu/static/public/80/optical+recognition+of+handwritten+digits.zip) 中直接提取的 `optdigits.tra`。源库为 [Alpaydin 与 Kaynak](https://doi.org/10.24432/C50P49)。不要重排、重存或转换行尾。本分支没有复制数据集。

```bash
set -eu
TOP=$(git rev-parse --show-toplevel)
R="$TOP/research/seven_cell_20261224"
T=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1
test "$(git -C "$HEPTA" rev-parse HEAD)" = 62649f3b05e84ef1309837de52958ca6df8fb923
printf '%s  %s\n' e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd "$DIGITS" | sha256sum -c -
python3 -B "$R/verify_records.py"
python3 -B "$R/recheck.py" "$HEPTA" "$DIGITS"
```

[一键检查](recheck.py) 在新临时目录中重建全部 12 个 HIA 库，并按解析后的 JSON 核对 14 份结果。包括完整对象及动态库摘要、整数与角色测试、动态规划与价格反例、设备结果的 CPU 复算、真实图像、三个两代程序实验、七角色恢复和下一次实际使用。本轮全部通过，墙钟 63.085 秒。该时长不含 Rust 编译和执行、Git 下载、原 GPU 运行、故障试验、V4 修复回归和历史群体测试。不同工具链可生成不同对象或动态库，此时须明确记录差异。

[原生构建脚本](build_hia.py) 用已固定的 Python 前端输出本地目标文件，核验机器码与目标文件，随后用 GNU ld 链接。没有要求当前编译器自举。旧的 Agentd 桥使用三份单独的历史 HIA 二进制。V4 的 `f0` 也是仓内历史工件，两者均未计入新编译的 12 份库。

## 2. 旧 ABI 和 V4 问题复现

`OTHER` 指向同仓提交 `3a6be922e44081db8c0c28a3970d43838e8f016e` 的选定路径。下列命令只取具体内核和研究源码，要求本地 Git 对象库包含相应提交和文件。也可以直接指定已经存在的同版本目录。回归只会修改自己的临时副本。

```bash
OLD=3a6be922e44081db8c0c28a3970d43838e8f016e
D=research/cell_system_audit_20261223
OTHER="$T/old"
mkdir "$OTHER"
git -C "$TOP" archive "$OLD" \
    "$D/mem_conditional_credit_v1/hia/application_preregister_v2/APPLICATION_INPUT_V1.tar.gz" \
    "$D/version_trace_q24_v1/application_cloud_v1/APPLICATION_INPUT_V1.tar.gz" \
    "$D/persistent_frame_validation/cloud-payload.tar.gz" \
    "$D/learn_a4_storage_b2_v4/SOURCE_B2_V4.tar.gz" \
    "$D/learn_a1_reader555b_v1/publication-evidence-v1/parts/A1_READER555B_RAW_V1.tar.gz" \
    | tar -xf - -C "$OTHER"
python3 -B "$R/build_hia.py" "$HEPTA" "$T/native" > "$T/build.json"
python3 -B "$R/kernels.py" "$OTHER" "$T/libs"
cp "$T/native/credit.so" "$T/libs/credit.so"
python3 -B "$R/v4/replay.py" "$OTHER" > "$T/solver.json"
cmp "$T/solver.json" "$R/v4/solver.json"
python3 -B "$R/bridge_cost.py" "$T/libs" > "$T/bridge.json"
python3 -B "$R/bridge_faults.py" "$T/libs" > "$T/faults.json"
```

端口计时和故障试验重放既有输入。不同系统的延迟会变化。V4 使用独立的合成测试角色。非同版本 BLAS 可能导致浮点尾数不同，另检查修复前异常、修复后字段核验与两组投影梯度。原正式实验和原成本摘要的边界见 [V4 报告](v4/README.md)。

## 3. Rust 实际宿主

工程执行使用单独的 Linux 工作区，按 `daf747f89c32a3937db88c599522ef5842b191f0` 核对本次需要的 10,747 项源文件与锁定输入，追加 [示例](../../codex-rs/hepta-agentd/examples/mem_credit_native.rs) 及三个子模块。工作区需含正常的项目文档和构建文件。使用 Cargo 1.96.0、项目指定 Rust 工具链、just、cargo-nextest 和已缓存的锁定依赖。下面的离线设置对应本轮执行环境。

```bash
export CARGO_BUILD_JOBS=5 CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$T/target"
cd "$TOP/codex-rs"
cargo build --locked -p codex-cli --bin codex
cargo build --locked -p codex-hepta-agentd --example mem_credit_native
just test --locked -p codex-hepta-neuron --retries 0 --test-threads 2
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 2
just test --locked -p codex-hepta-infer-worker-host --retries 0 --test-threads 2
python3 -B "$R/verify_records.py" --live \
    "$CARGO_TARGET_DIR/debug/examples/mem_credit_native" "$T/libs" "$T/new-runs"
```

| 包 | 通过 | 默认跳过 | 成功轮计时 |
|---|---:|---:|---:|
| codex-hepta-neuron | 403 | 0 | 13.076 秒 |
| codex-hepta-agentd | 375 | 8 | 86.334 秒 |
| codex-hepta-infer-worker-host | 197 | 0 | 75.319 秒 |

初次运行时缺少同源 `codex` 可执行文件，Agentd 有 3 个失败、Worker 有 1 个失败。构建同一源码的 CLI 后再执行完整包，得到表中结果。上表没有计入准备、失败轮或编译的时间。追加 5 个专门测试也通过。剩余的辅助子进程入口、独立回环及外部提供方测试未单独执行。这里三个包的结果不覆盖完整仓库的 CI，也不覆盖另一个新 Worker 测试分支。

```bash
export HEPTA_MEM_AGENTD_LIBRARY="$T/libs/memory.so" HEPTA_COMPOSITE_LIBRARY="$T/libs/memory.so"
export HEPTA_MEM_AGENTD_BRIDGE="$TOP/codex-rs/hepta-neuron/examples/mem_pair_native.py"
export HEPTA_COMPOSITE_BRIDGE="$HEPTA_MEM_AGENTD_BRIDGE"
export HEPTA_MEM_AGENTD_QUALIFICATION_ROOT="$T/single" HEPTA_COMPOSITE_ROOT="$T/composite"
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1 \
    --run-ignored only -E 'test(real_hia_mem_result_drives_canonical_agentd_selection_and_selected_evaluation) | test(real_hia_sparse_mem_pair_drives_two_causal_choices_in_cold_processes) | test(durable_owner_history_and_concurrent_training_profile)'
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1 \
    --features qualification-cognitive-write --test cognitive_product_e2e \
    -E 'test(real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends) | test(two_real_agentd_app_servers_never_cross_recall)'
cd "$TOP"
```

当前示例源和桥的逐文件摘要见两份 [首次运行](dual_parent.json.gz) 和 [全包后复核](after_worker/dual_parent.json.gz) 记录。另有同一版的 `series.json.gz` 反例和修复记录。早期 `dual_parent_v1.json.gz` 对应旧源码，保留作沿革，不纳入当前版复核。`verify_records.py` 在冷启动时提供不存在的桥路径，比较全部持久文件并检查无新增原生调用和无数据修改。其 6 组独立篡改测试只检验所列变化。

## 4. 七类细胞历史群体测试

`POP` 指向本仓 `bddd9d85a454f11894f0993520ab036b4c86fdea` 的 `scripts/hepta_cells`、`scripts/hepta_pred1` 和下列压缩包所在的目录树。这一路独立于新 HIA 仿真和三包的结果。14 个模块中共通过 79 项。

```bash
CAP="$POP/research/seven_cell_audit_20261220_continuation/hia_temporal_learning_native/evidence_v2/EXECUTION_CAPSULE.tar.gz"
printf '%s  %s\n' 97eb18bf963f611695701452f7a15de3c864986feb8ea92f304af18010bda52f "$CAP" | sha256sum -c -
export HEPTA_TEMPORAL_NATIVE_LIBRARY="$T/libtemporal_be_q24.so"
export HEPTA_TEMPORAL_NATIVE_SHA256=d3147671163fc34e17f01646d11fc86b1c4702577c0654951e647fa52ef5d9e3
tar -xOf "$CAP" native-vjp-run-v2/forward-build/libtemporal_be_q24.so > "$HEPTA_TEMPORAL_NATIVE_LIBRARY"
printf '%s  %s\n' "$HEPTA_TEMPORAL_NATIVE_SHA256" "$HEPTA_TEMPORAL_NATIVE_LIBRARY" | sha256sum -c -
cd "$POP"
PYTHONPATH="$PWD/scripts" python3 -B -m unittest -v $(printf 'hepta_cells.test_%s ' \
    calibrated_component population_request population_session population_timed \
    semantic_numerics temporal_numerics coupled_proposal group_adoption group_rollback \
    native_parameter_population native_persistent_contract native_persistent_semantics \
    native_temporal_component native_temporal_parameters)
cd "$TOP"
```

## 5. 仓库覆盖和云资源

在保留采样时提交与树的对象库中，下列程序禁用 Git 隐式下载。`source_map.py` 还要求两棵树内指定语言及 Cargo 清单对应的 blob 在本地。缺失对象应报告为缺失，不能将今天的分支名重新解析后代替采样时版本。

```bash
gzip -dc "$R/refs.tsv.gz" > "$T/refs.tsv"
python3 -B "$R/inventory.py" "$T/refs.tsv" "$T/inventory.json"
python3 -B "$R/source_map.py" > "$T/source_map.json"
cmp "$T/inventory.json" "$R/inventory.json"
cmp "$T/source_map.json" "$R/source_map.json"
```

通过 HeptaRuntime 在 Colab T4 上实际完成一次 [延迟迁移实验](panel.json)，已收集并回收。Kaggle 的三次请求返回 HTTP 错误，无可用设备结果。另一项图像任务首次在提供方参数解析阶段失败，已释放。修复参数解析后，Colab 分配请求处于 `RECONCILIATION_REQUIRED`，未观察到实际分配，提交至内核的次数为零。截至 2026-12-24 12:38 UTC 再查仍待核对。未重派这项不确定请求。图像数据结果来自 CPU 和本机真实 HIA 计算。其余宿主验证在独立 Linux 主机执行。没有把等待、既有实验运行时长和并发任务时长加成本轮人工研究时长。

## 6. 同期 Worker 原件的可选独立复核

完整 Worker 原件留在原存储域。[复核代码](worker_recheck.py) 仅依赖 Python 标准库。按顺序传入本次受控普通测试收档结果文件、独立原生执行目录和两份独立记录的预期摘要。预期摘要来自受控验收记录，须与当次测试和独立执行相符。原件中的 JUnit 和二进制路径须仍然有效。程序不加载模型，不写文件，不读取正式终评。

```bash
python3 -B "$R/worker_recheck.py" "$COLLECTION_RESULT" "$EXECUTION_DIRECTORY" \
    "$EXPECTED_COLLECTION_SHA256" "$EXPECTED_EXECUTION_SHA256"
```

输出只含[复算摘要](worker_recheck.json)。受控记录、原始绑定参数和测试二进制没有复制到仓库。

## 7. 可选的跨语料复核

在相同本地依赖和第 2 节的编译输出下，指定 [Keras 发布的 mnist.npz](https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz)。不必安装 TensorFlow。结果按原顺序复核，使用 CPU。训练和测试记录只在执行主机上使用。

```bash
printf '%s  %s\n' 731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1 "$MNIST" | sha256sum -c -
OPENBLAS_NUM_THREADS=3 OMP_NUM_THREADS=3 python3 -B "$R/mnist.py" "$MNIST" "$T/native" > "$T/mnist.json"
cmp "$T/mnist.json" "$R/mnist.json"
python3 -B "$R/mnist_audit.py" "$MNIST"
```
