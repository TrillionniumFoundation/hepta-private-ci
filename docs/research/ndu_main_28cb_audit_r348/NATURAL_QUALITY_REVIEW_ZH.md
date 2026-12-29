# 固定 main 自然输入增量独立审计

## 结论与范围

本次读取固定差异 `a809850338fd53a8474991415adb501df5b9981e → 28cb55193e2fb9373c293635dd464d9910f3790b`，仓库为 `TrillionniumFoundation/hepta-private-ci`。范围仅为 `research/ndu_portfolio_continuation_20261229/natural_inputs/` 的 817 个路径、626 个唯一 Git blob、22,956,772 字节。所有原字节已保存并核对 Git blob ID、长度与 SHA256；139 个唯一 Python 均通过 AST，完成 111 件全文阅读和 28 件“已读父件＋完整差异”的语义阅读，25 个唯一文档也已全文阅读。差异链全部最终落到已读全文，未把 AST、关键词匹配或摘要当作源码全文审阅。

在此源码与保存结果范围内，没有发现使所列成功科学结果失效的 P0 矛盾。发现 4 份 START 保存值的 uint64 精度不一致，以及 2 个旧 bridge 错误处理分支的首错保留缺口；均在下文保留。其余结果有明确进展，也有必须保留的负结果：

| 问题 | 固定 main 中已观察到的进展 | 仍未由这些原件证明的范围 |
|---|---|---|
| 真实输出 | text/image/speech 原模型，加上 video V2 的真实张量预测与持久化 owner | 同一个输入或语义上下文同时产生四模态输出 |
| 控制与实际执行 | joint_real 已使原生 NDU policy、controller 状态、真实模型状态和 outbox 同事务接合；恢复时不重新规划 | video 尚未接入该 joint controller；外部收件人的 exactly-once ACK |
| 视频质量 | 两个固定种子的 HCSN 与 MLP 均优于 COPY，6 个 test capture 的种子均值也均优于 COPY | HCSN 优于 MLP；语义理解；全模态质量优势 |
| 条件风险 | 有固定有限图、区间值、实际付费控制执行 | 当前图每边一个确定后继，方差为 0；未识别真实非退化条件 law |
| 训练 NDU 反馈 | V2 有真实 1600 次 MSE 更新；控制器实际消费 NDU policy | 视频训练损失仍为 MSE，没有把统一 NDU 反馈接回训练 |
| 费用 | 原价表计入 encoder/decoder 的实际 dense Linear MAC、root call、cell event、逻辑输出量及 planning work | 完整硬件 FLOPs、非线性/scan/SQLite/序列化/墙钟的统一真实效用价格 |
| 完整付费优势 | completion 原目标下三预算都胜已列基线 | 换成预声明 holding 目标后，计入 planning fee 的 native 在三个预算都输最佳基线 |

本次 18,136 项保存数据检查和 45 项 provenance 检查完成且无失败；这表示检查程序与输入关系通过，不表示下列精度发现已消失。所有项目入口、模型、F/B、native、求根、参考 oracle、FD 与远端 H 调用均为 0。作者历史执行和历史审计中的求根/模型结果只作为原件阅读，未由我重放。

范围不是“626 个 blob 每一字段都做完语义证明”。最终 ledger 中共有 295 个唯一 blob 具有源码/文档全文或选定保存数据语义核验标记，其余条目明确保留为原字身份/语法核验。该标记逐路径可查。先前的 647→a809 审计、全仓 1755 路径库存以及其它 Rust/neuron/cell/tools 批次均未混入此结论。

## P1：四份 START 的大整数保存精度

下面的差异仅为“保存的十进制 fingerprint 减去保存 digest 前 64 bit 的整数解释”。由 digest 算出的数不是从服务器重新取回的原始 uint64，也不得写回替换原件。四份保存值均与推导值落到同一 binary64 值，符合经过不精确 Number 往返的现象；本次没有追溯到具体发生舍入的工具层，因此不把原因写成已实证定位。

| 原件 | job ID | 保存的 fingerprint 十进制 | digest 前缀的整数解释 | 差异 |
|---|---|---:|---:|---:|
| holding START，blob `ae493ad49f7934ff9768de84ea26a7dbd53ae803` | `1a2c2b94371-49c7-18313` | 8551265897028411000 | 8551265897028411337 | -337 |
| joint_real START，blob `dc1aeec261c988550890e5090cd5b6a33e7e8ef4` | `1a2c2b46766-49c7-18270` | 14268187248046727000 | 14268187248046726866 | +134 |
| video_owner START，blob `cf53eff51ab11fed6c799a3dbc5c2ebd05c6208c` | `1a2c2aad2e0-49c7-1810f` | 14800898803792083000 | 14800898803792082509 | +491 |
| video 输入准备 START，blob `f1b49aa308e1b755ff0c67924730387ceadeb05c` | `1a2c2883ff0-49c7-17cff` | 5019463094740931000 | 5019463094740930862 | +138 |

