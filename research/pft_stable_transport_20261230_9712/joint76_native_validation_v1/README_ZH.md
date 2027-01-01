# 联合 76 约束候选的原生验证入口 V1

状态：source-only。没有 import 新源、执行检查器、解码 NPZ、加载模型、前向、安装、下载、云任务或 CI。旧未知作业身份不变。本包提供一次候选验证的可审源码，不表示当前输入资产或运行环境齐备。

## 1. 要补齐的实测证据

此前一次精确 Schur 扩展已生成同一父模型的 3×128 联合解；随后单次存储后处理生成 1536 B F32 rows，SHA256 为 3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7。存储计算记录 384 次取整、228 个严格残差中精确零的个数为 0，但两个保护组共 192 个坐标差均不超过 1/5000。这些是固定隐藏特征下的精确算术结果，尚不能代替实际模型最后一层的 F32 内积、全词表 logits、真实递归生成和 EOS。

本次只安装这份已存在的候选。不得调用旧 run_kl_comparison.perform；不得重新求解、构造候选或取整；不得重新运行父模型或旧候选基线。11 份既有文件逐字复用，具体身份见 SOURCE_REUSE_V1.json。只有五个既有辅助模块被 import；旧主 runner 与 kl_metadata 是来源证据，不被调用。

## 2. 四阶段与真实门

| 旧 evaluator 内部标签 | 本次含义 | 最大前向 | 最大输入位置 |
| --- | --- | ---: | ---: |
| kl_teacher | 联合候选的 12 个目标前缀 | 12 | 120 |
| kl_protect | 联合候选的旧 32 条开发保护 | 32 | 210 |
| kl_new32 | 联合候选的已暴露 32 条开发保护 | 32 | 230 |
| kl_free | 4 条由实际 argmax 递归的生成链 | 12 | 120 |
| 合计 | 一份预先固定候选 | 88 | 680 |

目标序列各 3 个 token，末 token 为 EOS=0。teacher 门检查与父模型相同的隐藏特征字节、完整未编辑 logits 的 SHA，以及完整词表真实 target−best-other margin≥1。两组保护分别检查完整未编辑 logits 位身份、三个编辑坐标的精确 dyadic 最大差≤1/5000，以及全词表 argmax 不变。

旧保护组沿用已固定 capsule 的三个原生 logit 值和完整 outside SHA；新 32 条必须读取旧实际 PARENT_NEW32.npz 的真实父 logits/hidden/call_ids，逐数组及逐行记录核对。不能由近似 KL 或已编辑 logits 反推基线。其原归档与成员身份列在 PROTOCOL_V1.json。输入 NPZ 只解码一次、恰三数组；不是旧模型前向或旧审计重跑，仍计本次 I/O、解码、有限性检查和内存成本。

free 阶段使用真实 argmax 作为下一输入；偏离原目标前缀时，不套用另一前缀的 cached hidden。每条最多 3 次，EOS 可提前停止。因此失败样本可能实际少于 88 次；不能填成 88 次“已处理”。旧 evaluator 的 processed_token_positions 字段实为调用前预留，本 driver 同时提供 reserved / invoked / returned / validated 四种位置数；都不是硬件 FLOP 计数。

四条科学门全部通过才标 scientific_gates_passed=true。完整运行且门为 false 是可保留的科学负结果，使用 completed_with_failed_scientific_gates；资源、身份、输出、加载或清理失败不属于完成结果。严格加载 attempt=1/completed=0 不能推出没有部分 tensor 被复制。

## 3. 固定输入与来源闭环

PROTOCOL_V1.json 固定九个文件的精确 bytes/SHA。总输入 35,276,036 B：

- 原 checkpoint：28,143,920 B，SHA256 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1。
- 旧 CAPSULE.json / CAPSULE_DATA.bin，旧完整 RESULTS / OPERATOR。
- 原 PARENT_NEW32.npz：6,456,106 B，SHA256 1d771654b9207b8e17618354ee55a37243167324dc8c0dd7f64f20110da6e112。
- 本次已存储的候选 rows，以及其 R1 storage receipt / outer terminal receipt。

INPUT_PATHS.template.json 的 null 不是可执行请求。Root 必须给九个已有原件的 canonical absolute path，并冻结实际路径 JSON 的 SHA。运行时不得修改 protocol pins。旧全 31,448,929 B 结果 ZIP 不作为新的计算输入；找回后可由外部只读提取其精确成员，记录提取成本。本入口不会下载或自己搜索缺失文件。

所有九个输入先逐字节校验，才 import NumPy/Torch/Transformers、解码 NPZ或实例化模型。checkpoint 校验读属于实际输入读取，不能写成“未访问权重文件”；此阶段模型初始化/strict load 仍为零。缺失输入立即失败，报告正在验证的输入名及已发生 I/O。

metadata 门继续核 11 个复用源与旧真实 source_before、76 个父状态记录、旧 native completed/parent restored、storage completed/前后 source/对应候选输出，以及 storage 的 Schur witness pin。同一原始 token 序列、protect→target 来源、EOS、76 个唯一前缀和 120/210/230 位置预算都在导入模型前核对。

