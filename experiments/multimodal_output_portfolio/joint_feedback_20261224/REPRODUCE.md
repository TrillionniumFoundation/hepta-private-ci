# 复核方法

本目录有两种复核范围。第一种只需本仓源码和公开的汇总记录。第二种需要有权访问的原始媒体、权重和核验过的模型入口。公开检查使用本地文件。Git 对象和上游录制的获取、依赖安装及 HIA 构建单独进行。所有私有输入及生成文件都应放在工作树以外的独立私有目录。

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

## 4　复核新增的证明和计算

以下第一组无需私有媒体、模型或服务。依赖 NumPy、SciPy 及第 1 节环境。公开一致性检查使用已发布的汇总记录，无法单独证明私有输入或设备的真实性。

~~~bash
python3 verify_public.py
python3 verify_extension.py
for file in test_switch.py test_interruption.py test_hits.py test_semantic.py \
  test_windows.py reliability.py confidence.py decision_value.py dominance.py \
  envelope.py action_metrics.py successor_metrics.py test_coupling.py
do
  python3 "$file"
done
~~~

合成机制、原始小编码器和原生执行方法见 [SWITCH_ZH](SWITCH_ZH.md)、[RAW_ZH](RAW_ZH.md)、[INTERRUPT_ZH](INTERRUPT_ZH.md)、[NATIVE_ZH](NATIVE_ZH.md)。合成切换试验在 HeptaRuntime Colab T4 完成并核验收回，详见 [switch-compute.json](switch-compute.json)。它独立于第 3 节那次私有上传请求，未消除旧请求的待核对状态。

## 5　大编码器和时序数据