完整 request digest 分别为：

- holding：`76ac3306dc4a5fc93130ecc8bf189fdb00095e454977a74f25009e7a805bc63d`。
- joint_real：`c602c8b4bc955ed24f5cbdd5ea5810d6e9447a1dca011dff684880d39db80344`。
- video_owner：`cd675b0b2487f64d1789f65861565a52cf1edaf00c1494759b05507c72d5407e`。
- video 准备：`45a8b7172537512e5e041df64cad6130b641c9422132ff3f7cfd26639ff5ed92`。

完整 digest、job ID、原状态、结果身份仍可关联；原 START 不能称为 fingerprint 的无损回执。10 份检查对象中的另 6 份前缀核对一致。4 个原始文件原字保全，`PROVENANCE_AUDIT.json` 使用十进制字符串保存检查值，未经过 JS Number 重新序列化原件。

## P2：两个旧 bridge 的错误收口缺口

`durable_bridge.py`（blob `c0ef0d7b615d1db9c7f556bb21dd4c7170249d02`，7254 B，SHA256 `2cf30594196dd9ed62cd88af617e28698662923f5189182f54a7f5c069fc4bbd`）在模型执行或编码异常后，直接调用 `owner.fail_pending(ticket)`，随后才追加失败 physical_history。如果数据库失败标记也抛错，调用者收到的是后一个错误，失败历史追加无法完成。

`owner_bridge.py`（blob `88a4dd4ec0a330ed9cb4b61cf7d28f3296c604a4`，5497 B，SHA256 `7dc9ae8bb9a034ced032e28e1964036f005beec9d467bdfe2389b6db0cffd516`）的对应分支直接调用 `owner.complete(...,"failed")`，具有同样结构。

这是明确的异常路径源码缺口。原 Python 异常链可能仍含主因，不能说原异常必然完全丢失；问题是首错没有独立保留，且后续结构化 physical_history 可被跳过。本批成功实际没有观察到这个双异常，也没有据此否定成功的 costs/状态比较。后续修订应独立保留 primary 与 cleanup error，不能重写旧结果。当前 `joint_bridge.py` 已把对应 secondary fail-batch 错误单独收集，证明此缺口不是所有新接口共同存在。

历史 transport 的直接子树枚举、缺少 STOP 确认和 artifact 早读版本也已完整读到；当前采用的 dedicated subreaper 或固定同 session 清理版本与它们逐字区分。不能把历史失败源码当当前成功路径，也不能把当前固定子进程树的资格扩大为任意第三方 callback 的通用隔离保证。

## Video V2：实际质量进展、数据冻结及完整两种子结果

本节路径均相对固定 head 的 `research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/`：

- `source/CAPTURE_SELECTION_V2.json`，blob `41e45b52776c842afd3dc9fb56297bab13026666`，2375 B，SHA256 `6c9cda520387a7a0e9e26514c40f86b78808a029ba1d9150cf47a3984c6fcbf3`。
- `source/PREPIXEL_SOURCE_FREEZE_V2.json`，blob `297ab321e1ab99265253e941e82384bcf7089df8`，3852 B，SHA256 `43153f1f7fa3eda6c5dfeb88c379ea67dc2834f8902cb688aa9d29be67b59305`。
- `source/PROTOCOL_V2_ZH.md`、`source/train_video_v2.py`、`source/video_metrics.py`、`source/patch_models.py` 提供选择规则、训练/评估次序和实际模型。
- `data/PLAN_FREEZE_RECEIPT.json`，blob `d556656bd35d805de5ef13c74761baae94f750e4`，963 B，SHA256 `849ff9a38f2e42d0db259741dcb6004285ee86405664a772f0e3a36b19f33e71`。
- `data/DATA_MANIFEST.json`，blob `9ae4d90f737a02c54b439cddded1a73df24e6bf8`，2858 B，SHA256 `c2e6505fd848d7282475fd367aa534843ff576d5e7d197dcf3defb1f332bc16d`。
- `actual/results/QUALIFICATION.json`，blob `bccaad8ae3f05d4560eec2a526438e4f2ea17b56`，703714 B，SHA256 `f8b10b1d8d60f05ecc9b7e47466ab2376921022e043c3901801d6dde77a7c6ac`。
- `actual/results/{hcsn,mlp}_{2993,2995}/TRAINING_RESULT.json`、各自的 `TRAIN_PROGRESS.jsonl` 与 `SELECTED_QUALIFICATION.json` 保存四个完整训练和资格结果；每臂 5 个 validation checkpoint，不能只读入选行。
- `actual/results/SEALED_SELECTION.json`，blob `8ccfd00fd73dba6a17c91cbf423cd972148878ba`，1801 B，SHA256 `745d4cbda47f265e4a036d7aebf142fbf6c4fee08fe271fba1b76370c20ace21`。

