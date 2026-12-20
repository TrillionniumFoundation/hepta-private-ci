# fixed677d 实际 T promise 接入：一次执行合同

状态：**完整静态准备，尚未执行**。本目录提供 ROOT 可直接提交给正常 H 前门的四个原始文件创建请求、一个纯数据 staging 请求、一个科学 launcher 请求，以及全部来源、资源和逐字验证约束。ROOT 是唯一 launcher；先完成 ROOT 正在处理的 Torch 实验，随后串行执行本合同。此准备过程未调用 H、Colab、Kaggle，未 AST、import、compile 或运行任何科学模块，也未更新 Git ref。

## 1. 本次允许回答的问题

本次只把已经冻结的 promise 机制接到旧 fixed677d 模型的**真实 forward 生成链**，完成 `hidden_J`、`unknown_preaction_error_rate` 这一个视图的 22 棵完整条件列树。原 checkpoint、73 件训练 bank、所有旧物理列、公共/特征控制器和原质量下限保持原字身份；不安装 ROOT 另一个实验的新 F32 策略，不训练或更新权重，不新增熵源，不做策略接受或部署。

前向之前按固定原始信息编译 `hidden_J/p64` 与 `hidden_J/all_A` 两份 catalogue，并与独立 assembler 正常输出中的完整 decoded catalogue 原字相等。此处会调用固定的递归 evaluator；物理 forward 期间没有额外的通用递归 evaluator 调用。最多 864 次 aggregate 是静态结构上界：2 catalogue × 16 family × 3 profile × (至多 8 continuation + 1 root)，不是新实验的观测计数。

每棵实际 T 树由真实旧 encoder/model/head/decoder 生成，再检查旧物理列及保存的 replay。实际树生成完成后才进入该树的目标评分函数。预先冻结的 catalogue 本身使用既有研究数据，因此本次是实现一致性和功能正确性验证，不能据此宣称新的训练收益、无泄漏泛化结果、全局 NDU 最优性或可部署性。

此前 assembler 的正常成功只证明完整保存数据的组装：13 件、5,780,435 字节、1,824,863 检查、4 catalogue、88 replay 列、11,176 事件。它没有代替这里的实际 T 执行。它保留原 producer 的失败终态，不把旧 `exit 2` 改写为成功。

## 2. 唯一新任务和执行入口

任务目录：`/home/qian-qi/HeptaRuntimeTasks/ndu-fixed677d-promise-real-tree-v1`

科学 service：`hepta-fixed677d-promise-real-tree-v1.service`

旧物理参考目录：`/home/qian-qi/HeptaRuntimeTasks/ndu-p50-dyadic64-real-tree-677d-v1/run_01`

解释器：`/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python`，8,014,048 字节，SHA256 `665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a`。stage 要求 Linux/Python 3.12.3；science 再检查 Torch 2.14.1+cpu、F32、单线程和原 runtime lock。旧 lock 是出处证据，不能代替当前实际环境与硬限制检查。

按以下顺序执行，所有请求已经包含完整参数和 stdin/base64，没有待填字段：

1. 通过正常 `mcp__codex_apps__h_binary_write` 分别提交 `CREATE_STAGE.json`、`CREATE_BULK_p64.json`、`CREATE_BULK_all_A.json`、`CREATE_BULK_replay.json`。全部 `expected_version = absent`，每一份 decoded 文件均不超过工具 1 MiB 上限。三个 gzip 分别为 609,043、595,969、672,058 字节，合计 1,877,070 字节，都是原来完整 gzip；不分割科学数据、不换压缩内容、不以超大 stdin 替代前门限制。
2. 提交唯一 `STAGE_PROCESS.json`。它纯粹核验并复制保存原字，读取所有 22 个旧完整 graph；不执行任何科学模块。必须观察该原进程正常 `exit 0`，完整 `STAGING.json` 为 `complete=true, exit_code=0`，107 件输出在报告之前、含最终报告为 108 件，输入和环境身份全通过，才能进入下一步。
3. ROOT 审核这些实际结果后，提交一次 `SCIENCE_PROCESS.json`。其 stdin 正是本目录的 `RUN.json`，launcher 只启动一个专用 user service。不要再次提交、不要用其他新目录或 unit 重试。待同一原 launcher 正常结束且其自有 service/cgroup 已观察回收，才能收集和认定完整结果。

