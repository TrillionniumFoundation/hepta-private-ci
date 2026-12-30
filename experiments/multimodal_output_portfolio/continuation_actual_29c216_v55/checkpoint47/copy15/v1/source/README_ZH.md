# Copy15 部署源码闭包与有限导入资格

## 交付结论与边界

本包解决已审 main `025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d` 中的源码部署缺口：Copy15 实际冻结的 133 份文件共 941,171 字节，现在全部以原字保存在 `source_repo/`。其中 53 个规范路径在该提交已经同字存在，80 个规范路径缺失；没有任何需要覆盖异字的路径。80 个缺件均能从同一提交已发布的 `shared_capture_copy_catalog_v1/evidence_v1/frozen_repo/` 找到相同 Git blob，不需要接触原 host 的私有模型、raw 输入或 owner 数据库。

这是**源码闭包恢复和可执行检查源交付**。本次没有导入任何作者模块、没有调用模型／native worker／旧 qualifier，也没有修改规范仓库或 Git ref。未来的 import、复制与部署 actual 均为 null。`SOURCE_RECOVERY_RESULT.json` 中的 passed 只表示原字节和来源闭合；不能读成新的运行资格。

原始 `SOURCE_FREEZE_V2.json` 为 49,816 字节、SHA256 `57eb3ed6941be25031cd1b05297313d66882bfb1d11f814bc793f73dc902debe`。本包的 `ORIGINAL_SOURCE_LOCK.json` 逐件锁这 133 个相对路径、完整字节数和 SHA256。所有原 Python、JSON、文稿和 prerequisites 原字保留；新增控制器全部在 `controls/`，没有在 133 个原文件中插入补丁。

## 实际来源如何闭合

`SOURCE_RECOVERY_PLAN.json` 和 `CANONICAL_CHANGE_PLAN.json` 把每个规范路径连到固定 025e donor、Git SHA1、SHA256、字节数及 `source_repo` 内原件。39 行复用了此前审计已完整保存的原文，其余 94 行对应 88 个唯一 Git blob，以只读 base64 fetch 取回。所有 88 个新工具原封套在 `originals/git/`；复用的原工具封套也完整复制到 `originals/reused_git/`。不是仅保存 descriptor。

base64 工具返回采用 MIME 换行。最初本地元数据解码器把带 LF 的 base64 直接传给严格解码而拒绝，未运行项目代码；该失败脚本与失败记录在 `provenance/metadata_decoder_first_attempt/`。后继只允许 base64 字母表及 CR/LF，去 CR/LF 后再严格解码，并核原长度、SHA256 与 Git blob SHA1。该本地运输修正没有修改任何作者源码。

`STATIC_IMPORT_CLOSURE.json` 保存 119 个 Python 文件的 878 条 AST import 关系。所有内部导入及五个按路径延迟加载的原 Python 文件均在 133 文件锁中。两个 upstream `model.py` 的 bare `config` 是 `try: from .config ... except ImportError: from config ...` 的后备；新检查采用有包身份的原相对 `.config`，不往全局 `config` 名称注入另一个文件。

## 明确入口与寻址

原科学／资格入口仍是：

```
source_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_catalog_qualification_v1/qualify_copy.py
```

它的 `arguments()` 明确要求 `Path(__file__).resolve().parents[4] == --repo`。本包保持完整仓库层次，因此这里的 `--repo` 必须指向 `source_repo`，不能指向内部 Copy15 子目录。此次不调用原 `arguments()`、`environment()`、`main()`，也不提供重跑旧 actual 的 normal。

原入口依次 `insert(0, ...)`，形成四个主要搜索根，最终优先级为：

| 顺序 | 相对 source_repo 路径 |
|---|---|
| 1 | `research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1` |
| 2 | `research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1` |
| 3 | `research/ndu_portfolio_continuation_20261229/natural_inputs` |
| 4 | 仓库根 `.` |

