# 独立正式 Colab CPU 投影 profile：源码候选 V2

本版修复独立 peer 的 CP-B01、CP-B02、CP-B03，并使用新发布目录/label。父包 MF `cafb43d2872ae9c41ab439bbd0102eea63ddc15f1f8ead059ba981b9ff83a32b` 保持原字 HOLD。尚未部署的资源 profile 名称、账号、输入/资源上限、F/R 科学调用和数学定义不变。具体差分见 `PEER_FIXES_ZH.md`。

## 1. 本版解决的具体问题

原部署 `private-owned-encoder-cpu1560-as16g-art96m-v1` 只接受旧固定 science SHA
`7cbb6e016b0294cb69d280ef90cc17c74405490ecd051b7b7acd6b3c4ace8db5`。现有账本的精确查询返回零行，限定 GitHub 查询也没有取得其 code 本体。这不是旧作业不存在的证明，更不是任意代码可使用旧 profile 的理由。

本版增加 `private-owned-projection-cpu2340-as16g-art128m-v1`，新协议模块、新固定 science、独立注册表项和 task 环境。旧协议文件、旧 source SHA、旧 job/release 记录全部保留。代码包含在固定 `SCIENCE_ENTRY.py` 和正式协议源码中，私有输入只含数据。没有借 input manifest 装入可执行代码。

该入口最小闭合已有原模型的四模态 forward，以及同一个真实最后线性层的共享 VJP。它不是全 encoder 训练，也不声称既有 B2/N7 的数据、费用、梯度或自然质量资格已经改变。

## 2. 实际已有源与数值边界

父包为 `runtime_hia_encoder_to_ndu_interface_v1`，source MF `e7d1ac6be7d0115eae25a0f1b26315f24428fcd519dfca23f5108b5239f80584`。
本版完整继承 13 个 encoder 原件；只在独立副本接入新 portable 环境。原 CPU Python 二进制的 SHA 不作为云环境的实际身份。

固定资产仍是 google/embeddinggemma-2 revision `f9972ac22e696a105c482202646979e33e4b5a1e` 的 15 件，模型 safetensors 为 1,488,915,288 B，SHA `197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79`。同字 39 个 wheel/包与原十份 Transformers source 保留，增加实际 `models/gemma4/image_processing_gemma4.py` 的第十一份 source pin。全部资产与环境具体值在新 recipe 和原继承文件中。

唯一可训练对象是原 `language_model.embedding_projection.weight`，无 bias，形状 `(768,d)`，`1≤d≤2048`。tower 固定。单位化反传为标准可微实数公式的 F32 autograd 实现；NDU 给出的 F64 cotangent 明确 cast 至 F32，两种原字均保全。没有 straight-through、硬 codec 梯度或 IEEE 舍入全图精确导数主张。

四模态的梯度在同一个 W 上由一次 VJP 合并。若 tower 解冻，还必须增加回传到原 hidden/tower 参数的完整链；本版没有这项资格。原 NDU 只到 4×768 unit-F32 提升后的 F64 embedding；`ep_boundary` 给真实 packet/tape 与 cotangent 的接口，完整 NDU normal、控制目标及其 source 准入仍由调用方独立完成。

## 3. 固定 F/R 两阶段

| 阶段 | 输入 | 新数学边界调用 | 完整 typed 成功前沿 |
|---|---|---|---|
| F | 同一原 packet 的四个 observed payload | 4 processor + 4 foundation forward + 4 pool = 12 | 42 captures、2 events、44 frames |
| R | F 完整原 ZIP、原 report/journal pin、实际 NDU cotangent ticket | 4 fresh projection + 4 pool + 1 shared VJP = 9 | 29 captures、0 events、29 frames |

