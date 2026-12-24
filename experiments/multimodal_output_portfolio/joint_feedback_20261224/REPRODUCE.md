# 复核方法

本目录有两种复核范围。第一种只需本仓源码和公开的汇总记录。第二种需要有权访问的原始媒体、权重和核验过的模型入口。运行中不发送网络请求。Git 对象获取、依赖安装和 HIA 构建单独进行。所有私有输入及生成文件都应放在工作树以外的独立私有目录。

## 1　公开检查

在本目录执行。需要 Python 3.11 或更高版本、NumPy 与 SciPy。不要使用 Python 的 -O 选项。

```bash
python3 -m py_compile *.py
python3 verify_public.py
python3 test_allocation.py
python3 test_delivery.py
python3 test_lazy.py
python3 test_risk.py
python3 test_visible.py
```

[verify_public.py](verify_public.py) 在临时目录重建两份 HIA 源和工作负载，检查文件摘要、计数、归因恒等式、有理数价格界、风险结果、分区权重及时间汇总。它无法从公开汇总反推出原始生成数据。其他公开测试使用解析解、网格、穷举小整数区间、独立终端质量分解和随机模型。安装 PyTorch 后另跑 `python3 test_count16.py`，检查 1,320 个原头可实现向量、2,640 个实际预算条件和 5,000 组穷举参照。

在有相应 Git 对象的仓库根目录复核清单。浅克隆须先取回指定提交及其所有 blob。私有输出目录 P 应使用绝对路径且为空。

```bash
d=experiments/multimodal_output_portfolio/joint_feedback_20261224
python3 "$d/audit.py" fd736034772fe27e3b7717aca8883909eea30843 > "$P/old.json"
python3 "$d/audit.py" c85ff8b89a7111f5deb37e0c42434ab78dac2026 > "$P/current.json"
cmp "$P/old.json" "$d/inventory.json"
cmp "$P/current.json" "$d/current-inventory.json"
```

## 2　主干 Rust 和 HIA

从本目录运行。需要支持 Rust 2024 的工具链和已缓存的锁文件依赖。隔离构建按原路径复制 8 个 crate 的 Rust 源及 Cargo 清单和原 MP1 owner 模块，并写出输入摘要。缺依赖时可在允许访问依赖源的构建环境添加 --online。

```bash
umask 077
python3 build_native.py ../../../codex-rs "$P/native"
binary="$P/native/target/release/ndu-feedback"
python3 test_bridge.py "$binary"
python3 hia_source.py
python3 sorted_hia.py
```

使用 [hia-results.json](hia-results.json) 的 catalog 与 profile 搭配 hepta-runtime 的 HIA 原生工具。将 cost.json、objective.json、sorted_workload.json 和 sample.hia 作为 UTF-8 artifact 导入。按工具发现的 compiler、target、cost policy 和 workload 固定 context，导入 hia-asm.v1 的 Core 候选。先做 core_admission，按 canonical lowering 生成 shared，再以 native_artifact、build_receipt、backend_profile 对实际文件做 encoding_check 和 lowering_refinement。以 hia_read 逐页读取已验证原件并核对 SHA-256。完整排序的 allocate.hia 采用 workload.json，其机器级细化超出该次执行预算。两个工件不可互换。

下列步骤的 KERNEL 是操作系统允许加载的已核验 x86-64 SysV 共享文件路径。程序绑定本次原件摘要。涉及实际加载的命令应在隔离的非特权环境执行。性能测试另需 GCC。

```bash
python3 native_policy.py "$KERNEL"
python3 bench_sample.py "$KERNEL" "$P/timing.json"
```

[计时](timing.json) 为单次共享 CPU 环境结果，保留原始计时序列。每种组合先预热，三实现的六种顺序各出现五轮。具备相同输出仍会受 CPU、调度、热状态与编译器影响。独立的 HIA 工具同文件比较只用于确认接口可执行。

## 3　私有媒体与真实参数