使用隔离的 Python 3.12 环境，CPU 上 torch 2.14.1、NumPy 2.4.6，模型资产和包精确版本由 [encoder-assets.json](encoder-assets.json) 核验。复用上面的 P 和单线程设置。MODEL 为指定版本的完整本地模型目录。SOURCE 必须有原 16 人目录 bank_01 和原编解码模块 source/neural_media_codecs.py。MEDIA 为原视频缓存根，PANEL 为原 16 人视频清单，SHA-256 为 4a2ce6b530dfd3f3624cbddba3d5aeb203b70f5a24b1c02b89ac6fb7ecca3e7a。ANNOT 为 [EPIC-KITCHENS-100 官方标注](https://github.com/epic-kitchens/epic-kitchens-100-annotations/tree/ea8b40457a400c3fffa1c7f406ef3dc169cc2522)目录。依照 [ACTIONS.md](ACTIONS.md) 的许可和来源条件使用。所有新输出目录及文件名都须未占用，输入必须具有相应使用权。

~~~bash
export HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
python3 tail_cache.py "$MODEL" "$SOURCE" "$P/activations" "$P/encoder-results.json"
python3 retrieval.py "$MODEL" "$P/activations" "$P/tail" "$P/retrieval-results.json"
python3 retrieval_controls.py "$P/activations" "$P/controls-results.json"
python3 reliability.py "$MODEL" "$P/activations" "$P/tail" "$P/screen-pair-results.json"
python3 test_reload_encoder.py "$MODEL" "$SOURCE" "$P/activations" "$P/tail" "$P/reload-results.json"
python3 windows.py "$MEDIA" "$PANEL" "$P/windows" "$P/windows-results.json"
python3 forecast.py "$P/windows" "$P/forecast" "$P/forecast-results.json"
python3 test_soft_control.py "$P/soft-checks.json"
python3 policy_gradient.py "$P/windows" "$P/forecast" "$P/soft" "$P/learn-results.json"
~~~

原始输入阶段逐项核验 64 个向量。跨设备或不同数学库不承诺所有浮点结果逐位一致。编码器重载只在进程内临时替换五个张量，结束前恢复原参数。输入、激活、策略表、个体结果和训练权重均留在私有环境。

## 6　标注序列的计分和校准

训练文件、权重、策略表、测试输入分别校验。使用仓库中已复核的压缩文件摘要。压缩器或原文件不同会使对应检查停止。重跑后，计时、权重文件封装和结果摘要应和本次生成的同一组记录交叉核对。

~~~bash
python3 semantic_inputs.py "$ANNOT/EPIC_100_train.csv" "$PANEL" "$P/split"
python3 test_semantic.py "$P/semantic-checks.json"
tr="$P/split/train.z"
ev="$P/split/eval.z"
receipt="$P/semantic-fit.json"
base="$P/semantic-freeze.json"
freeze="$P/proper-freeze.json"
python3 semantic_fit.py "$tr" "$P/sfit" "$receipt"
python3 semantic_eval.py prepare "$tr" "$P/sfit" "$receipt" "$P/laws" "$base"
python3 semantic_eval.py evaluate "$ev" "$P/laws" "$base" "$P/semantic-results.json"
python3 test_proper.py "$P/proper-checks.json"
python3 proper_inputs.py "$ANNOT/EPIC_100_validation.csv" "$PANEL" "$P/valid"
python3 proper_study.py prepare "$tr" "$P/sfit" "$receipt" "$base" "$P/new" "$freeze"
python3 proper_study.py evaluate "$P/valid" "$P/laws" "$base" "$P/new" "$freeze" "$P/proper-results.json"
python3 decision_value.py "$tr" "$ev" "$P/valid" "$P/laws" "$base" "$P/new" "$freeze" "$P/value-results.json"
~~~

## 7　完整动作配对和后继决策

先处理现有媒体中的标注窗口，编码时只存储局部数值激活。下一条记录的预测不需要教师强制。推理核验在权重重载后按单条实际路径计费，使用分配与输出各自的随机数。共同事件对照分别用真实库内对应关系和无对应关系的候选库。模型版本、许可和分区与上文一致。

~~~bash
events="$P/action-set.json"
features="$P/action_features"
python3 action_inputs.py "$ANNOT" "$PANEL" "$events"
python3 action_read.py "$MEDIA" "$PANEL" "$events" "$P/action-panel" "$P/action-read.json"
python3 action_cache.py "$MODEL" "$SOURCE" "$events" "$P/action-panel" "$features" "$P/action-features.json"
python3 action_fit.py "$MODEL" "$P/activations" "$features" "$events" "$P/action_fit" "$P/action-fit.json" "$P/action-results.json"
python3 successor_fit.py "$MODEL" "$P/activations" "$features" "$events" "$P/successor_fit" "$P/successor-fit.json" "$P/successor-results.json"
python3 successor_live.py "$MODEL" "$features" "$events" "$P/successor_fit" "$P/successor-fit.json" "$P/successor-live.json"
python3 coupling_study.py "$features" "$events" "$P/coupling-fit.json" "$P/coupling-results.json"
~~~

## 8　噪声、可询问信息与递归风险

延续第 6、7 节的输入。下列各页分别给出训练、重载、评估和解析对照命令。先做[提问](CLARIFY_ZH.md)与[递归训练](RECURSION_ZH.md)，再做[误答压力](NOISE_ZH.md)。[标注迁移](TRANSFER_RISK_ZH.md)单独从第 6 节的六个起点开始。按[后继选择](SUCCESSOR_ZH.md)和[原生抽样](NATIVE_ZH.md)核验实际单路径结果。

## 9　联合重训和冷启动

使用第 3 节的 case 和第 5 节的原始输入与激活。解包目录按进程隔离。原始模型封存摘要、源码、配置和输入须全部吻合。[双机重放](REPLAY_ZH.md)的五个 runner 单独调用。

~~~bash
python3 join_setup.py "$P/case" "$P"
join=("$P" "$SOURCE/bank_01" "$MODEL" "$P/join" "$P/join-freeze.json")
python3 join_train.py "${join[@]}"
python3 join_eval.py "${join[@]}" "$P/src-eval" "$P/join-results.json"
python3 join_hard.py "${join[@]}" "$P/src-hard" "$P/join-hard.json"
python3 join_replay.py "$P" "$SOURCE" "$MODEL" "$P/join" "$P/join-freeze.json" "$P/src-replay" "$P/join-replay.json"
python3 verify_join.py
~~~

## 10　两次到达的四个输出

在第 7 节的同一环境使用 SciPy 1.17.0、单线程 NumPy，按下列 Bash 数组拆分训练和留出调用。原生回归需要当前仓库的 Rust 源、可用的本机 Rust 工具链和离线依赖。构建脚本只复制指定原生模块和所需类型，不需要全仓工具链。

~~~bash
panel="$P/action-panel"
obs=("$events" "$panel")
res=("$P/r15fit" "$P/resource-freeze.json")
fee=("$P/r15marg" "$P/marginal-freeze.json")
lock=("$P/r15lock" "$P/lock-freeze.json")
risk=("$P/z16fit" "$P/downside-freeze.json")
python3 test_resource.py
python3 downside.py
python3 resource_study.py fit "${obs[@]}" "${res[@]}"
python3 resource_study.py score "${obs[@]}" "${res[@]}" "$P/resource-results.json"
python3 marginal.py fit "${obs[@]}" "${res[@]}" "${fee[@]}"
python3 marginal.py score "${obs[@]}" "${res[@]}" "${fee[@]}" "$P/marginal-results.json"
python3 resource_lock.py fit "${obs[@]}" "${res[@]}" "${fee[@]}" "${lock[@]}"
python3 resource_lock.py score "${obs[@]}" "${res[@]}" "${fee[@]}" "${lock[@]}" "$P/lock-results.json"
python3 build_downside.py ../../../codex-rs "$P/zbuild" "$P/downside-build.json"
native=("$P/zbuild/target/release/ndu-downside" "$P/downside-build.json")
python3 downside_study.py fit "${obs[@]}" "${res[@]}" "${native[@]}" "${risk[@]}"
python3 downside_study.py score "${obs[@]}" "${res[@]}" "${native[@]}" "${risk[@]}" "$P/downside-results.json"
python3 verify_resource.py
~~~

## 11　采用既定权重评估半秒片段并核验硬预算

先用旧分区、门和权重完成拟合。新窗口按受保护时间间隔筛选，未出现新参与者。原始输入和分别保存的激活均留在授权环境。只有汇总 JSON 可以与本目录记录对比。末尾两条复核脚本分别运行穷举对照、读取本目录随源码提交的记录。

~~~bash
short=("$P/short-set.json" "$P/short-data")
python3 short_select.py "$ANNOT" "$PANEL" "$events" "$P/short-set.json"
python3 action_read.py "$MEDIA" "$PANEL" "${short[@]}" "$P/short-read.json" --short
python3 action_cache.py "$MODEL" "$SOURCE" "${short[@]}" "$P/short-encode" "$P/short-encode.json" --short
python3 short_retrieval.py "$MODEL" "$P/activations" "$features" "$events" "$P/short-encode" "$P/short-set.json" "$P/action_fit" "$P/action-fit.json" "$P/short-retrieval.json"
transfer=("${obs[@]}" "${short[@]}" "${res[@]}" "${lock[@]}" "${risk[@]}")
python3 short_resource.py "${transfer[@]}" "$P/short-results.json"
python3 grid_study.py "${transfer[@]}" "$P/grid-private.dat" "$P/grid-results.json"
python3 test_grid.py
python3 verify_short.py
~~~

## 12　前向动作、控制表与回执

接续第 7、9、10 节。使用与本目录相同的文件名和干净的私有实验目录。不要在有未封存模型的目录中重复运行 all。脚本逐阶段起新进程，并使用冻结激活和原始后缀，不需要重新训练 E64。可用 --help 查看单阶段名称和顺序。它只写入给定的私有目录，无法从公开摘要还原权重。原生执行须另备与构建记录一致的共享库。对新重训的私有记录运行结算时，使用独立的源码副本，将其同名的 fill-freeze.json 和 fill-trace.json 换成本次生成的配套摘要。不要把本地数据、生成表或单条回放记录传入版本库。

~~~bash
python3 private_stages.py all "$P" "$SOURCE" "$MODEL"
python3 forward_native.py "$DEBIT" "$P/f19-private.dat" "$P/forward-results.json"
python3 forward_native.py "$DEBIT" "$P/fs20-private.dat" "$P/stop-results.json"
python3 forward_native.py "$DEBIT" "$P/e25-private.dat" "$P/endo-results.json"
python3 native_settle.py "$DEBIT" "$SETTLE" "$P/s27-private.dat"
~~~

## 13　CREMA-D 复算

从本目录运行。计算使用 Linux CPU 双精度、Python 3、NumPy 2.3.5、SciPy 1.17.0、Torch 2.9.1+cpu 和 ffmpeg 7.1.6-0+deb13u1。阅读 [数据条款与实验边界](ACTORS.md)。准备独立的源码工作副本用于生成同名汇总。AV_CACHE 指向版本库以外的私有目录，CREMA 指向已检出指定上游提交、能读到原 LFS 指针的仓库。无需解出上游全量媒体。av_stage.py 需要本仓库可读固定的 HCSN 提交。已有同名源文件时只接受相同版本。网络不可用时可使用已按指针核验的本地原件。

~~~bash
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
: "$AV_CACHE" "$CREMA"
test -n "$AV_CACHE" && test -n "$CREMA" || exit 1
mkdir -p "$AV_CACHE"
git -C "$CREMA" rev-parse HEAD
git cat-file -e 1775ba7c931283bdecd896090a3a467d0c8bf0dd || git fetch --depth=1 origin 1775ba7c931283bdecd896090a3a467d0c8bf0dd
python3 av_stage.py
export PYTHONPATH="$AV_CACHE/hx"
python3 "$AV_CACHE/hx/clips.py"
python3 "$AV_CACHE/hx/clips.py" --followup
python3 "$AV_CACHE/hx/media.py" > "$AV_CACHE/panel-result.json"
python3 "$AV_CACHE/hx/media.py" --followup > "$AV_CACHE/extra-result.json"
python3 av_stage.py --replay > av-replay.json
python3 av_extract.py > av-prefix.json
python3 av_data.py
python3 av_fit.py
python3 av_eval.py
python3 forward_native.py "$DEBIT" "$AV_CACHE/av-private.dat" av-results.json > av-native.json
python3 "$AV_CACHE/hx/clips.py" --intensity
python3 novel_train.py
python3 novel_inputs.py
python3 novel_eval.py
python3 forward_native.py "$DEBIT" "$AV_CACHE/novel/private.dat" novel-results.json > novel-native.json
~~~

以下公开检查独立于原始数据和本机 HIA 构建。它们检查数值关系、代码摘要、表格覆盖和已提交的执行记录，不能替代对私有输入重新推理。

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for f in test_forward test_guard test_balance test_ties test_fill test_av \
  verify_forward verify_balance verify_endo verify_av verify_novel
do
  python3 "$f.py" || exit 1
done
~~~

## 14　四期执行和交付信息

接续第 13 节，仍在独立副本中操作。四期基准保留全部中间表和按阶段回放记录。时钟试验的训练边界由可行值和支撑上界共同决定，二分路径可能随数值库变化。若复算的未知区域不同，保留新的求解记录，不能把未定点当作失败或通过。

~~~bash
python3 dates_data.py
python3 dates_fit.py
python3 dates_eval.py
python3 dates_native.py "$DEBIT"
python3 dates_check_live.py "$DEBIT"
python3 dates_threshold.py
python3 clock_fit.py
python3 clock_eval.py
python3 hint_fit.py
python3 hint_eval.py
python3 noisy_fit.py
python3 noisy_eval.py
~~~

只检查本目录的公开证据，无需训练权重或媒体。建议同样限制线性代数库的并行线程数。

~~~bash
for f in test_dates verify_dates test_clock verify_clock verify_hint test_noisy verify_noisy
do
  python3 "$f.py" || exit 1
done
~~~

## 15　可训练四期生成器

沿用第 13、14 节的本地缓存、CPU 环境、HCSN 固定源码和已核准的 DEBIT 动态库。以实验目录为工作目录。运行前先保存已提交的汇总，另取干净工作副本生成新结果。重新保存的张量文件标识和秒数可能改变。每次都要以本次的冻结文件和相同模型完成评估。若只检查已提交的结果，单独运行最后一条命令即可。

~~~bash
set -e
umask 077
python3 test_joint_dates.py
python3 joint_dates_data.py
for i in 0 1 2
do
  python3 joint_dates_fit.py --worker "$i" 3
done
python3 joint_dates_fit.py
python3 joint_dates_eval.py
python3 joint_dates_check.py "$DEBIT"
python3 verify_joint_dates.py
~~~

不同 worker 的输出名互斥，可以并发。所有 worker 正常完成后才能汇总。训练不接受留出分数作为模型选择依据。

## 16　读出校准和分配起点

第 15 节已完成，按相同运行环境执行。训练任务也可以分配给不同进程。重新训练时应一并更新同一次运行的冻结记录和测试摘要。只核对已提交汇总需最后一条命令。

~~~bash
set -e
umask 077
python3 test_condition.py
for i in 0 1 2 3 4 5
do
  python3 condition_fit.py --worker "$i" 6
done
python3 condition_fit.py
python3 condition_eval.py
python3 condition_live.py "$DEBIT"
python3 verify_condition.py
~~~

## 17　生成提案与实际组合

从第 16 节的缓存和相同的上游版本继续。需上游 git 对象、ffmpeg 和经许可下载的原始文件。本地已有文件会校验后复用。新增两个面板超过 458 MB。维持原有存储边界，逐条输入和输出、私人表格及权重不进 Git。执行顺序把校准冻结放在评分前。

~~~bash
set -e
umask 077
python3 test_bank.py
python3 bank_source.py acquire cal
python3 bank_source.py extract cal
python3 bank_data.py cal
python3 bank_fit.py
python3 bank_source.py acquire outer
python3 bank_source.py extract outer
python3 bank_data.py outer
python3 bank_eval.py
python3 bank_check.py "$DEBIT"
python3 verify_bank.py
~~~

只核对公开汇总和压缩定价，可以单独运行 test_bank.py 和 verify_bank.py，无需媒体或 HCSN 权重。耗时与硬件有关。

## 18　受保护的完整神经策略

继续使用第 17 节的本地输入。首次训练、非光滑细化、冻结表和外层评分必须按序执行。只做公共检查可以运行首尾各一条 Python 命令。

~~~bash
set -e
umask 077
python3 test_reserve.py
python3 reserve_fit.py
python3 reserve_freeze.py
python3 reserve_eval.py
python3 reserve_live.py "$DEBIT"
python3 verify_reserve.py
~~~

## 19　逐人排除后再估计资本比例

沿用第 18 节的旧表和数据。先锁定所有留一人参数和比例，再对外层重放。只使用公共文件可以运行第一条和最后一条 Python 命令。

~~~bash
set -e
umask 077
python3 test_cross_mix.py
python3 cross_actor_fit.py
python3 cross_actor_mix.py
python3 cross_direction.py
python3 cross_actor_eval.py
python3 cross_actor_live.py "$DEBIT"
python3 verify_cross.py
~~~

## 20　结算后的委托

第 19 节之后，在同一环境下执行。余额的动态库使用 [room-build.json](room-build.json) 的安装、验证与产物标识。按本文件前面的 HIA 工具流程导入 [room.hia](room.hia)、下列 58 个工作负载、现有 objective.json 及调用数 174 的费用文件，入口名 room。以经核对的实际动态库路径设置 ROOM。公开文件检查需要 NumPy、SciPy 和 CPU Torch，包含 test_after、test_after_paths、verify_after 三项。所有重拟合缓存按源及训练记录绑定。

~~~bash
set -e
umask 077
python3 room.py > "$AV_CACHE/room-workload.json"
sed 's/1260/174/' cost.json > "$AV_CACHE/room-cost.json"
python3 native_room.py "$ROOM" "$DEBIT"
python3 test_after.py
python3 test_after_paths.py
python3 after_fit.py
python3 after_mix.py
python3 after_eval.py
python3 after_live.py "$DEBIT" "$ROOM"
python3 after_ledger.py
python3 verify_after.py
~~~

## 21　同宽再发行与条件增量

在第 17 节的环境中保留原 HCSN 模块。另从私有仓库 5a91afbe305821231e6d6733a0f595845a07d772 的 tools/hcsn/hx_strip_20261224 仅取 roll_cell.py、killed.py、strip.py 到独立目录 ROLLSRC。后两个文件与第 17 节版本相同。以下命令在 Bash 下使用六个并行进程，每个进程一个 CPU 线程。verify_roll 和 verify_conditional 只读已提交的文件。单独重跑导数和训练时使用独立副本。

~~~bash
set -e
umask 077
export PYTHONPATH="$ROLLSRC:$PYTHONPATH" OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
run_paired_fits() {
  local script="$1" worker pid
  local -a children=()
  for worker in 0 1 2 3 4 5
  do
    python3 "$script" --worker "$worker" 6 &
    children+=($!)
  done
  for pid in "${children[@]}"
  do
    wait "$pid"
  done
  python3 "$script"
}
python3 test_roll_bank.py
run_paired_fits roll_fit.py
python3 roll_eval.py
python3 roll_live.py "$DEBIT"
python3 verify_roll.py
python3 test_conditional_roll.py
run_paired_fits conditional_fit.py
python3 conditional_eval.py
python3 conditional_eval.py "$DEBIT"
python3 verify_conditional.py
~~~

## 22　顺序文字与真实观众投票

沿用第 17、21 节的 CREMA 仓库、AV_CACHE、ROLLSRC、单线程设置、run_paired_fits 函数和实际 DEBIT 动态库。训练前缀档案与两份 bank 档案均须保留。下列程序只读取已公开的票数汇总和投票汇总表，不读取逐人响应。原始及衍生样本和拟合权重均在仓库外。完整重放要为每个模型的私有前缀与实付记录预留约 2 GiB。verify_audience 和 verify_joint_votes 可以只用已提交的文件独立运行。

~~~bash
set -e
umask 077
python3 test_audience.py
python3 audience_data.py train
python3 audience_bank.py train
python3 audience_allocate.py
run_paired_fits audience_fit.py
for stage in cal outer
do
  python3 audience_data.py "$stage"
  python3 audience_bank.py "$stage"
done
python3 audience_eval.py
python3 audience_live.py "$DEBIT"
python3 test_audience_transport.py
python3 audience_coupling.py
python3 verify_audience.py
python3 test_joint_votes.py
python3 joint_votes_fit.py
python3 joint_votes_eval.py
python3 joint_votes_live.py "$DEBIT"
python3 verify_joint_votes.py
~~~

## 23　资本乘加

复用第 2 节的 cost.json 与 objective.json。对 weighted、portion、quarter 分别运行同名 Python 文件生成工作负载。按顺序将费用文件的 1260 换为 615、450、342，按原工具流程重新构建同名 HIA 源。前两份保留失败状态，实验未使用这两份机器码。仅在 quarter 的三项验证及产物摘要均吻合后，设置 QUARTER 为实际动态库路径。DEBIT 沿用前节。公开核对仅需前一行。

~~~
python3 verify_quarter.py
python3 native_quarter.py "$QUARTER" "$DEBIT"
~~~

## 24　主动交付和字符一致

先完成第 21 节的实付路径。按第 23 节流程构建 [stable.hia](stable.hia)，用 stable.py 的 136 组输入与 408 次费用文件，将绑定产物设为 STABLE。公开检查使用 test_exit、test_stable、verify_exit、verify_stable。运行时计数为真实调用，时间会变化。若从头重新产生带时间字段的记录，其摘要和依赖这个摘要的后续记录也会改变，需要按顺序重新生成这些记录。

~~~
python3 test_exit.py
python3 test_stable.py
python3 exit_fit.py
python3 exit_eval.py
python3 exit_live.py "$DEBIT"
python3 exit_swap.py
python3 verify_exit.py
python3 guarded_vote_fit.py
python3 stable_eval.py
python3 stable_live.py "$DEBIT" "$STABLE"
python3 verify_stable.py
~~~

## 25　变化的递归风险

完成第 21、24 节后，先做校准再做外层配对。test_nested、test_band 和 verify_nested 可在没有录制的情况下复核。

~~~
python3 test_nested.py
python3 test_band.py
python3 nested_fit.py
python3 nested_eval.py
python3 nested_pairs.py
python3 verify_nested.py
~~~

## 26　用户构成和评分时间

继第 25 节，以原有付费路径和同一个外层评分集运行。公开核对为 test_clock_game 和 verify_clock_game。

~~~
python3 test_clock_game.py
python3 viewer_clock_fit.py
python3 viewer_clock_eval.py
python3 verify_clock_game.py
~~~

## 27　双侧神经元和直接交付训练

接第 21 节已备好的私有训练缓存、PyTorch 环境和核验过的 DEBIT。第 25、26 节的源码用于定价。公开检查为 test_bilateral 和 verify_bilateral，前者还要能导入第 20 节所固定的物理表与 PyTorch。训练采用六路进程，所有进程完成后再冻结。缓存按权重、源和任务一起校验。

~~~
python3 test_bilateral.py
pids=()
for w in 0 1 2 3 4 5; do
    python3 bilateral_fit.py --worker "$w" 6 > "$AV_CACHE/bilateral-$w.log" 2>&1 &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid" || exit 1; done
python3 bilateral_fit.py
python3 bilateral_live.py "$DEBIT" cal
python3 bilateral_stop.py
python3 bilateral_live.py "$DEBIT" outer
python3 bilateral_eval.py
python3 bilateral_execute.py "$DEBIT"
python3 verify_bilateral.py
~~~

## 28　水平依赖的条件风险

接第 27 节完整的校准和外层轨迹。第一个和最后一个命令可不带录制执行。拟合输出的约束误差和停止规则可由独立的有限递推抽样核对。

~~~
python3 test_level.py
python3 level_fit.py
AV_CACHE=$(realpath "$AV_CACHE") && export AV_CACHE
( staging=$(mktemp -d) && cp -a ./. "$staging/" && cp historical_bilateral/level_eval.py "$staging/" && cd "$staging" && python3 level_eval.py && cp level-results.json "$OLDPWD/" )
python3 verify_level.py
~~~

## 29　两期扩散与四路原生分配

归档的表可以只用 Python 标准库在 Linux 上验证。下列两次复算使用五个进程、192 位二进制小数的整数区间、65,536 格和确定性尾部上界。第一个程序重写 signal-exact.json，第二个程序重写 signal-quadratic.json。在干净的临时副本中与归档文件逐字节比较。

~~~
python3 signal_exact.py
python3 signal_quadratic.py
~~~

快速核对与数值求解器测试需要 NumPy 和 SciPy，不需要媒体、权重、HIA 安装或其他分支。

~~~
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 test_signal.py
python3 verify_signal.py
~~~

重做候选和原生记录时，沿用第 2 节的目标文件和构建顺序。用 spread.py 的标准输出作为工作负载，cost.json 的预期调用数改为 1152。使用 spread.hia 生成共享库。检查 Core、编码与降低三个结果以及产物摘要后将 SPREAD 设为本机对应产物路径。未通过时不要加载。候选优化的浮点末位可能随环境变化，重新生成的表须与同一次原生记录逐行吻合。原归档的整数核对不依赖再次拟合。

~~~
python3 signal_run.py
python3 native_spread.py "$SPREAD"
python3 signal_table.py
python3 signal_exact.py
python3 signal_quadratic.py
python3 verify_signal.py
~~~

## 30　跨语料复核

先完成第 27 节。另用空的私有临时目录 RAV_ROOT。保持 AV_CACHE、ROLLSRC、DEBIT、单线程和指定依赖。须满足 [RAVDESS 的非商业研究许可和署名条件](RAV_TRANSFER.md)，只读取官方 Video_Speech 语音表演，累计约 13.36 GB。FFmpeg 7.1.6。两个并行读取器在每位演员处理完后移除自己的下载包，保存约 30 MiB 的私有特征。本仓不提供原始媒体。每包支持续读，失败时复用同一目录执行。test_rav_metric 和 verify_rav 不需要下载数据。

~~~
mkdir -p "$RAV_ROOT"
python3 test_rav_metric.py
python3 rav_reader.py --workers 2
python3 rav_eval.py "$DEBIT"
python3 verify_rav.py
~~~

## 31　重配和条件偏好

保持第 27、30 节全部输入和 x86-64 原生库。test_rebalance 与 test_bounded 无需媒体，仍需设置第 20、21 节导入路径和 PyTorch。仅核验汇总时可单独执行 verify_rebalance、verify_bounded，二者仅用标准库。拟合与原生运行记录有实测秒数，重跑时依次刷新对应依赖，比较数值及控制决定。为避免把新旧记录混用，建议在独立副本中执行。

~~~
python3 test_rebalance.py
python3 rebalance_stream.py "$DEBIT" cal
python3 rebalance_fit.py
python3 rebalance_stream.py "$DEBIT" outer
for stage in cal outer rav0 rav1; do python3 rebalance_live.py "$DEBIT" "$stage" || exit 1; done
python3 rebalance_eval.py
python3 rebalance_explain.py
python3 verify_rebalance.py
python3 test_bounded.py
python3 bounded_market.py
python3 bounded_live.py "$DEBIT"
python3 bounded_eval.py
python3 verify_bounded.py
~~~

## 32　独立英文

使用第 31 节的 Python 环境、CREMA 源码索引及外部算子依赖。另将 [EWT r2.16](https://github.com/UniversalDependencies/UD_English-EWT/tree/r2.16) 三个原版 en_ewt-ud-*.conllu 文件置于私有 EWT_ROOT 下，将该绝对路径导出为环境变量。目录还将写入本地模型与预测，避免与源码同目录。文件对象和切分统计随 ewt-data.json 固定。单独运行 verify_ewt 只需标准库。拟合记录含机器时间，重跑须顺序刷新下游文件。

~~~
python3 ewt_data.py
python3 test_ewt.py
python3 ewt_count.py
python3 ewt_fit.py
python3 ewt_eval.py
python3 verify_ewt.py
~~~

## 33　固定持仓的七种提案

保留第 31、32 节的私有源和模型缓存。独立汇总核验 verify_fallback 仅用 Python 标准库。重新拟合英语混合和实付计量时，从同一套本地来源依次执行。

~~~
python3 test_fallback.py
python3 ewt_blend.py
python3 fallback_offer.py
python3 fallback_live.py "$DEBIT"
python3 fallback_eval.py
python3 verify_fallback.py
~~~

## 34　GRID 语音、时钟与零样本交付

先保留第 33 节的缓存和动态库。给 GRID_ROOT 指定新的绝对路径。以下使用 bash、curl 和 FFmpeg 7.1.6。GRID_AUDIO 与 GRID_SYNC 缺省均为 GRID_ROOT。源为[官方 3625687 版](https://doi.org/10.5281/zenodo.3625687)，许可及处理见[数据说明](SPOKEN_ZH.md)。公开核验只要标准库与仓内文件。重读数据要按顺序重建下游，首次下载整个面板保留约 18 GiB 余量，原始媒体与逐条结果均留在专用的私有工作目录。

~~~
python3 verify_spoken.py
python3 verify_spoken_rate.py
umask 077
python3 test_spoken.py
python3 test_spoken_rate.py
python3 spoken_source.py alignments.zip audio_25k.zip s1.zip s9.zip s4.zip
python3 spoken_text.py
python3 spoken_sync.py
python3 spoken_energy.py
python3 spoken_video.py 3 {1..20}
python3 spoken_decode_check.py 1
python3 spoken_decode_check.py 4
python3 spoken_prefix.py {1..20}
python3 spoken_panel.py train
python3 spoken_offers.py train
python3 spoken_run.py train "$DEBIT" 4
python3 spoken_summary.py train
for part in grammar train; do
  python3 spoken_ceiling.py "$part" || exit 1
  python3 spoken_rate.py "$part" || exit 1
done
python3 spoken_video.py 3 {22..25}
python3 spoken_prefix.py {22..25}
python3 spoken_panel.py dev
python3 verify_spoken.py
python3 verify_spoken_rate.py
~~~

空间有限时可逐个视频包处理。仅在专用暂存目录内用 GRID_DISCARD=1，视频程序成功后会移除相应下载包，复核拒收记录时可能重新下载。截断进程的末尾退出状态可能随读缓冲改变。保留首次诊断报告，用重复解码的可见字节与实际覆盖判断接纳。重新运行后用同批文件重建指纹。

## 35　合法后缀与 54 次训练

保留前述 GRID_ROOT、物理表、单线程 PyTorch CPU。留出组只建数据档案。训练使用 5 个进程，评分 4 个，全部适配本实验的 Linux fork 环境。公开汇总核验为 verify_syntax。

~~~
python3 spoken_video.py 3 {26..34}
python3 spoken_prefix.py {26..34}
python3 spoken_panel.py test
python3 test_syntax.py
python3 syntax_eval.py baseline dev
python3 syntax_fit.py
python3 syntax_eval.py evaluate dev
python3 syntax_compare.py
python3 verify_syntax.py
~~~

## 36　随前缀结算持仓

先完成第 35 节并保留三种主体所有种子的拟合结果。使用前述实际的 DEBIT 动态库。逐笔付款、实际交付和按照同一策略重新展开的整条路径进行交叉核对。详细汇总核验为 verify_filtered。LP 双对偶支持使用双精度并复算可行价格。

~~~
python3 filtered_data.py
python3 test_filtered.py
python3 filtered_solve.py
python3 filtered_live.py dev "$DEBIT"
python3 filtered_eval.py dev
python3 verify_filtered.py
~~~

## 37　加权最坏损失与整数修正

保持第 36 节四人调参的同一数据、模型与计划。公开整数检查用标准库。合成检查需要 PyTorch 与上述算子来源。保留首次尚未达到容差的结果再做整数修正。

~~~
python3 test_shield.py
python3 shield_fit.py
python3 shield_round.py
python3 shield_live.py dev "$DEBIT"
python3 verify_shield.py
~~~

## 38　匿名汇总特征与等额分配

使用前述 GRID_ROOT 的训练、调参缓存，指纹见各次的 source 记录。公开资料采用 Cooke 等人 [GRID](https://doi.org/10.5281/zenodo.3625687) 的 CC BY 4.0 许可。所有打包脚本只写入私有数据目录。公开检查在当前目录执行。

~~~
python3 verify_pooled.py
python3 verify_pooled_feedback.py
python3 verify_timing_value.py
~~~

在新的工作副本和私有暂存目录复跑时保留三次原始回执、评分和程序摘要用于比对。先构造 pooled_public.py，再接入反馈和等额求值部分。构造脚本会在工作副本重写各自的 source 记录，逐项比对程序和数据指纹。

~~~
python3 pooled_data.py
python3 pooled_prepare.py
python3 timing_prepare.py
~~~

前两个程序各自放在独立空目录，由授权的 T4 运行环境调用。分别运行 python3 pooled_public.py 和 python3 pooled_feedback_public.py，结果都以排他创建方式写至各自的 results.json。收集后比对相同数组摘要、训练批次哈希、设备、参数和统计量。保持私有运行文件在授权环境内。第三次运行没有 GPU 成果，在新的工作副本将原 timing-cpu.json 另行留存，再用 python3 timing_cpu.py 调用上述 timing_public.py。两条本地求值路径在同一权重上比较。重跑会改变时间、运行时回执或舍入差异。原始文件和新运行分开保存。

## 39　全维度交换、观测设计与保护分流

接第 37 节的完整术语表、训练缓存与单线程运行环境。预先保留原版 GRID_ROOT 数据及上述 DEBIT。按前述 HIA 直接生成流程使用 circulate.hia 和 python3 circulate.py 的 500 例输出，成本预期 1,500 次，三个 claims、相同 profiles 及 ELF 摘要见 circulate-build.json。将复核后的动态库绝对路径设为 CIRCULATE。以下命令写入新的工作副本及私有数据目录。原记录单独保留。依赖的源码和训练时长会参与摘要，独立重跑时须将所有后续步骤绑定到同一组新记录。

~~~
python3 native_circulate.py "$CIRCULATE"
python3 test_exchange.py
python3 test_exchange_book.py "$DEBIT" "$CIRCULATE"
python3 exchange_fit.py
python3 exchange_live.py dev "$DEBIT" "$CIRCULATE"
python3 exchange_eval.py dev
python3 exchange_margins.py dev
python3 verify_exchange.py
python3 vintage.py write
python3 vintage_eval.py "$DEBIT"
python3 verify_vintage.py
python3 test_switching.py
python3 switching_fit.py
python3 switching_live.py dev "$DEBIT" "$CIRCULATE"
python3 switching_eval.py dev
python3 switching_bound.py
python3 verify_switching.py
~~~

只读复核需要标准库的 verify_exchange.py、verify_vintage.py 和 verify_switching.py。另可用 python3 vintage.py 重算整数表。全部以本实验目录为当前目录。原始模型及逐条记录均未提交。

## 40　重启边界价格

按第 39 节完成原始交换，保留相同的 GRID_ROOT、两个已核验动态库和 PYTHONPATH。按 [boundary_model.py](boundary_model.py) 中 COMMIT 固定的仓库版本，在 tools/hcsn/hx_strip_20261224 下取出 CONTRACT 所列七件到一个新目录 RESTARTSRC。其余同名依赖保持原值。需要可编译 C++ 的本机工具链。复用已下载的录制，不要将它们或模型上传到代码库。

~~~bash
export PYTHONPATH="$RESTARTSRC:$PYTHONPATH"
python3 test_boundary.py
python3 boundary_fit.py
python3 boundary_live.py dev "$DEBIT" "$CIRCULATE"
python3 boundary_eval.py dev
python3 boundary_precision.py
python3 verify_boundary.py
~~~

固定批次和权重的对照需要相同的原版价格表、包版本和单线程环境。时长独立计量。verify_boundary.py 的汇总复核只需标准库。

## 41　复核后续工作时先区分两种输入

本节以后的公开核对命令可以在从 Git 解出的本目录运行。下述完整重训、逐条重放和构建命令需要本地授权的原数据、原权重、原安装或对应私有缓存。公开记录只保留汇总、订单、摘要和构建回执。独立解包的核对不会重做所有付费运行。使用同一 Linux CPU 环境，Python 3.12、NumPy 2.3.5、SciPy 1.17、PyTorch 2.9.1 CPU。新重放应在单独副本进行，为以排他创建方式写出的文件留空路径。需要按顺序传播新的训练与计时摘要，不能把另一轮的哈希或云作业回执直接套给新运行。

~~~bash
set -euo pipefail
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for check in test_cushion test_cone test_tree_risk test_tree_policy test_tree_safe \
  verify_tower tower_attribution verify_tree_ledger test_tree_exit verify_tree_exit \
  verify_paid verify_fluid test_fluid verify_separation test_fluid_interval \
  test_two_pair verify_word verify_directions verify_anchor verify_offer test_offer \
  verify_two verify_oracle test_oracle_offers test_mixture verify_mixture \
  verify_mixture_shift verify_motion verify_provider verify_refine test_optional \
  verify_optional test_demand verify_demand verify_sense test_tariff verify_tariff \
  test_blend verify_blend test_ticks verify_ticks test_filtration verify_filtration \
  verify_splice verify_dispatch
do
  python3 "$check.py"
done
python3 verify_word_native.py split
python3 verify_nine.py test
python3 -c 'import verify_filtered,verify_shield;verify_filtered.verify("test");verify_shield.verify("test")'
for check in verify_exchange verify_switching verify_boundary verify_cushion
do
  python3 "$check.py" test
done
~~~

仅用本节的命令核对[九人检验](NINE_ZH.md)已经公开的汇总。原始执行用第 40 节的环境，先运行 cushion_fit.py、cushion_live.py dev "$DEBIT" "$CIRCULATE"、cone_run.py，再依次传入 forecast、filtered、exchange、value、gates、messages、decide 作为 bash nine_test.sh 的唯一参数。该脚本前后都检查 150 个锁定文件。新研究不重新选择这组检验的观察时点或策略。

## 42　固定树、原生计费和提前交付

沿用 GRID_ROOT 和第 39 节依赖，保留生成的 pooled_public.py。所有带名称的大写动态库变量指向对应小写名称的已核验共享库的绝对路径。按前文 HIA 流程和对应的 -build.json 核对 profiles、源、工作负载、成本和机器码。DECISION 对应 decision，重计费的实际执行用 PRORATE 和 QUARTER，原 rebill 未通过的记录保留。tree_cpu.py 是以归档的未派发状态在 CPU 严格复算的入口，输出私有 tree-final.pt。

~~~bash
python3 tree_pack.py
python3 tree_cpu.py
python3 tree_policy.py
python3 tree_policy_eval.py
python3 tree_safe.py
python3 tree_safe_eval.py
python3 tree_reserve.py
python3 native_prefix.py "$DECISION"
python3 tree_ledger.py "$PRORATE" "$DEBIT" "$QUARTER"
python3 tree_exit.py "$DECISION"
python3 tree_exit_eval.py
export PAID_HOME="$(mktemp -d)/export"
python3 paid_export.py "$PRORATE" "$DEBIT" "$QUARTER"
python3 paid_inputs.py
python3 paid_run.py
python3 paid_score.py
~~~

## 43　连续、整数和多供应模型

单个比例与独立比例各有自己的定价结果。临时目录只用于中间状态。中断和重启的 31 例使用同一批已登记的问题编号。level_resume.py 读取保留的 level-partial.json，不把早期失败的数值当完整上界。第 28 节另有一个同名早期入口，已按原摘要分开存放。

~~~bash
python3 fluid_fit.py
python3 fluid_bound.py
python3 fluid_eval.py
python3 fluid_separate.py
python3 fluid_dual.py
python3 fluid_enclose.py
python3 two_pair.py
python3 two_separate.py
python3 two_eval.py
for mode in single split
do
  python3 word_bound.py "$mode"
  python3 word_native.py "$mode" "$SHRINK" "$PRORATE" "$DEBIT" "$QUARTER"
done
python3 mixture.py
python3 mixture_level.py
python3 mixture_interval.py
python3 mixture_eval.py
python3 level_eval.py
python3 mixture_shift.py
export PURCHASE_PARTS="$(mktemp -d)"
export REFINE_PARTS="$(mktemp -d)"
python3 provider.py
python3 provider_eval.py "$ALLOT" "$SHRINK" "$PRORATE" "$DEBIT" "$QUARTER"
python3 provider_refine.py
python3 level_resume.py
~~~

## 44　完整编码器、原始提案和两次混合

接第 9 节原始 SOURCE、MODEL、join-freeze.json 和 join-weights1/fixed_update.pt。以单独的私有工作目录 P 作当前目录，放入本目录各脚本及其依赖，勿让本段改动第 9 节的源码副本。仅在该副本应用历史导入差异，核对与原始全参数回放相同的 join_base.py。工作目录须有完整模型梯度和激活的可用空间。四个神经来源按 base、F、B、R 排列。

~~~bash
cd "$P"
patch -s --fuzz=0 -o - join_base.py < tower-join.patch > join-tower.py
echo '12b4a9f29bf140f52c61ba0c0664b38a4b0f65e20ccda7e06c81fd825841b3a9  join-tower.py' | sha256sum --check
mv join-tower.py join_base.py
base=("$P" "$SOURCE" "$MODEL")
python3 tower.py "${base[@]}" "$P/first-src" "$P/tower-first.json"
python3 tower_batch.py "${base[@]}" "$P/aggregate-src" "$P/tower-gradient.pt" "$P/tower-aggregate.json"
python3 tower_step.py "${base[@]}" "$P/search-src" "$P/tower-gradient.pt" "$P/tower-aggregate.json" "$P/tower-search-points" "$P/tower-search.json"
python3 tower_eval.py "${base[@]}" "$P/eval-src" "$P/tower-gradient.pt" "$P/tower-aggregate.json" "$P/tower-search.json" "$P/tower-evaluation.json"
python3 tower_budget.py "${base[@]}" "$P/budget-src" "$P/tower-gradient.pt" "$P/tower-budget.pt" "$P/tower-budget-gradient.json"
for phase in training evaluation
do
  python3 tower_directions.py "${base[@]}" "$P/dir-$phase" "$phase"
  python3 anchor_fixed.py "${base[@]}" "$P/anchor-$phase" "$phase"
  python3 offer_data.py "${base[@]}" "$P/offer-$phase" "$phase"
  python3 offer.py "$P" "$phase"
  python3 blend_bank.py "${base[@]}" "$P/blend-$phase" "$phase"
  python3 blend.py "$P" "$phase"
  python3 ticks.py "$P" "$phase"
done
python3 oracle_offers.py "$P"
~~~

每个方法先冻结训练输出，再复评。上述循环按依赖排列。原始运行中先对一个方法完成两组，再增加下一个方法。保留的主干梯度、条件状态、价格行和整数残差只存在于私有目录。上游提供的权重、媒体、参与者和逐条标签都未包含在远端目录。

## 45　观测、训练、路由和内容分配

回到第 42 节的独立 GRID 环境。先用 motion_pack.py 在 GRID_ROOT 构建 motion_public.py。原计算在受控 Colab T4 上执行该私有离线程序。保存其 weights.pt 为 GRID_ROOT 下的 motion-weights.pt，结果 results.json 为本目录的 motion-training.json。计算来源另见 motion-compute.json，程序摘要与模型指纹必须匹配。后续 demand 的原云请求未观察到分配，采用 CPU 的四模型分块。以下步骤使用本机 CPU 和当前数据缓存，不会向云端发起作业。

~~~bash
python3 motion_eval.py
python3 optional_motion.py
python3 optional_eval.py
python3 demand_pack.py
export DEMAND_PARTS="$(mktemp -d)"
python3 demand_cpu.py --smoke
python3 demand_cpu.py
python3 demand_plans.py
python3 demand_eval.py
python3 tariff.py
python3 tariff_eval.py
python3 filtration.py
python3 filtration_eval.py
python3 splice.py
python3 splice_eval.py
~~~

训练后分别冻结 demand-plans、tariff-plans、filtration-orders、splice-orders，再执行自己的复评。续跑仅接受与同一来源及起始参数匹配的中间块。新一轮任何人群调整都不能修改先前封存的采用决定。用于验收的小例、负结果与公共复算见第 41 节。

## 46　HIA 的实际读取和备用提案

按 sense-build.json 和 dispatch-build.json 的记录用相同编译与后端配置，分别以 sense.hia、dispatch.hia 为源。工作负载为 python3 sense.py 和 python3 dispatch.py 的完整输出，目标同 objective.json。对 cost.json 的 expected_invocations 分别使用字符串 1512 与 1536。先检查源码准入，再对发出的共享库检查编码与降低过程。绑定时对实际文件核验。将 SENSE、DISPATCH 指向两件已验证共享库的绝对路径。数据准备和离线评分需要相同 GRID_ROOT 与 CPU 张量环境。受控执行部分只需相应的暂存目录、程序、环境与本地库。

~~~bash
export SENSE_HOME="$(mktemp -d)"
python3 sense_prepare.py
python3 sense_live.py "$SENSE_HOME" "$SENSE" early
python3 sense_live.py "$SENSE_HOME" "$SENSE" full
python3 sense_score.py single
export BATCH_HOME="$(mktemp -d)"
cp -a "$SENSE_HOME/free" "$BATCH_HOME/"
python3 sense_batch.py "$BATCH_HOME" "$SENSE" early
python3 sense_batch.py "$BATCH_HOME" "$SENSE" full
SENSE_HOME="$BATCH_HOME" python3 sense_score.py batch
export TABLE_HOME="$(mktemp -d)/pack"
python3 dispatch_table.py
python3 dispatch_run.py "$SENSE" "$DISPATCH"
python3 dispatch_miss.py
python3 dispatch_cost.py "$SENSE" "$DISPATCH"
~~~

第一次单行运行的微小差异和缺失行的批量误差都必须保留。dispatch_run.py 是原始的正常命中检验，四组记录中没有请求缺失的备用行。主动移除一行后的修正入口在 dispatch_cost.py 中。对只读归档可用 python3 verify_dispatch.py 核验分支计数和整数端点，不需要原始数据。

## 47　同样提供付费缓存的对照

在第 46 节同一暂存环境依次运行下列命令。补表仅使用训练粗历史和两位符号的有限集合。实际核对时重新读取批准的测量值。

~~~bash
python3 dispatch_memo.py "$SENSE" "$DISPATCH"
python3 dispatch_index.py "$SENSE" "$DISPATCH"
python3 dispatch_closure.py "$SENSE" "$DISPATCH"
python3 verify_dispatch_cost.py
python3 verify_memo.py
python3 verify_index.py
python3 verify_closure.py
~~~

[公开复算入口](public_replay.sh)在临时副本编译 Python、运行归档检查和小例，最后重建两个信号文件做字节比较。以 bash public_replay.sh 启动。AV_CACHE 下需有本机的 cpu、hx、rollsrc 和 restartsrc 依赖目录，参见上文。可只准备这些依赖，无需把音视频和真实权重加入归档。临时目录单独建立，检查结束自动清理。该流程不提交计算任务，也不修改任何线上服务。

## 48　偏好信息定价

只需要公开归档中的两种整数上界、原始复评分数和 Python 标准库。只读复核用 python3 verify_elicit.py，含小例穷举和完全揭示时的平段核对。重新生成时在新副本中为 elicit-orders.json 和 elicit-results.json 留空输出位置，依次运行 python3 elicit.py 和 python3 elicit_eval.py。
