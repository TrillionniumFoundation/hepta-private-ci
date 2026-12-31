# KL 对照实验：一次只读 capsule 准备协议 V1

## 当前状态与目的

此包只包含已冻结、尚未运行的新准备源及新有限资格计划。源码静态语法解析不执行模块。没有新 NPZ 解码、模型加载、forward、投影、SVD、tokenizer 或云调用。本包不授权自动执行；主线程先审源码，另行准入资格，再决定是否准入唯一实际准备。两次入口各用新的独占输出目录；失败与未知不换目录自动重试。

目标是把已完成、已独立核验的 V3 原结果转换为一个小型来源绑定 capsule，供后续 λ=0 候选使用。原 V3 补丁仍是比较基线。本过程不重建该补丁、不重新计算旧 112 次模型调用，也不重新运行旧独立数组审计。

## 固定来源与读取范围

`CAPSULE_REQUEST.private.json` 逐项列出七份原件的绝对定位符、字节数、完整 SHA256。六份元数据是原独立审计 request、原 native operator、原独立公开 audit、原 INPUTS、原 SCIENTIFIC_PROTOCOL、原 SOFTWARE_LOCK。第七份是原完整 23,020,326 B 结果 ZIP，SHA256 为 `d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484`。只允许定位符变更经主线程另行冻结；内容身份在源码内固定，不能随 request 更改。

完整 ZIP 只读取和重哈希原字节。中央目录必须恰有原 22 个成员，名称、尺寸与原 request / operator 的 21 项 inventory 加 ARCHIVE_CONTENTS 全部一致。实际只展开九个成员：下表四份 NPZ，加 RESULTS、CANDIDATE_MANIFEST、LOAD_SCHEMA、OUTPUT_MANIFEST、ARCHIVE_CONTENTS 五份 JSON。其他十三成员不展开；完整 ZIP 身份仍绑定其原字节。该范围不冒称重新逐成员审计全部原结果。

| 原 NPZ 入口 | 原字节 | 使用内容 |
|---|---:|---|
| science/science/PARENT_TARGET.npz | 2,421,590 | 12 个原父 hidden 与原 native logits |
| science/science/PARENT_PROTECT.npz | 6,456,310 | 32 个原父保护 hidden 与 native logits |
| science/science/CANDIDATE_TEACHER.npz | 2,421,590 | 原 V3 教师 logits；复核 hidden / 非编辑行与父相同 |
| science/science/CANDIDATE_PATCH.npz | 3,862 | 三行 ID、原三行与 V3 已存三行 |

四份 NPZ 各解析一次，共十二份 NPY；不用 NumPy，不执行 pickle。复用的 `npz_reader.py`、`f32_exact.py` 是先前已审版本的原字节，新资格不重复它们的旧测试套件。每个 NPY 的 raw payload、shape、dtype、SHA，stage 调用编号、前缀 token IDs、完成标志和逐次 hidden/logit SHA 均与固定结果记录对应。源前后、七输入前后都重哈希；后读是完整性检查，不增加 NPZ 解码次数。

原 76 个父参数字段与 loader 唯一 head 角色、原父恢复记录、75 个非 head 字段、补丁清单、原 44 前缀互异性、四条含 EOS 的目标定义也必须一致。这里只继承已独立审计的父与补丁来源关系；不重新实例化父模型来生成权重。

## 计算与近似边界

输入 F32 由 stdlib 解包为 binary64，提升本身精确。对每个原父目标前缀取全词表最大值 m，并逐词计算 `math.exp(z_j - m)`。任何非有限值或 exp 下溢到零立即失败，不裁剪、不丢弃词。对编辑集之外的 50,301 项用一次 `math.fsum`。每个前缀保存三项编辑质量、外部总质量、外部最大质量和移位 m 的 binary64 十六进制表示；本阶段不做有理归一化或 KL 投影。

共 12 × 50,304 + 1 = 603,649 个预定 exp 调用，最后一个用于 `exp(float(Fraction(5001,5000)))`；另有十二个 fsum。计数区分进入、返回、通过有限性门。上限拒绝发生在实际 libm 调用前，进入计数包含该被拒绝的尝试。记录当前 Python、machine、math 扩展名；不声称已核 libm 完整依赖闭包，也不声称这些值包住数学实数 exp / softmax。

后续代码才把这些已存 binary64 值精确转为 Fraction 并归一化。因此有理投影的严格性质仅针对该固定近似质量问题。`alpha` 也是 F64 近似，不保证等于实数 exp(γ)。原生 F32 margin ≥ 1 的验收将独立进行，不能从本 capsule 宣称候选已通过或原生 KL 全局最优。

