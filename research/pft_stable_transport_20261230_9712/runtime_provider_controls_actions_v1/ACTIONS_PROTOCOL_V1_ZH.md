# Provider 八组合成控制：40 对象精确环境供应与单次执行协议 V1

状态：SOURCE_ONLY。此次作者工作只生成并读取源码/身份；没有下载、安装、控制调用、模型/分词、H、云执行或 ref 更新。此包是等待 Root 独立审阅的独立 Actions 候选，不是已批准的执行请求。

## 1. 冻结对象与唯一目标

原 Provider 包 `7f89ba18868823880b93212753cb3ba079bcba95` 的 35 文件完整原字节复制到 `source/provider/`，396819 B。原具体 owner `3858acae2ca05d0228d401d3d6affbb78c0c209d`、31803 B、SHA256 `9bd137ef19ebd18162834d486d092b6d39529e8e8d9d2158c10e39ecf7fab769` 不改。原控件只允许八个预声明组，合计四次 synthetic body 调用、一次 InterfaceDouble forward；真实 checkpoint 读取、预训练模型加载、gate 实际查询、分词、训练均为零。真实 Session 与 ArtifactStore 路径的合成接口证据不等于真实模型科学验收或生产 adoption。

组合源码 freeze 为 `source/SOURCE_FREEZE_PROVIDER_ACTIONS_V1.json`，7737 B、SHA256 `fbc7d8f3b2ca7a5b9dbe9a223b37ebd50677d3f8eeb5288dd8df756e109edc8c`，绑定 43 件源码/原文输入，604986 B；不含 freeze 自身。原 Provider 内部 freeze、package hash、profile 和 readback receipt 保持原身份。

精确解释器为 Linux x86_64 little-endian、GIL CPython 3.13.18。五直接包为 numpy 2.4.6、torch 2.14.1+cpu、transformers 5.24.1、tokenizers 0.23.3、safetensors 0.8.0。本地 3.12.16 不满足原控制合同，本包没有放宽它。

## 2. V5 供应来源与 40 对象边界

固定供应基线是 public CI commit `679bf66f98afc4201b6b7090b564e41a021923b9` 的 Native88 V5。保留其全部 39 wheel 对象和官方 Python-3.13.18.tar.xz，去除 12 个模型/科学资产，不加入替代模型资产。

- 39 wheels 共 252711020 B；Python source archive 23243936 B；40 个对象共 275954956 B。
- 固定 source archive SHA256 `abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68`。
- 新锁 64363 B、SHA256 `d4e45b1330ed291296b11022f53cc91507c57a78b39190d86005beecf159010c`；39 条 wheel 与原锁逐对象相同，requirements 文件也逐字相同。
- GET 尝试最多 40、HTTP open 最多 40、无 redirect、自动 retry、range resume；返回 body 总量 cap 320 MiB，各对象还须原精确长度和完整 SHA。
- 第一个 transformers wheel 的三个官方 source pin 先核；后续 39 wheel 的完整 SHA、静态 root metadata、依赖/tags、tar 目录及提取身份按 V5 合同核。
- V5 的根层 `.dist-info/METADATA` 选择保留完整 nested 路径清单，bootstrap pip 同规则。没有把 vendored metadata 当另一根 distribution。
- B 内保留 V5 的 12 requirements、12 tags、8 metadata-roster 固定环境小控件，共 32 项。它们与 Provider 八组合成控制分账，不称全部运行仅有八项检查。

官方 setup-python 是独立供应阶段。工作流固定 action commit、3.13.18 和 python-versions manifest commit `955bee08215d4a64ebeed41119915bb55c1af231`。它可能命中 runner cache，或另行下载官方预建解释器；该动作不属于上面的 40-object body 账本。setup 的完整下载尝试/CPU/RSS 未在新 owner 中观察，明确为 unknown/null；不能把 Python source archive 的 SHA 说成运行中的解释器二进制 SHA。实际运行的 base 和 copied venv interpreter 另做完整文件 hash 及版本/ABI 核验。source tar 只做固定静态提取以取得原 bundled pip，不从源码构建 CPython。

## 3. 源码路径与执行次序

`actions_supply_once.py` 是新 namespace 的供应 owner，不导入 Provider/torch/model。它保留原 Linux subreaper/owned-child helper `actions_owned_children.py` 原字节。供应阶段最多六个直接子进程，固定顺序 A acquire、B verify、venv、offline pip install、pip check、installed metadata。每个阶段收 wait4、日志、child/descendant cleanup，任何失败停止，不尝试后续科学或控制。

六个供应 child 完整收齐后，供应父进程先写 `RUN_RECEIPT.json`。其中 completed 只表示环境完成，status 必须是 `environment_ready_before_qualification`，并非 Provider 已通过。然后重新检查解释器、原 owner、原 Provider freeze、已收回执以及无活动 child，写 create-only `QUALIFICATION_EXEC_INTENT.json`，用同 PID 的 `os.execve` 切换到原 owner。

原 owner 自己只 fork 一个控制 child，使用同一 venv 解释器执行原 `controls/test_pythia_field_boundaries.py`。没有第二个 wrapper child，也不把供应六 child 隐藏成“全任务只有一个 child”。exec intent 写入时 attempted=false；若 exec 返回，失败回执另记录该 syscall 是否真正尝试。成功替换由新 owner 中的 PID/执行身份与完整终态证明，intent 本身不伪称 exec 已成功。