F 不在云端执行 NDU；它返回完整真实 fixed-tower tape。R 是明确新增的 fresh graph 运算，逐字核 W、preprojection、全部 hidden 与五个 pool 字段后才接受新共享 VJP。它没有反序列化旧 autograd handle，也不能计作原 F 已做的反向。F/R 的 code/source 相同，task ID、owned runtime、环境根与 normal 各自独立。新 preparer 禁止采用已有 task 环境，因此 R 若使用本 profile，会再次完成完整 56 项 public preparation；这项成本没有隐去。

原 library 的 live 同进程接口仍可用，但云固定入口只开放上述 F/R。没有 optimizer update。未来训练 W 后的 checkpoint 输入或解冻 tower 都需要明确新版本，不可塞入本版五个/三个固定输入名。

## 4. 输入、资产及结果容量

F 名称精确为 `PROJECTION_REQUEST.json`、`OBSERVED_0.bin` 至 `OBSERVED_3.bin`，request≤64 KiB，各 observed≤32 KiB。
R 名称精确为 `PROJECTION_REQUEST.json`、`FORWARD_ARCHIVE.zip`、`COTANGENT_TICKET.json`，分别≤64 KiB、96 MiB、1 MiB。
新私有合同为至多 5 文件、单文件≤96 MiB、总原字≤98 MiB、完整 ZIP≤99 MiB。

99 MiB 是新 profile 的显式输入容量。现有 authenticated Contents 的 256 KiB multipart 为运输机制，不是规避旧门的隐藏分片：完整 ZIP 在上传前后都核同一 size/SHA，至多 396 个 PUT，逐请求一次，无自动重试。新协议唯一对应的 phase 日志上限为 1024 行/2 MiB；其它协议保留原 128 行/256 KiB。完整期望在新 metadata 中声明，实际日志不足时不能声称传输全部保全。

public preparation 仍为 56 个初始 payload、1,882,954,537 B（含固定 Python archive、checksum、39 wheels、15 model assets），至多 336 HTTP 请求，4 并发，每项仅一次。现有 private work 单文件限制不用于伪装大模型：模型由独立 recipe 的公开资产准入，最大 2 GiB 文件门，下载、完整 SHA、安装后全库 inventory 都在 preparer 原件中。

结果为 6 个固定 artifacts：输入 attestation、process resource、preparation receipt/inventory、所选阶段的完整 scientific ZIP 与 receipt。scientific journal≤72 MiB、scientific ZIP≤96 MiB、provider 全 artifacts 合计≤128 MiB，stdout/stderr 每流≤2 MiB。所有容量都是拒绝上限，未经过实际 Colab 模型资格，不保证完整实例可装下或能按时完成。

## 5. 资源和绝对期限

| 范围 | 固定边界 |
|---|---|
| preparation | 900 s；CPU 240/250 s；AS 4 GiB；1 CPU、nice 15；FSIZE 2 GiB |
| science | 1380 s＝work 1200＋close 180；CPU 1260/1320 s；AS 16 GiB；1 CPU、nice 15；FSIZE 96 MiB |
| provider parent | 2340 s＝900＋1380＋60 收尾；继承 WNOWAIT sole-owner/group-quiescence/unique-reap 合同 |
| 本版建议 run 观察/normal | 2760/2880 s；不是把每一网络请求的最坏耗时相加后保证完成 |
| 科学开始前实际环境门 | 可用内存至少原 recipe 的 10 GiB；准备前可用磁盘至少 8 GiB；完整安装≤6 GiB |

AS 是虚拟地址空间门，未声称 cgroup aggregate memory quota。新 projection parent 在 artifacts manifest 写入、fsync、完整 hash 后采样实际 elapsed，超出 2340 秒即不能写成功；新 projection 消费门也核该实际值类型、有限非负和上限。最终 status 写入/网络收取在该采样之后，未声称共享 kernel 在 2340 秒被强制中断或最终 status I/O 有硬延迟保证。science 自己的 absolute deadline 包括源码物化，关闭后硬 `_exit`，不依赖解释器 finalizer；prepared portable 子进程还有外层阶段 wait/reap。