**冻结的精确 UTC 时间：在上述发布的 selection / prepixel freeze / plan receipt 中不存在该字段，本审计不能恢复。** 已证明的是内容身份和源码内的操作先后，不能用 Git 发表时间替代实际冻结时间。计划文件 `CAPTURE_PLAN_V2.json` 为 273544 B、SHA256 `7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f`；receipt 声明冻结当时 pixels_read=false、models_executed=false。完整 plan 原字不在此差异公开文件内，不能据其声明哈希冒称本审计已读回 plan 或 JPEG。

新选择排除了旧 V1 的 8 个 capture 和另 8 个已有第三方 capture。剩余 official train 全用于 train；剩余 official val 按字典序偶数索引分 validation、奇数索引分 test。固定 21 train、7 validation、6 test，共 34 capture、816 JPEG；每 capture 24 帧，4 context→4 future，RGB 32×32，17 个重叠窗口。

六个 test capture 为 `bmx-trees, car-shadow, dance-twirl, horsejump-high, libby, scooter-black`。`test.npz` 声明 372130 B、SHA256 `f2c5f8e4d4d15a21b31ee2bd76e6f81808c92ac9679fae62d0dfbdbad18c72e6`；原 uint8 数组 shape 为 [6,24,32,32,3]、raw SHA256 `cd8a139ec514cf19d2fa2015312c16462c8f1215b573712d68eb125a7166b668`。这些是保存的输入身份，不是本审计重新读取私有媒体。

训练入口先完成四臂、写完整 selection seal，再将 test tensor 送模型计算测试指标。预处理阶段已经解码全部 test JPEG，transport 也会读取 test NPZ 字节做身份核对；因此正确表述是“选择后才做 test 模型评分”，不能写成“此前从未读取任何 test 文件”。本审计没有新增 OS 级文件访问轨迹。六个 test capture 现已公开观察，后续复评不得再称新的 holdout；重叠窗口也不是独立样本。

原作业 `1a2c2004190-49c7-16709` 在 ROG 上完成，Py3.12.3/Torch2.9.1+cpu、2 CPU/2 GiB；并非 Colab 实际。两 seed×两模型×400 步共 1600 次更新；每 seed 的 HCSN/MLP 使用同一批索引流，batch8、AdamW 0.001、grad clip1。检查点 0/50/100/200/400，validation MSE 最小，平手取较早 step。

| 臂 | 入选 step | validation MSE | test MSE | 已存梯度更新秒数 |
|---|---:|---:|---:|---:|
| HCSN 2993 | 400 | 0.003199025692878153 | 0.009725623136563034 | 9.567085641967424 |
| HCSN 2995 | 200 | 0.0032405369071085714 | 0.009829453985708718 | 8.410608891033917 |
| MLP 2993 | 400 | 0.003025775029958147 | 0.009559629192578857 | 0.9454233739670599 |
| MLP 2995 | 400 | 0.0029991495101350193 | 0.009513757851858654 | 0.9573199370206567 |
| COPY last | 无训练 | — | 0.010498451034763283 | — |
| clipped constant velocity | 无训练 | — | 0.02636322979811853 | — |

HCSN 种子均值相对 COPY 为 -0.0007209124736274066，MLP 为 -0.0009617575125445286，二者按 capture 的种子均值均为 6/6 改善。MLP 的总体 MSE 更低，6 个 capture 中 5 个优于 HCSN；HCSN 仅在 libby 的种子均值更好。完整 6 方法×6 capture 数值见本报告附表；窗口与 horizon 全行仍在原 QUALIFICATION 中，未删反向结果。