模型只按固定 config 构造一次，单个 safetensors.load_file，原 helper 的全部 key/shape/dtype/唯一 head rename 门及一次 strict=True 保持。使用实际 get_output_embeddings()、注册 lm_head.weight、CPU/F32/eager/no-cache/一线程。实际软件身份必须逐值等于旧 SOFTWARE_LOCK；仅观察到另一个本地版本不算资格迁移。

父完整 head SHA、三个原行及全部 76 个 state 字段必须匹配。安装后验证完整 head 等于父 head 的指定三行替换，其他 75 个字段不变；前向结束再次验证全部状态。finally 复制父 head 并复核 76 字段。复制返回计数与 parent_restored_bitwise 分开。

这些门不等于对整个第三方环境、原 checkpoint header parser 或所有未访问 tensor 逐值做了新独立证明。沿用的 loader 本身只作 schema/identity/copy 门；其政策明确没有全状态 finite 扫描或独立重复 header-key 解析。

## 4. 资源、失败与产物

一个 stdlib outer、一次 Popen、一个 native child，无自动重试。

- child：CPU soft/hard 450/460 s，wall 480 s，AS 8 GiB，单 CPU affinity、nice≥15、CORE=0、NOFILE≤128、FSIZE≤32 MiB。
- parent：CPU 500/510 s、AS 8 GiB、550 s alarm；首次 Popen 前开始子 wall 计时，wait4 返回终态后再检查 deadline；finally 使用原 qualified cleanup 的 5 s bounded reap。
- 同一正常 CPU600 profile 是后续选定路线时的总上限，本包没有发出 plan/execute。进程 AS 不是 RSS 限额，也不隐去模型/库初始化成本。
- stdout≤262144 B、stderr≤1048576 B、metadata≤1572864 B、全部已保留产物≤24 MiB，最多 24 文件。
- OS 的 per-file cap 是 32 MiB；更小文件/总量限额由≤50 ms 的轮询及最终 admission 检查。若写入越界，保留失败事实，不能声称从未瞬时超过较小上限。

四个 stage NPZ 仅含 call_ids、hidden、full logits：最多 88×(8+128×4+50304×4)=17,752,768 B 原始 payload；每档 NPY/ZIP overhead 沿既有 helper≤698 B，总 NPZ 上界17,755,560 B。24 MiB还容纳 events、完整结果/加载 schema、异常与外层日志；不能只报选中三列或忽略输入 NPZ 的成本。

父端保留 INTENT、stdout/stderr、完整逐文件 SHA、child result和 whole-child wait4 user/system/RSS；parent自身成本另列，不相加冒充单个进程 RSS。成功/失败都收取已有部分文件。Popen attempted 但没有返回 handle 时 terminal/cost 为 unknown，不能当作零工作，不能重试。没有确认终态的执行不得记 completed。

普通异常可保留完整受限 exception 文本及 traceback，含原长度/SHA和截断标记；这是私有原件。硬杀、进程资源耗尽、不可恢复 I/O 或 signal 在留存阶段发生，不能承诺 child 最终 JSON 一定写出；外层已知终态、原日志、partial 文件和 unknown 字段保留真实边界。

Python audit hook 在数值 import 前安装，拒绝已知网络/子进程事件、bound input写入和额外权重文件；复用 trusted runtime 的正常 startup。它不是 native library 或 OS 网络隔离证明，不修改账户、SDK/guard 或服务设置。

## 5. 最小实际入口

冻结目录必须完整、无额外文件/目录/symlink；输出目录必须在冻结源目录之外，且 create-only。实际 paths manifest也置于源目录外，保存的 template不修改。

Root在确认所有原件和精确 runtime后，另存完整 admission/argv：

    <qualified-python> -I -B -S <frozen-source>/joint_native_outer.py \
      --inputs <actual-paths-json> --inputs-sha256 <actual-paths-sha256> \
      --freeze-sha256 <SOURCE_FREEZE_V1-sha256> --out <new-exclusive-output>

outer用同一个 sys.executable -I -B 启动 driver；数值库来自已固定的系统 site，不使用 -S 的 child。源与 manifest前后 SHA、实际 flags/versions/limits都写入回执。没有新 bootstrap/framework、没有旧 suite或候选搜索。未齐资产时入口会明确失败，不应为“试一试”提前发模型任务。

## 6. 当前证据边界

已有的实际 R1 rows不是原生验证结果。当前已观测本地两个 Python均未安装所需 Torch/Transformers/tokenizers/safetensors metadata；固定 checkpoint未在所检查的工作区/明确 HF cache中找到；原 PARENT_NEW32.npz尚未找回。本任务唯一允许的 H health 观察返回 tunnel_client_not_seen，没有新的健康或可执行证据。

旧新32已经用于联合候选的开发设计，因此两组都标为 development protection。即使本次 64/64 全过，也不能称新的独立留出、全局知识保持或分布保证。oscillation²/8 是完整未编辑 logit 位身份门之后的逐点精确上界；不使用近零近似 KL 或平均改善代替保护门。