[compute.json](compute.json) 记录算力路径。私有 Colab 在上传第五块时超时，未到科学计算授权，未重复提交。后续官方状态仍不确定，资源释放没有得到确认。Kaggle 就绪检查报错。真实模型与媒体通过 hepta-runtime 在私有 ROG 的 CPU 单线程进程中运行。原四臂使用同一固定入口的离线模式。采用 Python 3.12.16、torch 2.9.1+cpu、numpy 1.26.4、scipy 1.17.0、mpmath 1.3.0。科学复核不需要申请云实例。

以下命令从本目录运行。P、BANK、OLD、SELECTED、KERNEL 均表示授权的绝对路径。BANK 是 16 人原始 natural-bank.zip，OLD 和 SELECTED 分别为 stateful_joint_results.original.zip 和 actual_backtrack_results.original.zip。三者身份固定于 [prepare.py](prepare.py) 和 [saved.py](saved.py)。相关数据集适用其原许可。入口文件来自固定研究提交，执行前会核验其字节摘要。缺少原件应停止对应实验。请勿以名称相近或重新编码的文件代替。

```bash
set -eu
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
entry="$P/ENTRY.py"
git show bfffb444e74313430427877dc5c433e64942b266:research/ndu_actual_backtracking_20261223/cloud/frozen_v1/ENTRY.py > "$entry"
python3 prepare.py "$SELECTED" "$BANK" "$entry" "$P/case"
mkdir "$P/factorial"
(cd "$P/factorial" && python3 "$P/case/entry.py" --offline "$P/case/inputs")
python3 analyze.py "$BANK" "$OLD" "$SELECTED" "$binary" "$P/train-results.json"
python3 calibrate.py "$P/case" "$SELECTED" "$P/trained" --original "$entry"
python3 compare.py "$BANK" "$SELECTED" "$P/trained" "$binary" "$P/evaluation.json"
python3 transfer.py "$P/factorial" "$BANK" "$OLD" "$SELECTED" "$binary" "$P/transfer.json" --edit "$P/trained"
```

四臂导出为索引加二十个分片，[transfer.py](transfer.py) 校验后拼接成私有 panel.zip。更换目录会改变绝对路径绑定，故重新构建时传入 --original。跨 CPU 后端历史 PCM 存在一整数步漂移。实际评价使用同一新后端的成对重放。analyze.py 的 --panel 严格模式会在历史字节差异处停止。

### 缺失模态、交付、惰性执行与联合训练

```bash
python3 masks.py "$P/case" "$BANK" "$P/factorial" "$P/me" "$P/mask-results.json" --original "$entry"
python3 masks.py "$P/case" "$BANK" "$P/factorial" "$P/mt" "$P/mask-train.json" --original "$entry" --training
python3 selection.py "$P/mt" "$P/me" "$P/factorial" "$P/mask-choice.json" "$P/selector.json"
python3 delivery.py "$P/mt" "$P/me" "$P/factorial" "$P/deliveries.json" "$P/delivery-results.json"
python3 lazy_check.py "$P/case" "$P/mt" "$P/me" "$P/factorial" "$P/lazy" "$P/lazy-results.json" --original "$entry"
python3 joint_train.py "$P/case" "$BANK" "$P/factorial" "$P/joint" "$P/dynamic-results.json" --original "$entry"
python3 stage_select.py "$P/case" "$P/factorial" "$P/joint" "$P/dynamic-results.json" "$P/filter" "$P/screen-results.json" --original "$entry"
python3 robust_heads.py "$P/case" "$P/factorial" "$P/joint" "$P/dynamic-results.json" "$P/robust" "$P/robust-results.json" --original "$entry"
python3 visible.py "$P/case" "$BANK" "$P/factorial" "$P/joint" "$P/dynamic-results.json" "$P/visible" "$P/visible-results.json" --original "$entry"
```

### 有观测缓存的残差控制、分区、连续配置与价格上界