每 item HCSN 2193408 dense MAC / 8 root call / 448 cell event / 28672 基础逻辑状态字节；MLP 762880 / 8 / 0 / 17408。HCSN 6656 allocated parameters 中任务 active 为 6112；末层 544 个 gate/out 参数无梯度且无变动，但其前向工作仍执行并计费。每个 context 帧的梯度非零、reverse/swap 干预有变化、reload/state continuation 原比较误差为 0，属于因果接线和保存恢复功能证据，不能当作语义理解。

私有 primary selected 权重声明为 33313 B、SHA256 `8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6`，state-dict digest `a830a48f9b786f1fd89807a42aedf1d8fa09c1d794fdfc97d72f767ea1d86f1e`。video owner 复用的是 HCSN2993 step400，不是 test 后改选。历史 505/309/2 JPEG 获取序列的两个失败与最终补齐记录均保留；本次无网络媒体读取。

## 持久化与 joint_real：哪些旧缺口已闭合

所有下列“实际”均指仓库原作业，非本次重新执行。主结果原件：

| 范围 | QUALIFICATION Git blob | 字节 | SHA256 |
|---|---|---:|---|
| durable_state | `9687e0621eb67d763e87f8217b631e210c056db4` | 24187 | `babb3de8cc21266ea62ba05847365e30531c40995871e0e44d00df28d1fa1373` |
| joint_state | `73064b3e62cc1d7e788909698ee2a7b242804f67` | 36846 | `72cdbf7ec07d2220f22c0aef2dd76c7961065dd31b36c03765033b353ee88a31` |
| durable_real | `285db820fab63d74afdc510cde582ec762c8485d` | 357193 | `851619f8a8034f60919a918c69b02b608bd72a21424813187f54339298a74688` |
| joint_real | `d3c6d20538e30035a25c2b27eb07b01e3acb66ac` | 1007359 | `3b696b95bc5b2234e441cc2f5d71075e48bd4614076f3829d8513af34d2d66a2` |
| video_owner | `ce2615f19012c8ad1186b3736dbdeeb9e49d6653` | 450494 | `566c444d5a5f94f01d0a57ec977835fad5480ffd88e76452dfd8b564d433f5c5` |

### 从 synthetic owner 到真实模型

durable_state 的 17 项记录包括 3 个实际退出点、4 对并发 child 的竞争和 fresh recovery；没有模型调用。joint_state 的 20 项记录包括 16 个正常/拒绝情形、退出码 65/67/69 的三处进程崩溃和 4 对并发竞争。mid-commit 的独立 reader 看到整对旧 snapshot；after-commit 的新 PID 通过 owner 恢复；不能扩大为断电或分布式事务测试。

两个 cloud lifecycle 必须分开。durable_state 的 sunfo 科学成功，但最终保存路由为 RELEASE_PENDING/FIXED_RUNTIME_NOT_FOUND，complete_lifecycle=false；相应最终 receipt blob `705c015ae0d8753cbf33ec350b490efdd8692800`，其 observation 为 2026-12-29T14:17:38 UTC。joint_state 的 tomas 原路径已 COLLECTED 且 release confirmed，最终 receipt blob `0e6803709390045dd466c107d34497d612b50be4`。两者都是历史状态，不能代替现在的 readiness 观测。

durable_real 作业 `1a2c2368f06-49c7-16f7a` 将真实 text/image/speech 的 payload、frontier 和 emission 放入持久化事务。第五个 text byte 的 transaction 已返回、bridge 未返回时退出 61；原 crash PID 1470474、resume PID 1470517。恢复目录没有四个原始输入文件，raw loader 为 0，也没有手动 tensor snapshot 恢复。完整 36 actions、12-action prefix＋24-action suffix 的因果投影、费用和最终状态原观察一致。这闭合的是已完成 commit 的恢复，不允许对未确认实际执行的 pending 操作自动退款或重试。

| durable_real 口径 | dense MAC | root calls | cell events | 逻辑输出字节 |
|---|---:|---:|---:|---:|
| 一次完整请求组合 | 2532864 | 20 | 171 | 19536 |
| crash prefix | 2023936 | 7 | 160 | 5 |
| resume suffix | 508928 | 13 | 11 | 19531 |
| 整个资格：direct reference＋uninterrupted＋crash/resume | 7598592 | 60 | 513 | 不当作一次部署输出量 |

### joint_real 的真实 policy 入口

完整目录前缀为：
`research/ndu_portfolio_continuation_20261229/natural_inputs/joint_real_forward_v1/frozen_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/joint_real_forward_v1/`。

