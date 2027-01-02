# 只读零头方向：本地执行资源合同

状态：本稿随独立新源码冻结；冻结前实际 train 数值执行为 0。原 e470 与 dec8 源、原实际结果和两次既有 speech once 标记保持不动。

## 对象和输入

本轮只检验零头到已经固定、未采用的 rank8 λ=1000 候选头这一条训练方向。数学对象是已保存的 binary64 hidden/W/b words 的精确实数解释，PCM 为原 signed int16 / 32768，有效长度与行序不变。本轮不编辑 W/b、不计算新 waveform、不做模型回放，也不声称验证了下一有限精度模型。

科学数值输入仅七件，合计 2,803,169 B：原 INPUT_MANIFEST、train PCM、train lengths、train hidden、其 META、CANDIDATE W/b。INPUT_BINDINGS 中分别保存候选和已选静音的来源身份。原 RESULT/CV/SELECTION 仅作为事先只读核过的 provenance 常量，本轮不读取其中 validation/test 数值。原 manifest 自身包含三份 split 的来源元数据；新代码只解释 train rows，不打开 heldout 数值文件。

装配器先固定不可变 bytes 快照，核精确长度/SHA 与 metadata。NPY 只接受 v1、<f8、C-order、固定 shape，拒绝非有限值、对象 dtype、尾随字节。三个 binary64 数组返回不可变 words，之后通过 struct 作精确 bit reinterpretation；不导入 NumPy、Torch 或任何第三方数值库。可选的 NumPy 读取对照如未来需要，须单独列源、计数和新授权，本轮不用。

## 必须计数的实际工作

装配计数和代数计数分离，输出均标明成功和失败路径的已完成数量。

- I/O：每次输入打开/读字节、SHA 扫描字节、NPY header 字节、PCM prefix digest 字节、结束身份重读字节；外层 source/环境/日志/归档 I/O 单列。
- 解析：binary64 words、PCM int16、length words、padding 检查元素、64 行 META 关联。
- 代数：最多 270,336 个 F64-to-dyadic 转换、262,144 个有效 logits、16,777,216 个 64 维整数 dot terms、262,144 个 logit square/target terms、64 行；每项以核心实际 counter 为准。
- 单个 dot numerator 的证明界与单行平方和界分别为 3,179 bit、6,370 bit；这不是整个 Fraction 程序的整数长度上界。后续有理运算服从资源门；另记录可观察输出对象的最大分子/分母 bit 数，明确不覆盖所有 Fraction 内部临时值，不能用这两个局部界或输出观察伪称全程序已限长。
- 历史 encoder 提取引用 e470 原回执，新增 model/full-forward/tanh/fit/SVD/NDU inverse-root 均为 0。整数仿射内积是实质工作，不因不用 NN API 而计为零。

核心包含不调用 sqrt 的支持包围和二进制 α 数学步长证书，公式、失败状态和计数由冻结 math/ray 源及数学协议给出；该证书不会写权重或执行有限步长模型。image 支持模式预先固定；无法分离时输出未判定，不切换 profile、目标、头或支持集合来求正结果。

## 执行环境与保护

优先路由的真实 H 只读 discovery 已产生单独 job，但后续正常传输 deadline expired；没有把这个 unknown job 重放成科学。此候选使用已成功运行 e470 的现有本地精确解释器，完整环境仍是 Python 3.12.3 / Torch 2.9.1+cpu / NumPy 2.3.5，本程序只依赖 Python stdlib。固定 Python binary SHA 和 11 项顶层 distribution RECORD 身份仍核；它们是包元数据身份，不是全安装树审核。

本轮固定独立上限：

| 保护 | 合同 |
|---|---|
| 科学 wall/alarm | 180 s，单次 |
| 科学 CPU RLIMIT | soft 180 s / hard 185 s |
| 专用监督器整树 wall | 210 s，另有最多 5 s 清理 |
| 外层调用 wall | 240 s；超时不得自动重提 |
| CPU affinity | 可用 CPU 中固定 1 核；无 cgroup quota 声称 |
| 进程/线程 | 非 root real/effective UID、CapEff=0；child 在科学导入前设 NPROC=(0,0)、NO_NEW_PRIVS |
| 地址空间 | 每进程 RLIMIT_AS=16 GiB |
| DATA | 父 soft 512 MiB / hard 1 GiB；child 只将 soft 提至既有 hard=1 GiB |
| 文件 | RLIMIT_FSIZE=32 MiB；结果/归档还有独立成员和总字节门 |
| 内存整树观察 | 2 GiB、目标 50 ms 一次 RSS 观察，超门终止；不是 cgroup 硬限，采样间隙可越限，共享页可重复计入 |
| descendants | 专用 subreaper；父死亡信号、原 PID 复核；任何额外 descendant 视为违规并清理 |

NPROC 按 Linux real UID 工作，不可只核 EUID；父进程必须在 child 启动前保留至少一个 fork 的能力。继承 DATA hard limit 不可向上越过，保留旧包装器已修正的 soft/hard 顺序。

## 一次性和收集次序

1. 源、绑定、private plan、解释器与环境记录都在外部 SHA 下验证。完整新源冻结/源码审阅完成前，不能启动真实整数核。
2. preflight 不消耗一次性科学标记；它只核身份与资源可执行条件，不做 train dot 或方向符号判定。
3. 正式运行先以 O_EXCL/create-only 在持久 workspace 落新的 once 标记；新 output 目录也 create-only。原 key、原云/H 请求不复用。
4. 固定 child argv/config，经一核和资源 shim 进入新整数核。科学入口执行七件快照校验、有限代数、结束七件身份复核。
5. 外层专用 subreaper 观察到内核 ECHILD 后，才读取结果/日志并做源和输入的后验身份检查、结果审阅、归档。
6. science 失败、超时、资源拒绝或不能证明静止时保持失败/unknown 与 once 标记，不自动重跑。未证明静止不读科学产物或标为完成。
7. 完整 private plan、输入定位、stdout/stderr、资源前后、原 result/计数及所有失败保全 Library；公共产物仅发布已审核投影。原七件输入已有独立 Library 及 e470 实际包，不另改写原件。

本稿定义本轮待审阅后执行的合同，没有通过新增真实运行填入任何结果。SOURCE_FREEZE 列完整核心与包装源码、精确资源值和唯一运行键。两种支持按固定顺序都报告，主判据始终 original_common_value_guard 的 [-4,0]，窄支持不能替代主结果；窄支持的源级数学前提另见 SUPPORT_BINDING_ZH.md。39 项数学控制为 Python 3.12.3，32 项 binder 控制为 3.12.16，13 条资源 fixture 为 3.12.3；三者作用域分开，均未读取真实 train 数值。若改任何执行源，旧控制结果不得移作新版全通过证明。