原 owner 的 stdout/stderr 在 exec 前重定向至供应 artifact 日志；控制 child 的 stdout/stderr、CONTROLS.json、完整辅助文件仍由原 owner 保留。该 owner 验证八组名称、四/一次数、所有禁止工作为零、完整输出、原 35 源/profile/解释器前后身份。

## 4. 有界预算与成本范围

| 阶段 | wall/CPU | 内存与产物 |
|---|---|---|
| setup-python | workflow 3 min | cache/下载详情由官方 action 日志；不冒称本 owner 全量计费 |
| A | 600 s 外层；worker deadline 585 s；CPU 60/90 s | AS 512 MiB；单下载文件上限 200 MiB |
| B | 60 s 外层；worker deadline 50 s；CPU 30/45 s | AS 512 MiB；tar ≤20000 成员、≤512 MiB 展开 |
| venv/install/check/metadata | 共用 180 s deadline，给收尾预留 10 s；每 child CPU 120/150 s | AS 2 GiB；offline install、固定39wheel、无依赖解析下载 |
| 每供应 cleanup | 共同 5 s 截止一次 | 正常 wait4；no-handle/无法 reaping 保持 UNKNOWN |
| Provider 控制 child | 原 CPU 30/35 s，alarm 60 s，owner wall65 s+cleanup5 s | AS8GiB、1CPU、nice≥15，stdout/stderr 各262144B |
| 最终字节封存 | CPU15/20 s、wall30 s | AS256MiB；不调用控制、Provider、模型或 gate |

供应父进程仍采用 V5 CPU1200/1260、AS8GiB、NOFILE256、task logical disk4GiB/150000entries；磁盘轮询是观测门而非硬聚合 quota。供应日志每件/总量均4MiB，供应 artifact ≤32MiB（含最终512KiB回执预留）；controls 文件是原8MiB单件、24MiB/256entry的 post-admission 门，不虚称预先硬总配额。最终两个目录只读合并 inventory 上限512entries、8MiB/文件，64MiB总量含262144B余量；失败下载最多一个 .part、≤200MiB单独保全。

workflow 单执行 step20min，整 job36min。setup/checkout/upload GitHub 服务时间与可能服务内部重试不由本 Python 40GET账本覆盖。供应六 child 的 wait4 与资格唯一 child 的 wait4 分开；parent CPU 各自注明 final encode/fsync/exec 前 cutoff。同 PID exec 前后的绝对 RUSAGE_SELF 不能直接相加，当前各自 delta/cutoff 范围写明。RSS 为单进程峰值或 helper 标示的最大 observed child，不冒称同时整树总 RSS。

## 5. 原件、失败与封存

保留 A/B/installed 完整 stdout 同内容 JSON、其 stderr、venv/install/check 日志、两个环境 manifest、供应 source/executable 前后、seal 在资格后再次核 43 源并对照供应前快照、exec intent/failure、原 owner 全回执与 stdout/stderr、完整 CONTROLS.json 和辅助输入输出。下载安装的大对象及已安装环境不重复打包；完整对象 URL/hash/长度及各阶段核对记录保留。源码已由本 Git tree 保留。

`seal_delivery.py` 只读取输出字节、hash 和保存记录。它不重复 controls，不重新计算其 test 断言。inventory_complete 仅完整扫描/hash 后成立；artifact_ready 只表示 bounded raw 可送上传，不表示八组通过。任何 failed/UNKNOWN 控制仍保留，缺 owner 回执不能伪称 completed。上传未终态时 `retention_complete_before_actual_upload=false`，最后还需 Root 观察 upload 的权威终态。

原合成控件唯一 link.bin→bound.bin 是测试产物。seal 保存原 link 文本及目标约束；upload-artifact 可能解引用它，不能宣称 ZIP 恢复了相同 symlink inode。这不损失原 controls 的拒绝/恢复证据，但字节封存与文件系统对象复原须区分。

普通异常已尽量保留部分原件；SIGKILL/runner失联/无法写盘/超过 cap 时不承诺完整输出。出错不改门、不自动重试、不重放旧控制或真实 native。

## 6. 准入与发布边界

当前只交 `PROVIDER_CONTROLS_WORKFLOW_V1.yml.template` 和 `ADMISSION_TEMPLATE_V1.json`，后者 root_admitted=false。Root 需全文审源码后，绑定 fresh push before、43-source freeze 与最终 workflow，另写真实 ADMISSION.json，并只将 workflow 的一个 Root admission SHA marker替换为该原件完整SHA，放入 .github/workflows。不得把 prepared/template 当成真实准入；本代理不建 commit/ref、不触发 workflow。

固定条件要求 repository/ref正确、push事件、run_attempt=1、before/after与事件相同、source freeze和Root admission完整SHA；手动rerun不被接受。源码和原 profile 不因环境差异降级。

## 7. 与真实 Provider 科学验证的关系

Root 后续回收 Native88 V5 原件确认：供应 job 成功不等于科学门全部通过，历史跨环境 hidden/outside 字节可能不一致。此处只借用 V5 已审供应源码与锁，不移植其任何模型成功结论。八组 synthetic controls 无法证明跨CPU/Python构建的真实 hidden/logit逐位一致，无法证明 teacher margin、64保护或 EOS；这些后续须真实、同一 process/device 的反事实 baseline合同另立准入，并完整保留历史跨环境负结果。

实际 Runtime main 的最小 integration tree `389fd81a3fd408873ba8448ee9e178d0a8af391e` 仍是未引用源码候选。未替换旧 Q24/CellHead，也未获得生产 owner lease/CAS 或跨主机执行证据。