- `ndu_controller.py`：blob `5f1cdb330545a8502abd8d556f07ad1a57f34732`，11684 B，SHA256 `983fb3153efcac518fa8dd8178dd4145f2fd2683ea58420f15a06b600de6e111`。
- `joint_bridge.py`：blob `93227e72aece62a0e3883d71bf9c361b71cd80d0`，12425 B，SHA256 `fd5521cbe54d61a39e71b2fd38f7c7dfa068aa1bba7efdb0c02df45f4d6cd734`。
- `qualify_joint_real.py`、`qualify_full.py`、`child_actions.py`、`qualification_common.py` 为实际固定入口与完整失败上下文。
- `joint_state_v1/joint_owner.py` 及对应 transaction 模块位于同 frozen_repo 的 natural_inputs 依赖树，完整身份由 SOURCE_FREEZE_V2 接合，未从当前工作树取未冻结版本。

原作业 `1a2c2b46766-49c7-18270` 只有固定 1,610,000 MAC 预算：2082 个持久化 policy 条目、36 slots、34 service actions＋2 WAIT、39 batches、74 个 member operation。controller 与参与模型在同一批事务中提交，restore 先验证所有成员 binding 再整体更新 epochs。最终 revision 为 controller39/text32/image2/speech1。

原 normal 执行和原 crash setup 各调用 native 一次，resume 为 0 次。crash PID1743399 在第五 text byte 已 joint commit 后退出71，fresh PID1743470 恢复同一保存 plan。恢复时 text 输入不存在、text raw load0；image 尚未 initialize，允许并实际读取一次 image raw；speech raw0。因此不能将它误写成“三种 raw 输入恢复全 0”。父级为了审计读取 DB 的行为也没有隐去。

| joint_real 口径 | dense MAC | root calls | cell events |
|---|---:|---:|---:|
| normal | 1607168 | 18 | 107 |
| crash prefix | 1114112 | 5 | 68 |
| resume suffix | 493056 | 13 | 39 |
| 全资格两份完整运行 | 3214336 | 36 | 214 |

原模型参数、RNG、完整 tensor/state equality 与 source/input 前后一致性均有保存门。我的保存审计核对相应 counts、布尔门、因果记录、成本和身份关系；私有 tensor/SQLite body 未在本批重新取回，不能把历史 Tensor 比较说成本次的新数值复核。

该实现实质闭合了旧 completion profile 中“controller 更新和模型 snapshot 分离”的 post-commit 缺口。仍是三个独立请求、确定成功后继；speech 在该预算下停止于未初始化状态。局部 outbox 重读/ACK 不等于外部物理投递 exactly-once；pending 未确认操作、机器断电及分布式恢复仍不在实际菜单内。

## Video owner 已实现与尚未接合的位置

原作业 `1a2c2aad2e0-49c7-1810f` 实际使用上节 primary V2 权重和 train/bear 的首四帧 context，不做训练或质量重评。四种模型确实都输出：视频八步为 initialize/readout/advance/readout/advance/readout/advance/readout。最后 neural state 使用第三个预测帧反馈后的状态，history 保存第四个输出，没有偷偷再 advance 一次。

源码入口在：
`research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1/frozen_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1/`，
重点为 `video_adapter.py`、`video_store.py`、`forward_common.py`、`forward_full.py`、`forward_child.py` 与 `qualify_video_forward.py`。它们使用的是 `DurableOwner` 和逐成员恢复，不是上节 `JointOwner / NDUController`。

| video owner 口径 | dense MAC | root calls | cell events | 逻辑输出字节 |
|---|---:|---:|---:|---:|
| 四请求完整 44 actions | 4726272 | 28 | 619 | 68688 |
| 其中 video 8 actions | 2193408 | 8 | 448 | 49152 |
| crash prefix 16 actions | 3394048 | 11 | 480 | 24581 |
| resume suffix 28 actions | 1332224 | 17 | 139 | 44107 |
| 全资格三份完整运行 | 14178816 | 84 | 1857 | 不当作一次部署输出量 |

实际 crash 在 video:003 第二帧 commit 已返回、bridge 未返回时退出62，PID1731237；fresh resume PID1731259 恢复该帧 outbox，再执行剩余28actions。五个 raw 文件不存在、raw load0、manual snapshot read0。31 个主门、15 个父拒绝、2 个恢复拒绝全部保存并通过。NEW STOP 确实 0 模型/0输出，但不是已经完成视频服务。