```bash
python3 residual.py "$BANK" "$P/trained" "$binary" "$KERNEL" "$P/residual" "$P/restoration.json"
python3 governor.py "$BANK" "$P/trained" "$P/residual" "$binary" "$P/governed" "$P/governed.json"
python3 partitions.py "$BANK" "$P/residual" "$P/splits.json"
python3 attribution.py "$BANK" "$P/residual" "$P/components.json"
python3 allocation.py "$BANK" "$P/residual" "$P/trained" "$P/allocation" "$P/allocation.json"
python3 price_bound.py "$BANK" "$P/residual" "$P/bounds.json"
```

输出采用新目录和排他写入。分区穷举与模型训练分开运行，避免复用曾看过任意训练标签的状态。部分历史修复包括按实际合并后的后继原子计算结构工作量，以及无可行输入子集时记录显式空选择。原始输出、评价标签、参与者级表、ELF 和拟合权重均保留在私有环境。

### 在单路径上核对新增开销

```bash
python3 live_gate.py "$P/case" "$BANK" "$P/factorial" "$P/joint" "$P/dynamic-results.json" "$P/live" "$P/live-results.json" --original "$entry"
```

计时按同一条路径交替调用原方案和筛选方案。报告同时保留两方案的实际墙钟和筛选分支内计时。后者只包括候选头、整数转换及判定。时间记录受主机负载影响。明细保留在私有目录。

### 单次请求的原生预算会话

```bash
python3 build_native.py ../../../codex-rs "$P/owner-build" --live
owner="$P/owner-build/target/release/ndu-feedback"
python3 test_owner.py "$owner"
python3 live_owner.py "$P/case" "$P/factorial" "$owner" "$P/owner" "$P/owner-results.json" --original "$entry"
```

此构建以 [owner.rs](owner.rs) 为独立入口，逐次调用主干 MP1 与联合 Bellman 算子。原 [bridge.rs](bridge.rs) 仍用于完全枚举后的回放。两种二进制的输入协议不同。每个实时实验请求单独启动并关闭一个子进程，不需要 Agentd 或服务器凭据。运行不发布模型。

### 误差分解和文字后验

```bash
python3 owner_calibration.py "$P/factorial" "$P/owner" "$P/owner-results.json" "$P/forecast-seal.json" "$P/owner-calibration.json"
python3 test_text.py
python3 text_posterior.py "$P/case" "$BANK" "$P/factorial" "$P/posterior" "$P/text-results.json" --original "$entry"
```

原生构建使用 rustc 1.100.0。以 [build_native.py](build_native.py) 生成的 bindings.json 为核对单位，实际构建目录的两组 177 项逐文件重算均为零差异。回放版本清单摘要为 `871cc953a1c27b4a7ee6c91abe53df11e271dfb91acc11c00108808d96bafb3f`，实时版本为 `11d4e8704d2831bd3ab3ff8ba8cb5df3d2a537fc433e8865aab443cf7164c1ce`。两者与固定主干的本地独立枚举一致。

### 文字预看和真实时间

需要 x86-64 SSE2 主机及 GCC。测试只调用本仓 C 源生成的临时内核。计时采用单线程 CPU。生成的共享文件不得从外部替换。

```bash
OPENBLAS_NUM_THREADS=1 python3 test_screen.py
python3 preview.py "$P/case" "$P/mt" "$P/me" "$P/factorial" "$P/posterior" "$P/scalar" "$P/preview-results.json" --original "$entry"
python3 pair_preview.py "$P/case" "$P/mt" "$P/me" "$P/factorial" "$P/posterior" "$P/pair" "$P/pair-results.json" --original "$entry"
python3 endpoint.py "$P/case" "$BANK" "$P/factorial" "$P/posterior" "$P/endpoint" "$P/endpoint-results.json" --original "$entry"
```

公开内核测试最初假设随机样本回退不超过 10 次，实测 200 个输入发生 12 次，均未出现错误字节。回退率是性能量。保留了全部 200 个输入，并增加 128 个已知间隔足够、必须直接返回正确答案的用例，覆盖所有 EOS 位置。完整测试为 316 次直接命中、12 次回退。