一次 science launcher 不等于所有操作只有一个调用；前两步分别是独立的原始文件传输和纯数据阶段。stage 与 science 的稳定 idempotency key 分别为 `ndu-fixed677d-promise-real-tree-stage-v1` 和 `ndu-fixed677d-promise-real-tree-science-v1`。若任一正常前门响应未知，读取同一路径/原进程身份核实；禁止盲目重复创建或改名绕开冲突。

## 3. 来源、全字比较和输出合同

`INPUT.json` 固定 11 个 source、7 个 data role、4 个 assembler 证据、3 个保存 gzip、22 个原物理 graph、73 件 bank 及完整预期 schedule。源模块是普通文件，禁止符号链接；driver 以同一文件描述符的七项 stat 及完整 bytes/SHA/Git 身份检查原字，执行后再次检查来源和输入未改变。

完整来源索引如下。准确本地出处也在 `LOCAL_BINDINGS.json`，目标路径在 `INPUT.json`。

| 模块 | 字节 | Git blob |
|---|---:|---|
| `dyadic64_controller.py` | 52681 | `88071665c31c0f1c77e2c75dcc09503e9dd40dff` |
| `episode_policy_adapter.py` | 11179 | `6523f1269da702d8f3be54c7b53662bae7cb89f9` |
| `neural_media_codecs.py` | 11489 | `1e6ede5207f0a41ab642e5d551460e025e1b5f97` |
| `neural_media_model.py` | 42699 | `281650ab9c84f747bf87d44b771c5837e12ae51b` |
| `neural_media_tree_promise.py` | 41065 | `3f69d522a7bb27221d03f148142f1604446c7a8a` |
| `promise_cohort_caller.py` | 23106 | `3f217ad2a7d42b1dd5c864eaed93c08b8f188a65` |
| `promise_event_adapter.py` | 14208 | `459c96582a1faddd9a2072043dc7dccdbcd9aa6c` |
| `promise_event_compiler.py` | 39718 | `c1842a6aa47b61d03f1e9844023b4b50406f6932` |
| `promise_tree_caller.py` | 4003 | `7bbc4bb99ff93c249bdcdc052c306db45fd4c886` |
| `recursive_event_ndu.py` | 15300 | `b46b2c5f8a9c17018ce0b915d0dccca0d517f8cf` |
| `worker_helpers.py` | 53465 | `97481871a5e3907985dc8bc9cbfa88364450a4d8` |

本次仍重新构建原 full677d checkpoint，与原始 checkpoint bytes、layout 和完成后的 checkpoint 全量相等；读取同一个 failed59 transport 的完整原字，只提取原来允许的参考记录，不伪造该旧失败任务的状态。

物理层保留所有原比较：实际 raw modality payload、encoder memory、initial public state、mask、F32 head/policy、hidden state、feedback、quality、integer action counts、费用/净收益、45 维 occupancy、完整 leaf/终端 law、整个 graph 的 decision/physical edges 和 terminal links。22 棵树的顺序和原始列集合必须完全相同；每列全部 127 个事件的物理字段、公有 replay event view 和 private promise view 逐值完整相等。不以短 hash、计数、摘要或相似度代替完整比较。

原来每个 domain 的 8 个 root 及各模态原始 quality floor 保留，在 p64 与 all-error-A 两端分别检验；全局 prior 仍为 1/8，使用原来 408 个指数 enclosure 保存值，不新增 exp/log/DP/LP 求解。列成员本身可能不满足 seed 条件下的质量约束，合同只保留原控制器证明的混合约束，不把单列强行解释为新可行策略。

成功 schedule 固定为 22 trees、1,672 head/生成 decode、198 reference-policy、990 act、176 advance、176 observe、1,606 terminal、64 input/target decode、2,794 event records。它们是完整成功期望；中途失败不能把这些常量写成已经观测到的完成数。

输出必须是精确 44 文件闭合 namespace：22 个完整实际 graph gzip、2 个完整 catalogue gzip、11 个源模块原字、9 个主结果/来源/资源/验证/receipt/manifest 文件。每个 actual graph 在完整列检查后立刻有界写出；不会丢弃前面完成的列。保存的是完整私有审计 graph，不把此类记录当成只含公有观察的对外 API。

