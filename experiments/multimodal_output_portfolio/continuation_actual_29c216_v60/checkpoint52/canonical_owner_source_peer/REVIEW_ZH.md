# Canonical owner bridge：独立源码闭包与运行前提审阅

## 1. 结论和范围

**结论：`ADMIT_STATIC_SOURCE_CLOSURE_ONLY`。在这次实际读取的 227 件冻结源码中，三个指定入口的受支持装载路径未发现缺失的项目源文件，也未发现必须修改原 canonical 文件才能连接 owner 的确定问题。当前结论不等于安装、导入、模型运行、native 运行或完整新 wrapper 已获准入。**

本报告只审 `ThreeSetupSession`、`ModelPool`、`PolicyInputs` 的源码依赖、显式动态文件依赖、原 owner 预留/提交/ACK 和失败后的继续规则。作者另外编写的 opt-in entry、installer、owner adapter、运行 normal 尚不在本报告审阅范围。没有执行任何项目 import、项目函数、模型、native、H、云或 Git 操作。

审阅根为 `/workspace/library-files/hepta_private_ci_29c21622_work/runtime_hia/canonical_ndu_owner_bridge_peer_v1`。`readset/canonical_repo` 保存本次 227 件完整读本，`readset/CANONICAL_SOURCE_LOCK.json` 保存来源锁原字。下文相对路径 `N/` 表示 `readset/canonical_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/`。

### 固定来源

| 项目 | 本次独立核验结果 |
|---|---|
| main commit | `8f76f94205906ce70aeb6d8c558cb5b1524d609b` |
| main tree | `79bf0d39197a33d7b6c34f9e4bb69474bed9b583` |
| 来源锁 | 378,019 B，SHA256 `1e6ec2476c213a6d3afcb632f4d900ea340783600e429565ee1ec6d82068e03d` |
| 还原件 | 227 件，1,610,440 B；全部与锁的长度、SHA256、snapshot Git blob SHA1 相等 |
| 相对 canonical main | 53 件同字、174 件原路径缺失、0 件异字；这里的“缺失”是固定 main 的比较结果，不是当前还原目录缺件 |
| Python | 187 件均可做 AST 解析；没有导入这些文件 |
| 三入口闭包 | 86 个 Python 文件；包含 `from package import child` 子模块边和 5 个显式动态模型源 |
| 外部 import | 受支持路径的未包含依赖为 Torch 及其内部模块；NumPy 还通过 tensor 的 `.numpy()` 接口被间接需要 |

原 `STATIC_AST.json` 的 76 个节点是第一轮普通 import 图；`STATIC_CLOSURE_RECHECK.json` 扩展了 package-child 和动态边，才是最终 86 节点表。两份都保留，没有把 AST 节点数当作逐文件数学语义审阅量。语义全文读集见 `SEMANTIC_READ_SCOPE.json`；其余文件的结论限于完整字节、AST、显式依赖或原 SHA 门。

## 2. 可用入口与路径约束

| 入口 | 源路径 | 准确职责 |
|---|---|---|
| `PolicyInputs(root, manifest_sha, source_freeze_sha)` | `N/shared_capture_conditional_data_v1/policy_inputs.py` | 核完整私有 policy 输入命名空间、manifest、9 件模型资产和 6 个注册 raw 容器；按请求提供既定 past/image |
| `ModelPool(repo, bank)` | `N/shared_capture_conditional_data_v1/capture_registry.py` | 装载原选定 image/video 参数，冻结 eval/no-grad CPU 模型，保存参数与来源身份 |
| `ThreeSetupSession(...)` | `N/shared_capture_three_setup_compute_v1/three_session.py` | 在原 JointOwner 上注册 controller/image/video 三成员，先付费 setup，再按承诺计划推进、cleanup、close |

`repo` 必须指向还原的 **canonical_repo 根**，而非新 wrapper 根。项目内部有未加包名前缀的 `real_adapters`、`state_codec`、`video_adapter` 等导入，又有基于 `__file__` 的 SHA 和代码来源检查。应沿原入口的 search-root 布局装载，保持这些模块的原名和唯一实例；将相同源码随意复制成别的 Python 包名，会破坏 nominal `Binding`、`Ticket`、`JointOwner`、adapter 类型或 `sys.modules` 来源门。