全词表 argmax 使用数值比较与最低索引 tie 规则，包含 ±0。每个前缀存非编辑行 raw bytes 的 SHA 和 outside 最大值；目标/保护只保留所需三项原 native logits，其余 logits 不复制入 capsule。基线教师的 hidden 和全部非编辑 logits 必须与原父逐位相同。

## 输出合同与上界

`CAPSULE_DATA.bin` 固定 26,296 B，依序包含：row_ids；12×128 的目标 hidden；32×128 的保护 hidden；3×128 原 head 行；3×128 原 V3 行；12×3 原父目标 logits；12×3 原 V3 教师 logits；32×3 原父保护 logits。全部是原 payload 字节拼接，无重新舍入。

`CAPSULE.json` 上限 196,608 B，记录这八段的 offset、shape、dtype、字节数、完整 SHA，四目标与 44 前缀、来源身份、原协议/软件/状态、F64 质量、原 V3 norm² 和准备环境。两个可供后续科学复用的输出总上界为 222,904 B；这是未压缩上界，后续源码包仍需另做实际 262,144 B ZIP 门。

实际准备的内部 receipt ≤ 1 MiB，外层 operator receipt ≤ 1 MiB，stdout / stderr 各受 4 MiB 文件限额。因而两份 receipt、两份日志加两个 payload 的总宽上界为 10,708,664 B。receipt 写入异常或磁盘故障可能导致不完整交付，必须保留外层失败或未知，不能据内部已完成字段宣称成功。

## 新有限资格：八组、预定四十八项断言

1. 四个零 logits 的手算质量均为 1，最低索引 argmax，以及精确 exp/fsum 计数。
2. ±0 tie、选行与非编辑 raw bytes 保留、无需 exp 的基线摘要。
3. ±Inf、NaN 在 exp 前拒绝；极端有限差导致 exp 为零时拒绝并保留已完成计数。
4. 两项明确标记的 caller-counter 故障注入，检验 exp / fsum 限额和晚失败部分工作；不修改生产常量。
5. 一个单前缀合成 NPY/NPZ 面板，以及调用编号、前缀、完成性、逐次 SHA、dtype、归档 SHA 六项不同绑定拒绝。只有五次合成 NPZ 解码，共十五个合成 NPY；原 NPZ 为零。
6. 合成 22 成员归档的完整 roster、九成员选择，以及三个身份/映射拒绝；不将模拟字节当真实数组。
7. JSON 重复键、非有限常量、布尔尺寸、相对 pin 路径、错误内容身份在读取前拒绝。
8. 通过真实子进程调用原 `prepare_capsule.py` CLI，源与 request SHA 均有效，但 request schema 故意非法。它须实际经过 import、资源门、source freeze、request 验证，并在 `perform` 的 `REQUEST_MODE` 处终止；原文件引用、NPZ 解码、模型和 forward 均为零。源前后与失败 receipt 必须保留。

资格由一个 operator 拥有一个 qualification child；第八组再启动一个明确受限、同进程组的 CLI child。后者预算 10 s，若需清理则 kill 后最多再等 2 s。其时间是资格总体的嵌套成本，不可重复加总。未运行的资格不能写成通过。

## 资源、失败与计量

operator 对新 child 设单 CPU affinity、nice 至少 15、RLIMIT_AS ≤ 512 MiB、CPU soft ≤ 50 s / hard ≤ 55 s、每文件 ≤ 4 MiB、NOFILE ≤ 64、CORE=0，保留原环境更严格的限制。child 自读并验证实际限制；不把 address-space 当 RSS 配额，不声称存在 cgroup CPU quota。

外层等候最多 60 s，随后 TERM 等 2 s、KILL / reap 最多 3 s。普通异常、JSON 解析异常、源后读异常都有私有 receipt；终态不可得时 CPU / wall 留 null，不估成零。wait4 是拥有的整个 child 成本，operator 自身 CPU 单列，内部函数时间不得与其相加。

进入实际准备前不自动执行资格；实际准备后不自动启动 tokenizer 或模型。Python audit hook 限制本进程源码允许的 import / network / process / checkpoint open，属于已审可信 Python 的范围约束，不宣称是对恶意 Python 或本机管理员的安全隔离。

本协议结果只服务固定公开 Pythia parent 与人工任务；它不证明一般知识保持，也不支持从 input/output 唯一反演全部参数的主张。