## 4. 有效资源上限

| 阶段 | 内存与 CPU | 时间 | 文件 |
|---|---|---|---|
| 纯数据 stage | H 与 RLIMIT_AS 256 MiB；CPU quota ≤100%；CPU RLIMIT 100/101 秒；nice 15、单 affinity | 合作 work 100 秒；alarm 110 秒；H 120 秒 | stdin ≤1 MiB；expanded ≤2 MiB；FSIZE 8 MiB；所有 staging 文件 ≤16 MiB |
| 实际科学 service | **实际 cgroup** MemoryMax 1 GiB、MemorySwapMax 0、CPU quota ≤100%；CPU RLIMIT 480/481 秒；nice 15、单 affinity；Torch 1/1 threads | **D/R 每次 need 的有效上限为 min(100,576)=100 秒**；driver work 576 秒；publication 590 秒；service 595 秒 | FSIZE 4 MiB；44 文件 caps 合计 97,255,424 字节；共同上限 96 MiB，保留 512 KiB 发布余量 |
| 外层 launcher | H 与 RLIMIT_AS 128 MiB；CPU quota ≤100%；CPU RLIMIT 20/21 秒；nice 15 | own alarm 650 秒；H 660 秒 | FSIZE 2 MiB；NOFILE 64；有界命令 stdout/stderr |

科学 `START` 是 driver 在标准库 imports 后、实际工作之前设置的同一个 `time.monotonic()`。D 和 R 的 `START` 必须尚为 `None`，driver 只把它们赋为这个相同起点一次；不调用旧模块 main，不 reset，不替换原 need。D/R 原有 100 秒合作守卫仍然有效。它不是 100 秒 OS kill，也不意味着 driver-only 收集/发布绝不超过 100 秒；每次到达 D/R need 时必须满足这个更严格边界。初始化、输入读取、Torch import 和 catalogue 计算都会消耗这个同一预算。

CPU/RLIMIT 采用既有继承限制与声明限制的较小值，不能抬高已有硬限。science 的 RLIMIT_AS 保持继承值；1 GiB 是实测 cgroup 内存上限。实际 cgroup 在 Torch 前和完成后都必须验证，不能只相信提交参数或旧 lock。外 launcher 与 science 是两个独立 cgroup，**不声称两者合计内存只有 1 GiB，也不声称两者合计只能使用一个 CPU**。stage 和 science 串行，不与 ROOT 另一个 Torch 科学运行重叠。

22 个 graph 的压缩文件各 ≤4 MiB，decoded 各 ≤12 MiB、总 ≤264 MiB；这只是序列化/解码上界，实际峰值还受 1 GiB cgroup 约束。旧 22 个物理参考 graph 共 45,538,452 字节，只原位完整读取，不复制到新 staging 目录。新 stage 106 个已知字节文件总 12,101,261 字节，加 environment≤65,536 与 STAGING≤262,144，总上界 12,428,941 字节，在 16 MiB 内。

## 5. 最后一次最小修正：保留真实用户 HOME

ROOT 审查发现旧 launcher 模板覆盖了 HOME。本次只在尚未启动的新 launcher 删除 `--setenv=HOME=` 这一项。实际用户 HOME 由原运行环境继承；保留原任务 TMPDIR、PATH、Python 参数、全部资源属性和科学代码；旧已执行任务一字不动。

`LAUNCH_HOME_INHERITANCE_EXACT_DELTA.json` 记录这个独立单组正反精确差分，原 launcher `85b09363ecac711c05b0a6c22dc931a11f68fcd6` → 新 launcher `71d97c38716746fdc9a8f16e14c2c54dba2df689`。总 `LAUNCH_EXACT_DELTA.json` 同时包含原有修改、先前 draft 最终换行补记和此 HOME 删除，11 组；cohort 19 组、runner 33 组、stage 14 组，全部可正向和反向重建完整原字。

## 6. 静态准备证据与结果判定

最初一次静态元数据生成 `46c762 exit 1` 发现两份 draft 各少记末尾换行；`324f03 exit 0` 定位原因。只补充 metadata 精确差分，不修改 runner/science 原字，随后 `ba6144 exit 0` 成功生成包。HOME 修正为 `e0f2e1 exit 0`，全链 pin 更新为 `b8c3ef exit 0`。这些都是静态准备结果，不是科学实验。