新 import-only 检查保留这四个主要根，随后补入 image_reconstruction 与 speech_reconstruction，只用于导入延迟模型的**定义**。原 constructor 本来会在实际构造时添加这些目录；此次不调用 constructor。导入时每个模块的 `__file__` 必须等于其锁定文件，间接加载的所有 project alias 也必须落在同一完整原树。不能从已有工作目录、另一 checkout 或旧 sys.modules 偷取同名模块。

## 新增的四个可审阅控制文件

| 文件 | 作用 | 明确不做的事 |
|---|---|---|
| `controls/closure_io.py` | 完整 pin／EOF／前后 token、限定目录、create-only 写入、fsync、确定性 ZIP 与固定 deadline | 不 import 原项目 |
| `controls/COPY_SOURCE_REPO.py` | 一次全读 133 donor，全部准入后才创建新的独立源码树；复制后全读，原树及新树结束再核 | 不写入现有 checkout，不覆盖、不删除、不自动恢复失败前缀 |
| `controls/IMPORT_ONLY_CHILD.py` | 新解释器进程中导入 119 个原定义模块，核对 Copy15 的 61 个原函数／方法签名及来源 | 不实例化作者模型，不加载参数，不执行推理、训练、scoring、原 qualifier、owner 或 native worker |
| `controls/RUN_IMPORT_ONLY.py` | 完整 root review gate、源前后、唯一 child、原 stdout/stderr、终态与失败前缀归档 | 不自动重试，不把 import PASS 提升为旧 Copy15 经济效果改善 |

`COPY_SOURCE_REPO.py` 是根可选的独立部署动作；如果源码包已经原样位于合格位置，可直接用 `source_repo/`，不必制造第二份拷贝。复制器无论目标已有同字或异字都拒绝整个已存在目标树。它不是“把 80 文件直接写进 main”的脚本。

`CANONICAL_CHANGE_PLAN.json` 才是将来提交规范路径的精确变更清单：固定 025e 上 80 项 create-only、53 项 identical/no-write、0 modify、0 delete。对未来 head 必须重新逐件核 133 路径；任一现存异字先拒绝整个写计划。此次只交该清单，Git 操作由根负责。

## 有界 import／接口检查

正式请求模板在交付目录。根须先全文审阅这四个新控制源和元数据，填写 `ROOT_IMPORT_REVIEW.template.json` 的五项 flags 与 passed，生成独立实际 review 原字和 SHA，才能调用 `RUN_IMPORT_ONLY.py`。模板的 flags 全 false、actual_import_qualification 为 null；未签模板不能触发项目导入。

原合格解释器定位是 `/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python`。这只是已保存的真实定位，尚未由本任务观察其当前存在或完整环境。检查要求实际 `sys.version_info[:3] == (3,12,3)`、`torch.__version__ == '2.9.1+cpu'` 且 CUDA 为 null；另需根对所选解释器和安装环境作当前准入。没有下载、安装、替换或伪造 PyTorch。

检查要区分三层：

1. `torch` 模块导入会加载安装包和共享库，也可能导入其第三方依赖。这不是零 native 机器指令执行的承诺，更不是模型前向或原 NDU worker 的资格。本检查只声明不运行作者模型与 native worker。
2. 原模块定义时允许五个固定元数据函数：canonical_digest、原 Cost.__post_init__／integer，以及两个相同 upstream `_constants`。后者只建立原 Fraction／float 常量。它们的实际调用次数单独保存；不冒称未来 import 过程“零项目函数”。其他原作者函数（包括 constructor、main、select、scoring、dispatch）由 profile guard 拒绝。模块／类定义和常量 comprehension 明确属于导入范围。
3. audit hook 拒绝新 subprocess、socket、sqlite connection、未知私有文件读取与除该 child 单个结果文件外的文件写入。只允许冻结源码、明确运行库、少量公开运行时信息。它是对已审固定源的附加检查，不是操作系统安全沙箱；不能据此替代根的源和解释器准入。

