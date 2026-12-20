# 真实 T4 约束生成结果

## 已完成结果

固定 Qwen3-0.6B checkpoint 已在 HeptaRuntime 的 Colab Tesla T4 完成
96 次生成。9 个原件和两份 provider 日志已按长度及 SHA-256 核验。
本地校验同时核对 frozen PLAN、INPUTS、module identities、模型/权重身份、
实际 generation config，并独立用固定原词表把每条生成 token ID 重构成字节。

| 实测项目 | 结果 |
|---|---:|
| 模型调用 | 96 |
| 满足原始字节 mask 的完成输出 | 96 / 96 |
| 输入 token | 6,693 |
| 输出 token，含 EOS | 1,058 |
| 同步 generation wall time 合计 | 52.159942 秒 |
| tokenizer/FSA preparation wall time 合计 | 48.853894 秒 |
| actor 总 wall time | 204.790401 秒 |
| 模型参数 | 596,049,920 |
| 参数 dtype | float16 |
| peak CUDA allocated | 1,222,013,952 字节 |
| 权重训练或更新 | 无 |

阶段时间不等于 provider 计费时长。总 actor 时间另包含依赖准备、
下载、加载、检查和 checkpoint。CUDA event span 含 host/device 间隙，
不能解释为纯 kernel 活跃时间。失败 v1 的 actor wall 27.960401 秒另行保留，
不能记成零成本。

完整证据见 [RUN_MANIFEST.json](runtime/originals/RUN_MANIFEST.json)、
[MODEL_MANIFEST.json](runtime/originals/MODEL_MANIFEST.json) 和
[ORIGINAL_VERIFICATION.json](runtime/ORIGINAL_VERIFICATION.json)。

## 真实 admission 与执行

实际 pinned Transformers 4.51.3、Tokenizers 0.21.4 完成了：

- 85,170 个被接纳 ASCII token 的 singleton 解码；
- 333 个合计覆盖全部接纳 token 的拼接组；
- 94 个单字节 token 的全部 8,836 个有序组合；
- 两个 EOS 的 special-token 解码；
- 全部 96 个完整生成输出的原始解码。

actual Torch 的 CPU mask、warper 顺序、终止状态和三个非有限值拒绝案例也通过。
模型调用在实际 T4 上执行，Torch 2.14.1+cu130、CUDA 13.0。
继承的资源上限未改。所有原始输出未修剪、去引号、投影或清理。

每次调用显式传入 `use_model_defaults=False`，保存配置预处理返回结果、
legacy 特殊 token 默认值差异和解析后的总序列长度界。
本地额外的独立词表重构不导入 actor token table，也不加载模型；
它不冒充本地重新执行 Tokenizers 库。

## 冻结、原件和云资源

源码和方案在执行前推入 GitHub commit
[ae4b632140444c8a02ca4961d26c43f1e2003511](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ae4b632140444c8a02ca4961d26c43f1e2003511)。
新输出未用于选择输入、提示、种子或采样参数。

- Compute request：`ndu-constrained96-cbdf-20261219-v2`。
- Source SHA-256：`0084acc628556d629ff83a0bed58e982bd73103b8545124b832e630f035b6c3f`。
- PLAN SHA-256：`be27a13025b0b2292cadc99bc11bbabf6baa34b864e77990fe10696fd57f4b7f`。
- 原始 archive：42,857 字节，SHA-256
  `d6b083d3bcd185be10cb53ed7b4e920c855b1ace664d06ad950313764564d6e9`。
- 原始 OUTPUTS：118,384 字节，SHA-256
  `67b7d35a1b7ea1b5719b89a1bb0d8f07c68ed3774be43b140fc5e475cfad302b`。

[EXECUTE_TERMINAL.json](runtime/EXECUTE_TERMINAL.json) 记录 provider succeeded、
原始源码身份及停止确认。
[COLLECT_TERMINAL.json](runtime/COLLECT_TERMINAL.json) 记录原件完整保留、
无缺失期望文件和 release 确认。成功请求只有一次 allocation、一次 binding、
一次 cloud submit 和一次 release，没有重放不明效果。没有遗留任务云资源。

## v1 失败和已有工作

v1 在 actual_tokenizer_admission 的 no-normalizer 前提处停止。固定 tokenizer
实际使用 NFC；该前提过强。v1 未下载权重、未调用模型，attempts 为空。
失败源、原件和 release 回执留在 `../constrained_generation_v1/runtime/`。

v2 只接受精确的 NFC input normalizer，保留全部 ByteLevel 检查。
normalizer 仍计入 live binding digest；任意 normalizer 或 decoder 组合不被接受。
固定版本源码和独立文件观察的证据见 [README.md](README.md)。

本版冻结并提交后，另一个旧工作副本被发现已有 NFC 修正及 192-call
initial/refinement actor，其本地回执把实际 corrected CPU gate 列为 pending。
本结果不声称 NFC 修正是新发现，未改动该副本。当前独立 96-call plan
在分配前观测到所选账户 active runtimes 为零。

## 对 NDU 与全模态目标的含义

闭合的是实际固定文本输入、tokenizer、decoder、prefix FSA constraint、
原始 token/字节输出、独立校验和云资源回收路径。它提供了可进入 NDU
action menu 的真实生成动作。

本执行侧从未读取 targets 或计算语义评分；评分由独立目标侧执行。
这 96 个输入此前已使用和评分，必须标为 reused cohort；原名 sealed_test
不使它变成新独立 heldout。约束完成不自动证明语义质量、NDU 最优或预算收益。

动态 portfolio policy 的学习、真实 continuation probability/Doob bridge、
权重训练，以及声音、图片、视频上的对应闭环仍需各自的证明与实验。
此处没有把固定权重的文本推理描述为全模态训练完成。
