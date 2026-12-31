# 三类真实 HCSN forward process：执行、恢复与共享预算资格

## 冻结源码恢复入口

本阶段的嵌套源码树已从当前 checkout 归入固定 Git 历史，避免 Windows checkout 的路径长度失败。原文件逐项的 Git 对象、字节数、SHA256 和完整目录树身份保存在 [冻结源码索引说明](../../../source-snapshots/README.md)。以下原研究结论、freeze、执行回执和旧公共包路径保持其历史含义；独有源码也可恢复。

在仓库根目录执行（目标必须是 checkout 外尚不存在的短目录）：

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot forward-process-interface-v1 --destination /tmp/forward-process-interface-v1 --fetch
```

Windows 可将 `/tmp/` 换成已存在的 `C:/hs/`。`--fetch` 仅在对象缺失时拉取索引固定提交，不切换或改写当前源码。导出的目录对应下表旧前缀的内部内容；原相对 import 与冻结字节均不变。

| 快照 | 原目录前缀 |
|---|---|
| `forward-process-interface-v1` | `actual_rog_v1/source/science_repo` |

复现或复核时用导出目录替换原源码根路径；实际运行仍需原合同中的私有输入与资格二进制。源码身份核验可独立执行 `python3 scripts/hepta_research_snapshots.py verify --fetch`，任何缺失或不匹配均直接报错。

## 已完成的范围

本阶段把三个已经训练的真实过程接入同一个可执行接口，并实际验证前置扣账、真实输出返回、跨进程恢复和失效处理。真实执行发生在 ROG 的只读 PyTorch 环境。19 项主资格、3 项独立子进程资格以及 26 个负例全部通过；本阶段没有重新训练模型。

这三个请求分别来自真实文本、Fashion-MNIST 图片和 FSDD 语音数字。它们不是同一语义 context 的配对样本。本阶段不宣称四模态 foundation model、语义质量优势、校准后的全局 NDU 最优性，或主仓 MP1 的四输出协议已经满足。视频 V1 的选中 HCSN 为 step0、MLP 因输入路径失败，仍明确为 unavailable。

依据为 [完整原始资格](actual_rog_v1/results/QUALIFICATION.json)、[独立子进程原件](actual_rog_v1/results/resume_child/QUALIFICATION.json)、[逐项独立复核](actual_rog_v1/INDEPENDENT_REVIEW.json)及[实际 ROG 回执](actual_rog_v1/ROG_RUN_RECEIPT.json)。

## 固定模型、真实输入和实际能力

| 过程 | 原有真实训练 checkpoint | 本轮输入 | 可以执行的生成动作 |
| --- | --- | --- | --- |
| 文本 | natural text pilot v2 的 HCSN mean，selected step100 | Gutenberg 11 正文第1章固定起点的64个真实 UTF-8 字节 | 初始化真实状态；私有 RNG 逐字节采样；只用自己上一字节推进；16字节后终止 |
| 图片 | Fashion 图像重建 HCSN，selected step100 | 固定训练子集位置0，官方训练 index31757 的28×28像素 | 28行编码到真实 HCSN 状态，再一次真实 learned decoder readout；随后 terminal |
| 语音 | FSDD speech v2 HCSN，selected step100 | 固定训练子集位置0，4_george_13.wav，3942个有效样本、4096样本容器 | 保留最后有效帧的两层真实 b/ready，再一次4096样本 learned decoder readout；随后 terminal |

三个 checkpoint 的 SHA256 分别为：

- text: c0f2b1bf1a2df3a34e92b395d9aabd6517904c7351b61899fff92e1f7e88fd3b
- image: d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185
- speech: 3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018

模型依赖仍是已冻结的原生 HCSN model 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3 与 config 82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e。权重、原始输入、生成内容、tensor snapshot 和 SQLite 运行库保留在私有目录。公开材料只含源代码、身份、聚合结果与执行日志。

## 接口如何保留实际计算

[state_codec.py](state_codec.py)保存实际 tensor、私有随机状态、待反馈 token、历史与 phase 的规范摘要；snapshot 的 tensor storage 被克隆为实际逻辑大小，避免切片带入多余底层存储。[real_adapters.py](real_adapters.py)对真实历史模型提供合法动作与成本。图片和语音不会被包装成虚构的多步生成过程，文本也不接受外部替代 token 反馈。

[owner_bridge.py](owner_bridge.py)调用独立 SQLite owner 先原子预留成本，再执行模型。owner 和 adapter 的五项 immutable binding 必须完全一致。正常完成后才返回 CommittedStep 中的真实 emission，返回 tensor 与私有历史不共享存储。output_bytes 表示已提交并从 bridge 返回的 tensor 字节数，尚不代表网络传输或用户接收的 acknowledgement。

模型构建/加载被置于 fork_rng 作用域，使用原始 checkpoint。实际加载与完整执行均保留全局 CPU RNG；文本使用自己的 Generator。管理用 epoch 不混入模型 tensor/state 摘要。

owner 维护 run/process/epoch/revision/state_digest，拒绝旧 epoch、旧 revision、错误 binding、pending 或失败状态的恢复。恢复只接受当前 frontier；snapshot 不能恢复或增加预算。按 operation_id 排序的 reservation projection 与实际因果动作序列分别比较，不把前者称为因果 trace。

规范是 [ADAPTER_PROTOCOL_V1_ZH.md](ADAPTER_PROTOCOL_V1_ZH.md) 和候选 [FORWARD_SOURCE_CANDIDATE_V2.json](FORWARD_SOURCE_CANDIDATE_V2.json)。两个 DRAFT 文档及 source_history 保留设计演进，不替代该最终冻结规范。

## 实际资格与成本

固定动作序列共36步：图片、语音、文本初始化；文本先输出5字节并完成4次反馈；图片和语音各读出一次；文本再完成11次反馈及11次读出。对照为不经过 adapter/owner 的原历史模型直接 forward。

中断运行在上述两个一次性 decoder 读出之前、文本第5个采样字节等待反馈时保存3份 snapshot。真正的新 OS 子进程仅取得 weights/config/manifest 和 snapshot；原始文字、像素、PCM及有效长度文件都不在它的输入目录。子进程分别取得新 epoch 后完成剩余24步。

八项原模型比较的实际最大绝对误差均为0：三个初态、文本初始 logits、第5字节后状态、文本最终状态、图片和语音重建。文本采样字节、pending token 和私有 RNG 精确相等；两个36步执行的因果记录以及最终 state/RNG/history 也完全相等。该结论适用于这里冻结的单样本 CPU float32 执行，不是跨硬件的普遍逐位保证。

| 完整成功 run 的物理计数 | text | image | speech | 合计 |
| --- | ---: | ---: | ---: | ---: |
| dense MAC | 1,294,336 | 312,832 | 925,696 | 2,532,864 |
| 根神经调用 | 16 | 2 | 2 | 20 |
| HCSN 输入 events | 79 | 28 | 64 | 171 |
| 提交返回的 tensor 字节 | 16 | 3,136 | 16,384 | 19,536 |

两条成功 run 各有36项唯一 owner reservation；最终4轴剩余预算均为0。恢复后的3个进程 epoch 均为1，revision 分别是 text32、image2、speech2。每个行动的 quote、实际成功计数及 owner ticket 逐项吻合。

离线原模型 reference、完整对照、恢复实验和故障探针也执行了真实计算，不能隐藏到上表之内。父进程实测7,344,128 MAC、48次根调用、530 events；恢复子进程508,928 MAC、13次根调用、11 events；整个资格中的模型 forward 共7,853,056 MAC、61次根调用、541 events。没有梯度更新。dense MAC 不包括扫描、非线性、采样、状态校验、哈希、加载和 I/O；实际墙钟另行记录。

26个负例完整保留，涵盖错误 binding、重复 operation、零预算、非法 phase、外部反馈注入、状态替换、terminal 复用、旧 epoch/snapshot、缺失 video，以及实际 forward 后的故障。一项故障探针在图片真实 stem forward 后主动抛错，owner 保留254,464 MAC/1调用/28 events 的 reservation并把进程 poison，拒绝重试与恢复。reservation 本身不是执行证据；这里另有实际 forward instrumentation。显式 stop 没有伪造缺失模态输出。

## 实际资源与路由历史

源 bundle SHA256 为5574a9e7bafd07882ec2b4400161b60b41108533d53c15c17e00fa16008c2fcb，18个源/依赖文件与10个私有输入在运行前后逐字核验。私有输入总量1,553,084字节。

- readiness 观察曾显示部分 Colab account 可用；它不是分配保证。
- plan_v1 以 PRIVATE_INPUT_LICENSE_REQUIRED 在 CLI 校验处退出2：license_name 中的空格/分号不满足 installed 字符规则。原始声明和失败保留。
- route2 只把同一许可声明规范化为允许的74字符标签，来源、10输入和科学 source 均不变；sunfo 实际 plan 因 NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY 退出2。
- route3 使用同一科学源与输入，qiqian 实际 plan同样拒绝。Kaggle 本批只读观察为 HTTP_ERROR。
- 三次 plan 均未分配、未运行科学计算。随后按既有授权在 ROG 实际执行成功，不能记成 Colab 成功。

实际环境为 Python3.12.3、Torch2.9.1+cpu、NumPy2.3.5，affinity [4,8]，Torch线程2/interop1。科学子进程墙钟3.034255513秒，完整 transport 墙钟3.175847379秒。ROG cgroup 整个进程树的 memory.max 为2 GiB、实际峰值357,773,312字节；每进程继承的 RLIMIT_AS 也是2 GiB，这两个不同口径分别记录。科学预算240秒保持原值，没有为了成功缩小动作、换数据或改权重。

## 已闭合与仍然开放的边界

本阶段闭合三个真实历史模型的共同动作接口、真实 emission 返回、有限的跨进程状态恢复及唯一共享预算 owner 接线。它不提升原模型质量：既有语音不如 silence/mean、文字不如 bigram的比较仍然成立，也不替视频 V1 的资格失败改标。

本次恢复从显式写出的当前 committed snapshot 开始。若动作已经提交 state_digest、但新的 tensor snapshot 尚未持久化就崩溃，只有摘要不能重建 tensor；任意 crash 时刻的可恢复性仍需后续状态日志/持久化协议。外部输出 delivery acknowledgement、实时 controller 的自身成本、NDU 的声明效用与实际调度连接仍需独立完成。

下一阶段应在相同真实 adapters 上冻结一个有限 completion-utility 研究 profile，让当前 phase、共享余额、模型/目标身份决定合法动作；规划不得预跑未来 Torch 或消耗模型 RNG。不同模态原始 NLL/MSE 不直接相加，三独立请求的调度也不冒充同 context 四模态语义生成。

## 原件与复核入口

[actual_rog_v1](actual_rog_v1)含完整公开结果、transport/环境/ROG日志、独立复核和原始公开 ZIP；[transport_v1](transport_v1)含源 bundle、冻结与全部原始失败路由。公开 ZIP 为86,350字节，SHA256 7375c16a5853ca5044b94ba3d7c30bb8418f51cd50cf46010d398284aaf23d40；27成员已完成 CRC 与身份核验。三份私有 ZIP 仅在回执中保留身份，不进入 Git。

[AUDIT_SAVED_EVIDENCE_V1.py](AUDIT_SAVED_EVIDENCE_V1.py)是只读标准库复核器：它重新核对源/输入身份、全部动作与预算记录、额外 reference/fault 计数，不导入 Torch、不重跑科学，也不读取私有媒体或权重。