现有接口不能通过只增加 `video` 名称便直接接入旧 NDU 图。旧 events 上限171，小于 video initialize 本身256；四请求全部完成要44actions，含 terminal 的层数45超出原 native cap40。保存的 `REACHABILITY_METADATA_V1.json` 还给出 accounting-ceiling/horizon36 图40446states/maxwidth2478/162956edges，超过旧4096/128/16384；本次只读该 metadata 和完整枚举源码，没有重新枚举或运行 planner。新 profile 必须显式处理这些边界，不能把旧资格覆盖悄悄扩大。

这条路线的最短缺口已从“是否存在真实视频 adapter/持久化输出”缩小到“把已有视频状态接入统一、可行且经资格的 controller”。若当前任务仍是同输入四模态生成，还必须另外提供共同 observation/world 的数据协议；四个分别来源的样本同进程运行不形成共享语义上下文。当前各自质量标尺也未统一：视频像素 MSE、语音误差、文本任务分数不能直接跨模态相加。

## Completion 与 holding：必须并列保留的付费结果

completion 原 `QUALIFICATION.json`：
blob `5062a798d02f2949e1a95377925d1961e57946c0`，69211 B，SHA256 `d37137f3388bdbebc7ff97df9b2b13c525bee7f1d2580d4839a60716cb1d4fb1`；
作业 `1a2c2486c77-49c7-1729e`。

holding 原 `QUALIFICATION.json`：
blob `194cea6b5506f3a0b5a6c4133d1828690d16d92c`，224813 B，SHA256 `88c880a350bff7656de2445d50bd05c3b63dbfc3c904e96be75d661d3c382897`；
作业 `1a2c2b94371-49c7-18313`。

两项各为 3 预算×9 policy＝27 runs×36 slots，共972slots；各6 native调用，其中3部署与3事后固定路径比较。另有16 malformed拒绝与1次已收费的故障。审计没有隐藏失败的 quote，也未将 quote 当实际已完成的矩阵工作：故障 reservation 为 image.initialize 的254464MAC/1call/28events，实际hook为0MAC/1call/28events，原 reservation 不退款，retry 不产生额外工作。

completion 的目标是预声明完成服务 CU：未完成 text/image/speech 的终端损失为0.6/0.3/0.4，另计 owner 操作和资源价格。每个图边只有一个后继，虽然 β 非零，Var=0。setup fee 用实际部署 native work 加固定10000000ticks，每CU为10000000000ticks；事后审计 work 不重复塞回部署费，也不反馈到 policy。该单位尚不是由外部偏好或真实风险标定得到的公共效用。

| completion 预算 | native 完整付费区间 | 最佳已列 baseline 完整付费区间 | native 初始 WAIT | native work |
|---:|---|---|---:|---:|
| 1000000 | [-0.46628978494332807,-0.46628978494326623] | [-0.4705594047076594,-0.4705594047075989] | 34 | 538792 |
| 1300000 | [-0.3106600636085433,-0.31066006360850223] | [-0.3160868701964626,-0.3160868701964226] | 32 | 2071408 |
| 1610000 | [-0.21651026527425282,-0.2165102652742259] | [-0.21655203578909613,-0.2165520357890692] | 2 | 5423950 |

三个预算都是8/8胜已列 baseline，但和最佳 baseline 的非 WAIT 服务序列相同。这里是原目标里的付费时序增益，不是内容改善或随机风险分散。负效用在折现下可能向0漂移，这也是必须约束真实 clock/等待费用的原因，不能拿“等待更久得分更高”替代输出质量收益。

holding 是另行冻结的新目标，不能当作原 completion 结果的事后改写。其 phase holding 权重为按原 binary64 ρ 的精确有理数计算的 `ceil(Δ·ρ·cost_ticks)+256`，初始 holding 为5856052ticks；完整保存结果取消了 native 路径中 WAIT 后又 service 的相邻倒置，但 planning fee 使 native 在三预算都输最佳 baseline：

| holding 预算 | native 完整付费区间 | 最佳 baseline 完整付费区间 | native work | native胜 / baseline胜 |
|---:|---|---|---:|---:|
| 1000000 | [-0.4808042495187233,-0.4808042495186613] | [-0.4807513123823416,-0.4807513123822796] | 538776 | 5 / 3 |
| 1300000 | [-0.32491972108364187,-0.32491972108360184] | [-0.3247163340521689,-0.3247163340521288] | 2071356 | 3 / 5 |
| 1610000 | [-0.22532894545519278,-0.22532894545516563] | [-0.2248161723854605,-0.2248161723854334] | 5423842 | 4 / 4 |