认定本次成功必须同时满足原 stage 正常终态、原 science launcher 与科学子进程正常 exit 0、自有 unit/cgroup 回收、完整 44 文件及 manifest 全字回读、全部物理/事件/promise/source/bank/checkpoint 比较通过、资源前后核验通过，以及 carrier COLLECTION complete。保留任何失败的真实 prefix 和原终态，失败不能声明成功 schedule、全局最优、策略接受或部署。未知终态是 UNKNOWN；资源越界是 UNKNOWN_RESOURCE/准入失败，不通过延长守卫、重置起点、换 task 或增加 profile 次数补跑。

本次完整成功最多关闭“旧固定模型的实际 T forward 上 promise 接线与旧物理 law 一致”这一项。它不关闭未知 entropy source 的 uniformity/independence、真实 preaction source cost、全模态大模型训练规模、连续时间全局最优证明或可部署性等独立问题。source cost 仍为 None，source uniformity/independence 未验证，new entropy=0，weights_updated=false，acceptance_or_deployment=false。

## 7. 最终关键原字身份

以下身份来自本地完整字节；`DELIVERY.json` 进一步列出所有交付文件的正常 Git immutable blob 创建与全文回读。只有 ROOT 可以移动 Git ref。

| 文件 | 字节 | Git blob | SHA256 |
|---|---:|---|---|
| `promise_cohort_caller.py` | 23106 | `3f217ad2a7d42b1dd5c864eaed93c08b8f188a65` | `ffb20a5154a3fa39cc699784d5b6463064f5dc976b99898ea00867bf4d9039d6` |
| `runner.py` | 31688 | `df7cb2c0f1caa980b2fe4d8c183aacfaa966d6b5` | `6c596d295af52d3bcf95edd2f6d05646be38786f7d5d04de7f85f98193c46d6e` |
| `launch.py` | 22698 | `71d97c38716746fdc9a8f16e14c2c54dba2df689` | `7a7e738a04555e8349b29268bc19ef048c8735591bb8e4c4aed9a697d550b211` |
| `stage.py` | 17581 | `36db94ba60ee33065c33993cecda599cf6161988` | `2cb8aba73e09318a8744d5bc9049eae5e483dda83f29459cf5623b2d2829cc5f` |
| `INPUT.json` | 20647 | `cda24753f47fbad2f688158e2403da8404a47b28` | `024608d2b7ea6014e5e3e664c4b5277c55c7a6d63c6479c0e06e4e7fc24a4ded` |
| `RUN.json` | 3829 | `553a2825a8d27e805d7e45d5cb37b869a0774800` | `999d59d92100b187570ffdae6607e34197ffbb15af974fd14621a5509a1686c6` |
| `STAGE_INPUT.json` | 1034985 | `9eeae15fc4d0bf718fde49434bbe32bd89ea963b` | `e285e3b9df152f59d09ac0bb4e79d20c0da666545602e5141d4fb643d4c2e9a1` |
| `STAGE_INPUT.expanded.json` | 1554287 | `1a12f52ba960f221867b043806a21ba4dc8ec290` | `2cc15a75ad62ca4a54ef2c47adf31f2d14891472dba62b7d29706a780b398c7c` |
| `SCIENCE_PROCESS.json` | 4915 | `ba346c636370220c2f4e59fd0cfe2c6f56e34ab7` | `e99b813976e6eef9c486dd1a0aa6a6d82c29a18c38b1efba628ec8a9824b2ed3` |
| `STAGE_PROCESS.json` | 1035716 | `df2c1ad47346c0554e99b91229b6d667e850e436` | `f37282d4227e96de71ca1c2870185ce22aa43840794a4137de691466af0721f6` |
| `BUDGET.json` | 4709 | `44e704793d2f275d018209a2cd9b0d4414e4b2d4` | `9d6e52ef680f37a4f70c52208af8716527b5d51d13102b5e68b9cc8d701cc98f` |
| `PROCESS.json` | 4073 | `412b724e2f16894ec1e35bbc0345c1cb8d3ddb6e` | `f94608597da7577fe112d620c7b8a0cdbefba729e75abeb13a11dbecef150cd7` |