原 `N/shared_capture_three_setup_qualification_v1/qualify_three.py` 提供可核对的路径布置，但它是实际资格入口，不是无模型 import 测试。它还要求其自身 `parents[4]` 等于传入 repo、原 qualification source-freeze、固定资源和外部 whole-tree 关闭保障。不能只因该脚本已恢复就调用它，或将其旧资格字段搬到新 bridge。

## 3. 动态源、source guard 与单进程模型装载

下列 5 个动态装载目标全部在 227 件读本内，原装载器的 SHA 对应原字：

1. `canonical_repo/tools/hcsn/direct_stem_20261227/upstream/config.py`。
2. 同目录 `model.py`。
3. `N/video_forward_owner_v1/original_video_v2/patch_models.py`。
4. 其 `pinned_upstream/config.py`。
5. 其 `pinned_upstream/model.py`。

两份 config 为 4,854 B / `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`，两份 model 为 13,012 B / `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。视频 patch 为 6,121 B / `41972e4cddc30cf28c394f92e5c223ae2365b1e1842b9bf00b91fd9a0f2a267b`。

`text_models.hcsn_types` 创建固定私有包，先载入 config，再载入 model；同一个进程若已存在该包则拒绝再次创建。因此新入口应在新进程中只建一个 ModelPool，随后按其原语义复用；不得在第一次初始化失败后在同进程中重新建 pool，也不得把别的已加载同名模块视作等价。视频的两个 loader 同样核固定模块路径。

两个 upstream model 含 `try: from .config ... / except ImportError: from config ...`。正常受支持路径由上述私有包 loader 提供已经固定的相对 config。裸 `config` 的 standalone fallback 不在本次闭包装载合同内，报告明确保留这两条未支持边，不通过新增任意 search root 来掩盖。model 中的旧 `SOURCE.channels_path/flow_path` 是来源说明字符串，没有沿本入口导入或读取这两旧文件的调用；不能把说明字符串误算为现役缺源。

此外独立核了 8 个 `FROZEN_IMPORTS`、4 个 owner 模块 pin、两个显式 executable 名单共 30 个成员，以及 model 源与上游 5 个 SHA。以 9 件原 storage 文件的完整 SHA 按原 JSON 元数据规则独立组成的 generation 正好为 `6135511168817d5f630446a10be4e6fde63de65ca5442b741cbbe91fee7c4aca`，与原 `pending_context.STORAGE_GENERATION` 相同。这里只有文件散列与元数据序列化，没有调用原 `source_generation()`。

## 4. 不包含在源码闭包里的实际运行前提

这些是原代码的明确要求，不是本次实际环境通过的断言。

### 4.1 解释器、库与系统

`method_origin._torch_basis` 与两套 bounded codec 要求 CPython **3.12.3**、`sys.flags.optimize == 0`、Torch **2.9.1+cpu**；codec 还要求 little endian。原 qualification 要求 `torch.version.cuda is None`、单线程设置以及明确的 OS/cgroup 资源。

原 method guard 不只检查版本字符串，还检查 Torch 的两个实际源码：

- `torch/utils/_contextlib.py`：`64fe29ee3f970cd805a97661596ef05bc680b9694d5c66a79fbf0cd28e1e5d6b`。
- `torch/autograd/grad_mode.py`：`84d64257ccd56bd1af2994d84e34f4f4b04e11a90b8b82edccfe27ce210e7318`。

它从原字编译代码对象并核源码路径、包装器和闭包；这说明普通“可以 import torch”不足以关闭运行前提。`state_codec.tree_digest`、parameter digest 和 bounded codec 调用 `.numpy().tobytes()`，所以实际 Torch–NumPy 桥也必须可用。此次没有读取或核验宿主的这批库、动态链接器或 native ELF 依赖。

### 4.2 模型资产与 policy 输入

`PolicyInputs` 要求一个完整 `POLICY_MANIFEST.json`、6 个 raw 容器和 `model_assets/` 下恰好 9 个名字：

```text
INPUT_MANIFEST.json
ORIGINAL_THREE_INPUT_MANIFEST.json
VIDEO_INPUT_MANIFEST.json
CONTEXT_MANIFEST.json
DATA_MANIFEST.json
SEALED_SELECTION.json
image.pt
image.config.json
video.pt
```

六容器为 `PAST.{train,validation,test}.u8` 与 `IMAGE.{train,validation,test}.u8`，分别覆盖固定 21/7/6 个 capture，每 capture 分别 12,288 B 和 784 B。构造器按原 manifest 准入，真正 raw 请求会完整读相应容器核 SHA 后取注册 slice，并核 typed words、frame pins 和 feature 关系。不是只 stat 就算读回成功。

已明确在原源中的资产 pin 包括模型 INPUT_MANIFEST 2,427 B / `65b7b290feb3e7182060a57a49b0410b39447afb961759977a699a8a02ac74b8`，image checkpoint 282,357 B / `d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185`，video checkpoint 33,313 B / `8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6`。其余完整 pin 来自实际原 manifest，不能由新 wrapper 发明。

这批权重和 raw **不在本次 227 件源码目录内**；其远端是否现存、当前原字与来源是否通过，本报告均未观察。输入目录 exact-namespace 也不能混入上传工具的 lock sidecar 或额外 FUTURE 文件。

需要分清两件事：原资产 metadata 可引用历史 `image.derived.u8`/`video.context.u8` 等 raw 身份，但当前 ModelPool 只装模型，不调用历史 registry 的 raw 读取；不能据这些 metadata 字段要求给当前 9 资产目录添加额外文件。AST 闭包还包含旧 `ModelStore` 的 text/speech 路径，但当前 ModelPool 没有实例化这个旧三模态 ModelStore，也不因此需要 text/speech checkpoint 或 raw。当前支持是 image/video，不能泛化成四模态已连通。

### 4.3 训练 bank 与 native

对于 `prefix_bounds_then_one_native` 的付费 planner，原 train-only bank 必须是完整非空、至多 1 MiB 的文件，同时绑定 raw `{bytes,sha256}`、canonical digest、collector/scorer source-freeze SHA 和原 contract SHA。`EmpiricalCellEstimator` 强制固定 train capture、模型 generation 和 query self-exclusion；没有有效条件 cell 就拒绝。它不是带资格误差界的真实条件 critic。

只有实际进入 `one_native` 分支时才实例化并执行 `CopyStochasticRunner`。其固定二进制为 **23,738,064 B / `16c438c52bee83a2459d6a69160c3bb1ee5e16b1080e5aafa8ef8f60e558aab2`**。此 ELF 不在 227 件源码中。固定 direct 分支和解析单候选分支不得虚报已验证或已运行 native。

ThreeSetupPlanner 将一个任务的 native 尝试限制为一次并记录全原请求/返回，失败不补跑。原 native runner 用同步 `communicate`，其流大小检查在收齐后进行，且 `start_new_session=False`。新外层仍须提供受界的实际进程树、内存、时钟及流保全条件；原 declared fee 和 resource tick 不等于完整 host wall/RSS 成本。

## 5. Owner、ACK 与失败继续的源码事实

### 5.1 先预留，后计算，后原子提交

`BudgetOwner._transaction` 使用 SQLite `BEGIN IMMEDIATE`，成功 `COMMIT`，异常时若仍在事务中则 `ROLLBACK`。连接是已有数据库的 `mode=rw`，避免错误路径静默新建；启用 `foreign_keys=ON`、`synchronous=FULL`。新建数据库采用 `O_EXCL`，其目录创建和外层文件系统关闭仍应由本次安装/运行合同另行负责。

`JointOwner.admit_batch` 在同一个事务中检查全部 predecessor frontier、action、operation 唯一性和预算，扣除资源、增加已用 operation、把所有票据对应进程置为 pending 后返回。`ThreeSetup` 的 `JointForward.execute` 必须先得到这些真实票据才调用模型或 setup planner，不能以 JSON 中 `approved:true` 替代原 owner。

`complete_batch` 核全批 ticket、原 predecessor、全部 typed payload/emission pin 和 retained 账；所有 snapshot、outbox、frontier/status、operation outcome 与 batch outcome 在同一个事务中更新。只有该调用成功返回后，bridge 才更新本地 control/member frontier 并清除 pending。这里是单宿主原 SQLite owner 的研究语义，不是跨主机共识或一般网络 exactly-once 证明。

### 5.2 两种 ACK 的边界

`committed_emission` 通过原 `read_committed` 返回已提交 outbox 原字，并核 binding、member 和输出 digest。它不自动确认外部交付。

`DurableOwner.acknowledge(run_id, operation_id, binding, emission_digest)` 是显式的 **本地消费者 ACK**：核相同 outbox、binding 和 raw SHA，首次 ACK 在事务内减少 retained bytes、标记 acknowledged 并清除该 outbox 正文；重复 ACK 返回 false，不再次退账。所有原 bridge/report 将 `external_delivery_acknowledged` 保留 false。新 owner adapter 若暴露 ACK，必须接这个真实方法及其完整身份，不能由下载成功或 wrapper exit0推导外部交付完成。

### 5.3 不可自动重放

模型、raw 读取和 planner 的 attempt 计数在工作开始前增加。planner 开始后失败会 poison；模型或编码失败会令 bridge.failed，并尝试 `fail_batch`，保留失败提交是否成功；提交返回未知则记录 `commit_unconfirmed` 并 fence 本地继续。原代码不会退款、不调用替代候选、不在失败后重放模型/native。未知实际成本保持 null/unknown，不记为零。

`restore_portfolio` 只接受已完整提交的 active/stopped 三成员组合，事务中一次增加所有 epoch；pending、failed 或 closed 不能被此入口变回可计算。`ThreeSetupSession._pre_restore` 还要求完整承诺计划与 payload，且所有尚需 initialize 的情形被拒绝，避免所谓 raw-free restore 偷读原输入。新入口不自动 restore/retry 的设计与这个边界一致；若未来另做恢复，须独立遵守原三成员全 fence，不可只恢复一个 payload。

## 6. 新 bridge 可据此采用的最小条件

1. 227 原文件原字、canonical 相对位置和正常 package 名称完整固定，运行前后按同一来源锁重新核验；不得为兼容路径而改受 pin 的原文件。
2. 当前解释器、Torch 两个 source pin、NumPy 桥和所需 native ELF 由本次真实环境观察关闭；每新进程只建一个原 ModelPool。
3. 当前 policy package、train bank 与原模型资产绑定完整原 bytes/SHA/manifest，支持信息仍限原 image/video、past-only 和固定 train 自排除规则。
4. 新任务使用独占 owner/output 命名空间，调用真实 ThreeSetupSession 与 JointOwner；whole-tree 时钟、资源、所有失败原件和 closing 独立具备本次合同。
5. 承诺计划、收费、raw attempt、native attempt、retained outbox、ACK 和终态均来自本次实际返回；失败不自动重试，未知不提升为成功。
6. 新 wrapper/installer/normal 完整冻结后另行源码审阅及 root 准入。本报告不替代该步骤，也不改变原负效用、模型未训练、新权重更新为零等原结果或研究限定。

## 7. 核验保全与未读范围

`SOURCE_READSET.json` 和原 227 文件保全来源；`STATIC_CLOSURE_RECHECK.json` 给出 86 节点、所有边、动态目标、外部 import 和文件操作定位；`STATIC_GUARD_PINS.json` 给出精确 SHA guard 与 storage generation 关系。独立 metadata helper 的首轮断言因把两个裸 `config` fallback 当作必需外部 import 而停止，失败前稿/记录保留在 `provenance`；随后完整读其 try/except 与 loader，明确分类，最终关系通过。没有运行原 loader 来消除此静态不确定性。

未审范围包括：187 文件的全部数值方法证明、所有 227 内附的旧 qualification CLI、Torch/NumPy 本体、实际私有输入和权重、ELF/动态链接器、作者新 wrapper/installer 及真实 host 生命周期。`must_fix=[]` 仅针对本报告明确读取和核对的源码闭包，不表示这些未观察项已满足。