参数／签名由原 AST 预登记，在实际进程用 `inspect.getattr_static` 和 `inspect.signature(eval_str=False)` 核对，不调用这些接口。原动态 `hcsn_types`/VideoStore loader 未被调用；对应五份完整源会用普通包身份导入，但这不等价于已验证其实际带模型加载的控制流。原 post-seal scorer 要求独立 stdlib 进程，不能在已 import Torch 的进程内调用；本检查只加载其定义，完全不调用 score。

## 资源和保存

import-only：work 60 秒、关闭 15 秒、绝对 75 秒，normal 90 秒；单允许 CPU 中最小编号、nice 至少 15。parent CPU 45/60 秒，child CPU 30/45 秒，虚拟 AS 16 GiB，正常请求物理 memory_max 2 GiB。16 GiB AS 继承原已合格 Torch 解释器的虚拟地址门，不据源码声称实际 RSS 或可用内存已通过。这里只有一名 child，禁止其再启动进程。环境只传预登记的常量，线程数均为 1，不读取或复制用户凭据环境。

child 的 stdout、stderr、唯一结果各 2 MiB，在 parent 启动前已不可退款地保留 6 MiB；parent 元数据共 2 MiB。新 source snapshot 包含全 133 pin/token；controls 与 root review 也做结束复核。FILE_INDEX、ZIP、report、receipt 各有另外明确上限，总输出逻辑上限 30 MiB（不含已经存在的输入包）。ZIP_STORED ≤16 MiB、至多 33 成员，确定 ZipInfo／排序，完整 SHA/CRC/EOF 回读；没有依赖压缩比。

可选 source copy：work 180 秒、关闭 60 秒、绝对 240 秒、normal 300 秒；CPU 30/45、AS 256 MiB、单 CPU、nice 至少 15。源码复制固定 941,171 字节，所有 133 文件逐字验证后才写新树，原树和复制树都完整前后核。新 inode／mode 是复制器的当前实际属性，绝不冒充旧 donor 属性。

任一步失败都保留已写前缀，绝不删目录重试。绝对 watchdog 可直接结束卡住的 fsync，因此只能保证已经成功 fsync 的前缀仍在；不承诺任何超时也一定得到完整 ZIP。完整 result、archive 和 receipt 三者均需实际满足才算该小任务通过。H 服务外层 terminal/stdout 的原件由根另行关联，不能仅凭 child 的布尔值认完整成功。

## 原科学实际不变

`provenance/actual_negative_evidence/` 保存四份完整已发布原件。旧 actual job `1a2c69eb8f4-49c7-21210` 完成 11 条路径、16 次 native 尝试（含原负控制），4 个 NDU request 全选 copy_video4。该实际没有训练更新。原根审的四项 ex-post NDU−direct-copy 效用差均为负，约为：bear −0.00004433440652945752、blackswan −0.00004437860570989461、bmx-trees −0.00004393336041889813、scooter-black −0.00004420145420966452。完整 decimal 字符串保存在原 ROOT_ACTUAL_GATE，不由本包重算或改写。

因此本包的用途是使已经运行过的源码能独立部署和查验。它没有改模型、费用、15 个动作、条件 law、控制器或原效用定义；没有把原 functional PASS 解释成正收益、校准成功、全局最优或训练能力。完整模型／raw／bank／native binary 等科学运行输入仍是原显式外部依赖，不包含在这 941,171 字节源码闭包内。

## 根的最短接续

先检查 `HANDOFF.json`、`SOURCE_PACKAGE.zip`、全文件清单和原字恢复报告；再全文审四个新控制器。选择一个已有合格解释器和新的专属输出父目录；若需要部署，先审并运行一次 copy normal，再核完整 copy ZIP。随后填写新 root import review，只运行一次 import normal。实际 PASS 时保存原请求／start／status／stdout／stderr及整个小归档；FAIL 保留原目录，不换 key 重试。原科学 qualifier 的运行不在这条接续中。