输入上传、SDK 连接、后续 root artifact collect 是实际额外工作；normal 截止可能使控制观察 UNKNOWN。那不是任务不存在，不能自动重发。每次完整请求、initial、status、两流及 artifacts 必须原字收齐；原 key/job 对账规则保留。

## 6. 正式注册和执行路径

本版仅扩展实际 account launcher 路由。未修改 `hepta-compute` 的 `router_fields` 支持列表，不冒称它已接受新 profile。

1. 根审核 source、固定 protocol/code/recipe/resource MF；独立 peer 后决定是否执行固定 14 组纯元数据资格。作者未运行它。
2. 根执行 `controls/materialize_release.py`，在两个明确的新目录 create-only 保存 27 Python source、实际 AST/compile、完整前后字节；不改 release-map、不调用 provider。
3. `controls/propose_release_map.py` 消费根持有的完整原 map（34477 B，`d97069db34490c3198e1acc5074665ca2df925a5f7a5319e7d27327352ee28e6`），产生 reviewable 新 map；原所有 registry 条目、旧 observation code/job/commands 均保留。源码安装和原 map 实际在场尚未由作者证明。原 map 若漂移则拒绝，不推断等价。
4. 根以正式 operator 路径审核并启用这个新 map。此包没有自动覆盖共享配置的脚本。新 job release 是 `owned-projection-29c21622-v2`，control 是 `owned-projection-control-29c21622-v2`；SDK Python 沿实际 map 的原 exact interpreter，而不是猜测路径。旧 V1 目录不能覆盖或冒作本版。
5. 根为一次 F 或 R 提供完整真实数据绑定，执行 `prepare_task.py`；其唯一作用为 data/source 原字准入和生成精确 CLI argv。它没有调用 provider，不能把它的 `PLAN.json` 当实际注册、分配或正常执行证明。
6. 正式 `qiqian manage create --key hc-… --resource-profile private-owned-projection-cpu2340-as16g-art128m-v1 --kind cpu --accelerator NONE --shape standard`。新 branch 在任何 assign 之前核实际 FREE、paid balance=0、CPU eligible-new-runtime；不采用已有 assignment、不购买单位、不切账号。
7. 同一 `qiqian --provision-key hc-… manage bind --key hc-…`，沿原合法管理器核 owned runtime、原 endpoint、已有 kernel/session baseline、一次专属 kernel 创建。它不关闭他人 kernel 或忽略原 unresolved/session-busy 门。
8. 同 profile 正式 `run submit` 绑定固定 code、private manifest/context、精确六 artifacts、2340 wall；实际返回新 job 后才 `run run --job-id`。旧 UNKNOWN 没有清理、重标记或借新 key 重放。
9. `status/read/fetch` 只针对实际新 job；用实际 complete normal、完整阶段/输出/receipt/source-after、private 与模型 pin、全部 typed 返回，才可判定一次真实 F/R 完成。

`prepare_task.py` 的 reviewed-map 字段是待根核实的 map 原件，`actual_map_registration_verified_here=false`。正式 dispatcher 在每次真正操作时仍进行原注册、source、account、profile、ledger 的全门。

## 7. 明确尚未完成

本包没有部署、allocate、bind、GET 模型、import Torch/Transformers、模型 forward、NDU、VJP、optimizer 或本地 synthetic qualification 执行。旧 science 的代码本体仍未从合法原件取得。新 portable interpreter/包的实际安装、11 source 实际匹配、Colab CPU 内存与时长、F/R bitwise replay、全 normal/artifact 读回、NDU 实际 seed 链均需首次正式资格。

scope 不是 encoder 端到端训练 PASS：固定 tower 的已有最后线性参数 VJP 是这一版可执行的最小接口。全塔训练、更新后的参数前向、真实自然质量以及持续数据采样保持明确未闭合。