最佳 baseline 分别为 priority_speech_image_text、priority_speech_image_text、greedy_completion_per_remaining_mac。三个预算都是开发菜单，不能择其一当新测试。有限 DAG 内的近最优区间不等于含求解成本的元策略也优于简单 baseline。

两项各自部署模型合计26725376MAC/174calls/1889events；加原 direct reference 与故障hook后，各为29258240MAC/195calls/2088events。encoder/decoder及即使无任务梯度仍执行的模块不得省略。当前计费轴确实绑定这些工作，却未声称涵盖非线性、scan、序列化、DB、系统调度全部成本；墙钟 timing 有记录，尚没有校准成同一效用单位。

后续独立 `holding_exchange_20261229` 的 4 原件与4628行记录属于 Root 刚交付的新任务，不在本次817路径结论里。本包封存后再独立审，不预填其检查结果。

## 方法、覆盖 ledger 与复用边界

`AUDIT_SAVED.py` 是本次独立编写的 stdlib 保存数据审计器，26660 B，SHA256 `125112721ba851ee5c489c7b12c44d4f4ab38b74a40f11930d742e3ddaaa1e3a`。它只消费固定 Git 文本/JSON，执行一次，exit0；结果 `SAVED_DATA_AUDIT.json` 为2919400 B、SHA256 `873717026a59075cb1f19aabe8e0266505f3668f113c7ad098d8a5f5562021af`，18,136 checks，无异常。原工具回执完整保存。

`AUDIT_PROVENANCE.py` 为10608 B、SHA256 `aa6a976556aaaad0ebac1646139fa0a9ac8cb9e8f7c4e35c00a5463302ffc4f7`，执行一次，exit0；45 checks，无异常，并报告4个精度观察。没有为消除发现重跑科学或改阈值。

主要覆盖：

1. 54个 completion/holding run 的1944个 slots：合法动作、progress、资源/owner 配额、收费与实际hook、故障 reservation、全部比较方向。
2. 保存的48个 native-minus-baseline 区间相减及符号；没有重算 NDU root。作者独立审计源码里的60位 Decimal backup只阅读、未调用。
3. V2四份400行训练日志：1600更新、每行8个batch index与流hash、同seed批次一致、5checkpoint选择、20组validation和6组test完整均值层次。原 decimal 字段先解释为已保存 binary64，再用 Fraction 对均值关系核验；最大差为19/2449958197289549824，约7.755234363190432e-18。所用门是预写的舍入诊断范围，不是新质量优势门，也不是从预测像素重新评分。
4. 17/20项synthetic owner原记录和JSONL接合；durable_real/joint_real/video owner完整prefix/suffix、两种pid、source/input身份、主门与拒绝范围。
5. 七个公开 scientific SOURCE_FREEZE 闭包逐件接合；完整 139 Python 和25文档阅读。作者 archived-reader 源码中的私有ZIP、SQLite、checkpoint hash检查，不因读到脚本就算作本次重新执行。

最终 `PATH_LEDGER.json` 为856882 B、SHA256 `b55021202f52f1f172ba3f817d61bbc777e294e83cd99c6cb6e92510193f3f0f`；`BLOB_LEDGER.json` 为359530 B、SHA256 `40818d8714740cce5ad80779305d67c3e54e200db1d41a8787934cc98ebc3579`；`COVERAGE.json` 为2773 B、SHA256 `d56a342b9bfdc8a508edc24abb7012c5a2674087c02e372b9d80a5109fc361df`。stage84原ledger和原工具回执另存，不覆盖此前“84/139”的真实中间状态。

| 目录 | 路径数 | 唯一 blob 数 | 有全文/选定保存语义标记的路径 |
|---|---:|---:|---:|
| completion_ndu_control_v1 | 161 | 152 | 70 |
| durable_real_forward_v1 | 72 | 66 | 41 |
| durable_state_v1 | 57 | 44 | 21 |
| holding_deployment_v1 | 133 | 121 | 70 |
| joint_real_forward_v1 | 115 | 99 | 53 |
| joint_state_v1 | 65 | 61 | 31 |
| video_forward_owner_v1 | 129 | 115 | 60 |
| video_prediction_v2 | 85 | 80 | 59 |

目录间有相同blob，不能把各目录唯一数相加当全体626。公开数据中的一个零字节 `video_forward_owner_v1/routing/EVALUATE_STDOUT.json` 是取消的readiness输出；它没有提供成功readiness结果，本包保留其零字节身份和取消状态。

### 可以直接复用的进展

