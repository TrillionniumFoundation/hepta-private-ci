# Hard-lower paired V2：独立增量源码审阅

## 结论与精确绑定

**ADMIT_SOURCE_DELTA：V1 的 B01、B02 已在所审 V2 源中闭合；本轮未发现新的确定阻断。** 该结论准入本次源码修订，供根继续发布、create-only 安装及实际环境／资源准入。它不是科学 START 授权，也不是实验、数值、崩溃故障注入或实际收益通过声明。

冻结源码根：`/workspace/scratch/29c21622cfa1/ndu_hard_lower_paired_runner_v2`。MF 为 `aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe`，30,694 B。原 `SOURCE_ONLY.zip` 为 753,936 B / `b5aeaf43530d50b18df00fdbf00ca4d8cd210ee5c7eacb1ce57eef661875c4c4`，187 个成员，展开 2,080,356 B。

V1 MF `04e7f1cc3803d50583601f54fde976e9fa86ec6239989805c928ad658f13ed1b` 和正式 HOLD 收据未修改。其 `HANDOFF.json` 2,331 B / `3bfa353f390c137c1fadfa1d40c6a1b3b6cdbbcb45a693b560834dfba3841330` 已原字收进 V2 provenance。V1 的实际独立元数据读取失败及后来仅 reader 修正的成功也继续保留在原同行包中；两者均不是 paired 科学执行。

## 本轮实际覆盖

完整阅读七个变化的 runtime 文件：`hl_io.py`、`hl_admission.py`、`hl_contract.py`、`hl_retention.py`、`run_arm.py`、`finish_arm.py`、`run_pair.py`；完整阅读新 installer `executor/prepare_install.py` 及 source-only 封包器 `seal_source_only.py`。完整审阅修订说明、协议与三个请求／绑定模板，以及全部实质源码 diff。旧未变化代码采用前轮完整语义审阅，并在本轮对所有原字作比对，不虚构第二次全文语义审阅。

独立标准库 reader 实际完成一次元数据工作：exit 0，stdout 597 B，stderr 0 B，wall 约 0.5414 秒。完整请求、工具源码、PROCESS、两流和结果均在本目录。该过程只有原件读取、SHA、ZIP CRC／EOF、JSON 与 AST／compile；未导入任何候选模块或执行其中函数。

具体核验结果：

| 项目 | 实际核验范围 |
|---|---|
| V1 源 | 全 173 payload 原字仍与旧 MF 相等 |
| V2 源 | 全 186 payload 与新 MF 相等 |
| 修改关系 | 旧 173 中 156 原字不变、17 修改，另增加 13 个修订／provenance 文件 |
| Python | 93 个 AST／compile-only，含保留的历史封包器；0 import／函数调用 |
| source ZIP | 187 唯一、受限名称，全部成员 CRC／EOF／SHA、文件原字及整档 SHA 相符 |
| 持久副本 | workspace 的同名 source ZIP 与 shm/canonical 包逐字一致 |
| 精确 patch | 根据两个 MF 下实际文件重新生成 diff，与作者原 patch 原字一致 |
| 协议、费用、资源 | PROTOCOL 除 profile 外 JSON 相等；contract 除 profile/root/key 外全部常量与 `limits` AST 相等 |
| 历史 normal | 五组真实 STATUS／LOGS、两完整流和固定原 pins 独立核验 |

`SOURCE_DELTA_AND_ARCHIVE.json` 保留逐文件身份、全部 187 成员和 AST 清单；`ORIGINAL_NORMAL_METADATA.json` 保留五组原件及原流身份。这里不重复下载或重验历史 287 MB／197 MB 科学归档，不能把本轮 source ZIP 验证称为那些旧科学输出的新独立验收。

## B01：先数据与目录同步，再成功 ACK

`hl_io.py:71–113` 新增三项原语。`sync_directory` 用 `O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC` 打开所给目录并 `fsync`；`durable_directory` 对每个新建目录同步自身及父目录，缺失祖先递归使用同一过程，现存最终路径必须实际为目录；`write` 仍以 `xb` 创建文件，在 file fsync 之后、全字节回读和返回 pin 之前执行父目录 fsync。

这不是只在最外层增加一个同步调用。实际接线逐项成立：

| 产物 | V2 顺序及成功门 |
|---|---|
| math／reader／outer／control 根 | 各入口先 `durable_directory`，之后才保存记录或派生子进程 |
| evidence 根及 blobs/entries/seals/comparisons | `Retention.__init__` 逐目录同步；所有 `_write` 仍统一走 `hl_io.write` |
| CAS、图 parts、entry | blob 注册和 entry 的 `durable=True` 返回在上述写入／同步／回读之后 |
| comparison 记录 | 原 return 先保全，比较结果写入成功后才可能返回 ACK；保全失败不能被吞掉后报成功 |
| 192／128 payload seal | 完整保存图与 payload SHA 比较后，经 `_write` 保存 seal；返回 `payload_readback.verified` 前目录项已同步 |
| INDEX | `finish` 只关闭一次，INDEX 经 `_write(closing=True)`；失败不会重开或发成功 index |
| helper 生成 NPZ | `Writer.adopt_existing` 先同步文件及父目录，再核全文件身份、账本上限和接纳 |
| stdout/stderr | 在 Popen 前创建两文件并同步数据／control 目录；逐块同步；结束后经 adopt 再核完整身份 |
| reader journal | 空文件创建时先同步文件及父目录，后续每条 flush/fsync；close 核整流长度和 SHA |
| arm／control ZIP | 创建目标父目录后完整打包，随后同步 ZIP 与父目录，再作整档及全部 member EOF／CRC／SHA 验证 |
| installer | 新 source/report 目录、成员文件、保存控制及最终 chmod 后均有对应同步；失败结果不改判成功 |