可复用的是已冻结的真实 adapter、状态编码/摘要、付费 admission、固定 policy 与 joint事务、明确的 outbox/local ACK、视频因果八步协议及强baseline；无需重发旧资格来“证明代码存在”。组合新资格应复用同一原件并绑定新的 source/profile/menu，保持完整模型激活费用、同一公共信息和真实期限。

统一 NDU 下一步仍需要外部任务定义：固定效用、真实世界 law 或有标定误差的估计、输出与任务质量之间的关系、同条件信息下的行动集和实际clock。不得把 actor 生成的新内容当作自动揭示 hidden target，不得让预测 law 或自报费用自由变化来抬高预测效用。当前所有 single-success 图均只有一个后继，不能拿其数值通过替代非退化条件风险资格。真实encoder/decoder已计入现有dense轴；其它计算与I/O的价格未知时应留未知或符号阈值，不能报“全工作净胜”却省略它们。

视频V2是在新数据、模型与训练菜单上的进展，不覆盖旧V1及其28F residual-mix诊断。旧诊断独立peer blob `afaae8b94f72326bbff86256719925b3a0d2ed61` 的结论仍保留：train γ 为HCSN0.8676432977852819 / MLP1，旧validation COPY-minus-mixture分别为-0.00015910212676539836 / -0.00013067066429826076，两者仍输COPY。该peer与本次817范围分开，不重复打包其预测字节，也不把它的旧validation叫新test。以前静音、均值、bigram、STOP对照及负结果的证据范围也保持独立。

### 保全交付说明

本次原始626个blob与817路径映射均在审计专属目录保存，不修改共享checkout。完整 corpus 如以压缩成员交付，内部只包含本次已验证公开Git原文及映射；解码/回读仅做字节身份检查，不导入项目。完整private媒体、权重、SQLite和外部native ELF均不在本包，不能因发表了它们的SHA就声称已回收其body。

普通Git refs、原请求、原START、科学源和原actual均未改写。主报告、脚本、全部检查输出、原工具回执、stage84与最终ledger、28份完整delta和原件身份共同封存。报告中的“通过”始终带相应源码/保存数据范围，没有宣布生产资格、全参数神经全局最优、所有blocker关闭或新的科学执行成功。

## 附表：V2 六方法的全部保存 capture / horizon 均值

下表直接转录同一完整 QUALIFICATION 的既有字段；本次没有产生预测或新增评分。

| capture | COPY | constant velocity | HCSN2993 | HCSN2995 | MLP2993 | MLP2995 |
|---|---:|---:|---:|---:|---:|---:|
| bmx-trees | 0.015685218485867545 | 0.04463697364460946 | 0.014834773054381186 | 0.015083376506856865 | 0.015019082336196332 | 0.01483234032140883 |
| car-shadow | 0.005306252965887479 | 0.01029424828280921 | 0.00481850136500976 | 0.004793469964810676 | 0.004521711594965805 | 0.004560736105464665 |
| dance-twirl | 0.00979706571202425 | 0.020832693412609 | 0.009150542684862765 | 0.009208591420674615 | 0.008913156990373027 | 0.008918492539223988 |
| horsejump-high | 0.006730727583612015 | 0.013043598558204658 | 0.006075125478565875 | 0.0061895019330029085 | 0.005844698845259704 | 0.005755875364809273 |
| libby | 0.010041051802060986 | 0.03623639167820336 | 0.009224776810378173 | 0.009311185783202398 | 0.0095887314986126 | 0.009474581527653512 |
| scooter-black | 0.015430389659127422 | 0.0331354732122755 | 0.014250019426180446 | 0.01439059830570485 | 0.013470393890065662 | 0.01354052125259165 |

| method | horizon1 | horizon2 | horizon3 | horizon4 |
|---|---:|---:|---:|---:|
| copy_last | 0.0038670584547345187 | 0.008879730251669195 | 0.01289829629073328 | 0.016348719141916133 |
| clipped_constant_velocity | 0.0061568748945014275 | 0.019454788580330624 | 0.03326579891666334 | 0.04657545680097874 |
| hcsn_2993 | 0.0037441098966249724 | 0.008377196546638854 | 0.011923337442588128 | 0.014857848660400184 |
| hcsn_2995 | 0.0037618108436193033 | 0.008449591601025146 | 0.012051259495391467 | 0.015055154002798955 |
| mlp_2993 | 0.0036524091690958945 | 0.008198355639833958 | 0.011718933983358413 | 0.014668817978027163 |
| mlp_2995 | 0.00364403880585303 | 0.00817357104611528 | 0.011661961252752815 | 0.014575460302713481 |