当前原 `hl_arm.py` 对 BEFORE/AFTER NPZ 的 helper 返回紧接 `writer.adopt_existing`；自有小 NPZ 同样接纳。未遗漏这些不直接由 `Writer.raw` 创建的输出。

成功 ACK 的控制流由异常传播闭合：目录打开、fsync、回读或预算失败均中断相应写入；没有 catch 后仍设 durable／verified 的成功分支。数学失败后独立 reader 可以保全失败前缀，但 `run_pair` 仍检查原 math 状态，不会因 reader 成功而将数学失败变成成功。归档成功仍是最终 receipt 与 exit 0 的合取门。

上述保证限于所声明 POSIX 文件系统的 fsync 语义、受控独立输出树及既有可信父路径；不是任意文件系统、断电硬件或敌对并发路径替换的证明。现存目录分支不是任意历史目录的重新持久化认证。实际任务创建的新目录均已通过这些原语，不能把这一作用域延伸到未由本协议创建／接纳的目录。没有执行 fsync 故障注入或候选安装器。

如果磁盘／同步本身失败，可留下不完整前缀，甚至无法保存新的错误控制；此时不允许完整或成功声明。该修订保证失败不会返回相应成功 ACK，不能保证存储设备失效时仍能保全全部字节。增加的同步开销仍受原资源门约束，源码审查不预测实际完成时间。

## B02：五组来源的原表示显式区分

`hl_admission.py:23–51` 增加必需的关键字参数 `representation`。四组历史 Joint／Direct science／reader 原件在调用处固定为 `tool-envelope`；pure8 原件固定为 `flat-json`。没有失败后自动尝试其他表示，没有给旧原件重编码或制造封套。

flat 分支必须是 dict、有 job_id，且不得出现 content、structuredContent、isError 封套字段。之后两类表示共同经过原有 succeeded／exit0、complete／durable、非超时／取消／重试，以及 stdout/stderr offset、size、EOF、hex/text 同字、seen/stored、同步／截断／错误门。

独立读取的真实五组如下，原 normal 没有重跑：

| 来源 | job | 原表示 | stdout / stderr B |
|---|---|---|---:|
| Joint science | 1a2b8b1034e-49c7-7f0 | tool-envelope | 710 / 0 |
| Joint reader | 1a2b8ba7b77-49c7-8bc | tool-envelope | 2864 / 0 |
| Direct science | 1a2b8ca3700-49c7-99e | tool-envelope | 695 / 0 |
| Direct reader | 1a2b8d1841a-49c7-a14 | tool-envelope | 256 / 0 |
| hard-lower pure8 | 1a2b9b2e7aa-49c7-1876 | flat-json | 189 / 0 |

pure8 STATUS 仍是 729 B / `4a663a21732a47f874cb2fda2efd413d9031f93590d8bca008673f97b3166ceb`；LOGS 仍是 903 B / `9c4ec9455049b4415112a41cc5d04b3de35a1a11713e8993d1d67f7b482a9a07`。V2 正确消费这些精确原件，V1 的 B02 因而在源级关闭。该结论来自独立 JSON 元数据读取及调用点源码，不是执行 V2 的 `normal` 函数。

## 科学与资源不变的具体范围

全部 `dependencies/` 成员原字相同，包含 base80、lower15、shared／Direct 依赖；`hl_arm.py`、`hl_cache.py`、`hl_reports.py` 原字不变。因此前轮的58数组同一 BEFORE、Joint BEFORE lower 定义在独立读回后传 Direct、Direct 独立8块/mask15、Joint11块、一次1/16、费用／条件 law／偏好词和两已曝光 development 行边界继续适用。源级修复没有引入 N7、holdout、第二次 pure8、FD、LP、重新选步长或自动采用更新。

仍为 4,732 个成功路径 Recorder 调用、640 个实际 hard payload、40 个 lower provider／200 个 inner 调用、32 LINEARIZE、8 VJP，以及 167 个非 stderr native callback。这里继承前轮逐调用计数证明并以全部相关代码／常量／协议原字相等闭合，不把 author 声明本身当计数证明；实际数仍需未来结果验收。

资源常量全部相同：math 每臂 1100 s、CPU1150/1200、AS2GiB；独立 reader 每臂700 s、CPU600/650、AS2GiB；outer3700 s，normal3800 s、1CPU、3GiB，科学前实际空闲磁盘至少12GiB。父进程在最后 fork 后收紧 hard CPU/AS 的顺序未变，native 子进程及证据／日志上限未变。源码大小约2.08MB，仍低于 source8MiB 门。

V2 新 remote root 和唯一 key 均以 `-v2` 结尾。子目录名 `first_paired_v1` 和输出 schema 的 v1 被保留，但其绝对根、profile、source MF 和 run binding 明确不同，不是复用 V1 输出。模板 publication/root_review/source pin 仍为空，实际调用会拒绝；本 peer 不填造实际授权。

## 根继续所需的真实门

本次源码没有新的阻断，V1 HOLD 不改。根还须分别闭合 V2 实际发布与 review、create-only source 安装及完整原字回读、原 ROG 27 个外部文件／环境、实际12GiB磁盘与 normal资源、唯一实际 binding/key/START。paired 的成功、失败和负收益只能由那次实际原件判断。本目录没有 H、Git、目标读取、模型、codec、native 或候选函数调用。
