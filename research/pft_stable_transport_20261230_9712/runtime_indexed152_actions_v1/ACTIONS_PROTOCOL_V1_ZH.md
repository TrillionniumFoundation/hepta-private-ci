# Indexed12 真实 Runtime 组合：独立 Actions 供应与一次验收 V1

状态为 **SOURCE_ONLY**。本包没有运行 interfaces8、供应程序、安装、模型、ELF、HIA build、H/Colab/Kaggle 请求或 GitHub Actions；没有更新任何 ref。Root 审阅、写入明确 admission 后，才能在新 namespace 执行。原381文件及其87614 B freeze（SHA256 `8606bf291ada234e50bc2bed045bc00f9bf845882286f631db0ba39f93f1867a`）逐字不变。

## 1. 已有证据与本次边界

上游388文件已由 Root 发布到公开研究分支 `f873bf1ae030622870f32acbdafccd514e309aef`。本包只新增 `runtime_indexed152_actions_v1`，不改旧 Native176 的 admission、workflow、候选或历史结果。旧 Native176 run `53138931715` 已证明同一固定软件供应实现可实际完成；这不是 indexed152 已完成的证据。

本地 interfaces8 的一次实际 owner 初始化在读取 `/proc/self/task/5/children` 时得到 ENOENT。原 owner `start_attempted=false`、`terminal_unknown=false`，未创建子进程，实际 API/ELF/model 均0。完整 owner898 B/SHA `7aebc9e6598d63076063011a300e95756618f3ccc441c414fa9e684a4e31484f`、launcher stdout/stderr/terminal及原准入记录单独保全。新 runner 不能绕过这一 ownership 门，也不把本地失败改写成接口失败或成功。

旧 Colab 非任务所有权拒绝、Kaggle401/原 remote-effect-unknown 与 H staging UNKNOWN 都保持原身份。新 workflow 不调用它们。运行位置是 `ubuntu-24.04` 的 GitHub Actions，不冒充原 Colab 或生产部署。

## 2. 两个独立阶段与明确顺序

单 job 先验证 fresh-push admission，使用固定官方 setup-python 获得 CPython3.13.18，然后执行独立 `interfaces` owner。它用原 `owning/owner_once.py` 的 `interfaces8` 模式：8组、9 API entries、4返回、5预期拒绝，0ELF/model/geometry。原 Linux subreaper、pidfd、`/proc` 检查与源身份门全部保留。

接口阶段独立记录 INTENT、owner/child原回执、完整9项记录、logs、原始输出ZIP和逐成员manifest。先完成字节封存与 artifact upload；只有接口步骤成功、sealer的 `owner_completed=true` 且 upload 步骤成功，才允许新的 `model` 步骤。模型程序还会复读接口完整 seal/receipt、9条记录及所有 artifact SHA，确认同一个 run ID、相同 admission/source身份。它不凭一个 pass marker 启动模型。

Root admission有 `interfaces8_authorized` 和 `model152_authorized` 两个独立字段，默认均false。新 Actions程序只在这两个具体授权满足时分别物化原 owner 所需的两个 create-only admission；不修改原接口或旧 admission。两模式各自只有一条调用原 owner 的链，不因失败自动进入下一模式。

## 3. 供应对象与软件门

39个官方 CPU wheel及其所有URL、字节、SHA、Requires-Dist、Requires-Python、Tag数据，CPython3.13.18源包和原软件字典均逐字沿用成功 Native176 锁。相同6阶段仍为 A、B、venv、install、pip_check、installed；B的既有32项 parser/roster 检查属于原供应器，不是新增科学资格。

新下载锁只保留实际需要的4个固定模型文件：config.json698 B、tokenizer.json2114042 B、tokenizer_config.json4834 B、model.safetensors28143920 B，全部固定模型revision `f1545025bb394553a7f4e547db0874886f05ef9c` 与原profile SHA。因旧52对象含旧捕获NPZ等，而本轮不消费这些资产，本轮下载为 **44对象、306218450 B**。不是声称复跑52对象。A上限44个body GET、16个HF redirect、60个HTTP open、320MiB返回body；严格按顺序、无resume/重试。每个HF对象最多4跳，保持原HTTPS和host范围；失败的唯一 `.part` 完整保留。

另外3个小输入随新源码 checkout，合计47184 B：geometry6528 B/SHA031175e7…；Native176实际候选18432 B/SHAb7b9ad7b…；Variable24实际ELF22224 B/SHA4366a3b6…。候选来自原完整 ROBUST_CONSTRUCTION.json 的 `candidate_base64`，只有字节解码/复制和SHA核对；不做F32解码、求解、RNE或新候选。原12patch历史65e92…不得代替新的b7b9…。

`venv --copies --without-pip` 保持原成功命令，使用源包内固定 bundled pip离线安装39wheels，`--no-index --no-deps --require-hashes --no-compile` 和pip check不变。原真实3类源SHA、5版本、WHEEL/RECORD/唯一根metadata门不放宽。setup-python fixed SHA和mirror manifest保持原值；记录实际解释器全SHA、compiler、prefix和runner image，不宣称和原Colab二进制相同。

供应阶段沿用显式 `LD_LIBRARY_PATH=prefix/lib`。进入原 indexed owner 时明确移除该override及所有未声明选择器：原 owner要求无LD_PRELOAD/LD_LIBRARY_PATH/HEPTA_HIA_*。官方复制解释器必须依自身loader配置正常启动，否则明确拒绝；不删除或放宽原门。

## 4. 真实组合、固定预算与成本

模型阶段调用原model152 owner一次：64同进程parent反事实、88 field（12teacher、64保护、最多12递归），正面总152forward/2032positions；最多88真实Hepta native子进程、每次1case/0warmup/1rep。几何、候选、generation2与6272 B body pin不变。Runtime保留每次完整50304 F32 raw、hidden、Session safetensors、原请求响应、native返回报告、generation/lease记录、全部76状态恢复。负面科学门正常完成时也完整收取，不把job绿色等同科学全部通过。

| 阶段 | wall上界 | CPU soft/hard | AS | 其他 |
|---|---:|---:|---:|---|
| 接口原worker | 20秒 | 10/15秒 | 256MiB | 原9 API，上层60秒观察+5秒cleanup |
| A acquire | 600秒（内部585） | 60/90秒 | 512MiB | 44GET/60open，单文件200MiB |
| B verify | 60秒（内部50） | 30/45秒 | 512MiB | 原完整wheel/tar检查 |
| venv/install/check/metadata | 四阶段共享180秒 | 每阶段120/150秒 | 每阶段2GiB | 同一已验证离线wheelhouse |
| 模型原worker | 480秒 | 350/360秒 | 8GiB | 原每文件16MiB |
| 模型原owner | hard alarm550秒 | owner soft60，hard360 | soft512MiB/hard8GiB | 原worker tree CPU接受门450秒 |
| 新模型观察/收尾 | 600秒整体窗口 | 原owner宿主hard510秒 | 8GiB | 前置30秒、观察最多550、cleanup5，余下收取 |
| 独立delivery | 50秒内部/1分钟step | 20/25秒 | 256MiB | 只读byte/hash |

全链一CPU affinity、nice至少15；不是cgroup CPU配额。供应父进程保留原1200/1260 CPU和8GiB AS上界；接口供应父为80/90秒和512MiB。任务盘4GiB逻辑门；模型供应前至少6GiB free，非预留。workflow单job44分钟，模型步骤26分钟，未重新执行旧科学。

成本保留每个真实直接child的wait4和adopted-child原记录。模型owner的wait4已经包含其已wait的worker/native成本，不能再把内层CPU相加。RSS是各记录高水位的最大值，不是总内存。官方setup/checkouts/uploads的CPU、RSS、下载尝试不在本Python观测中，明确unknown。原native runner只返parsed report和stream SHA，没有原stdout/stderr字节或独立wait4 CPU；这些字段保持null，新外层只报告实际能观测的整棵树成本。

每probe三次完整76状态观察与全状态恢复、全包来源检查、13个完整head SHA都计真实成本。不沿用Native176的约26秒CPU估算。

## 5. 留存与容量

每模式的完整原owner输出按ZIP_STORED流式打包，逐成员原字节SHA，终态后才允许读取。原worker、Runtime、owner各cap不改。新组合 artifact总门160MiB，其中ZIP153MiB、供应/owner外层logs合计4MiB、manifest/receipt等剩余空间在最终inventory再检验；该160MiB还预留独立delivery artifact中重复的最多512KiB receipt、64KiB failure note及64KiB seal。metadata单项和final reservation都是真实拒绝门，不是保证任何极端原prefix必定容纳。原model owner允许的160MiB上限和新含供应记录的160MiB collector不是同一个scope；接近上界时可能得到明确的collection失败，不能把不全ZIP当complete。正常声明的raw双份payload为61325312 B，其他metadata实际计入。归档遍历最多32768目录项与8192文件，完整inventory的任何目录读取失败均显式拒绝。

成功ZIP包含完整Session raw与metadata、每次模型/路由记录及原owner/child stdout/stderr。源代码原件由固定Git/Library保全，ZIP不重新复制全部381源。ZIP或fsync失败保留`.part`和全部可得错误；source/receipt不完整或UNKNOWN时不能承诺完整main artifact。固定delivery receipts仍由always步骤尽力上传。磁盘耗尽、进程kill、网络/上传失败均可以留下不完整状态，不自动重跑模型。

唯一失败环境下载prefix另有200MiB独立供应artifact，与160MiB科学/供应日志artifact明确分列。它只保留一次未完成HTTP body，不重取或恢复下载。

接口与模型各RUN_RECEIPT在正常路径一次编码后同字节写文件/stdout；写入失败不覆盖旧部分文件，而另存failure note并输出失败记录。provider stdout不是唯一原件来源，实际 artifact upload及后续完整下载SHA仍是最终保全门。

## 6. 发布与准入

workflow模板只监听新 `runtime_indexed152_actions_v1/ADMISSION.json`，run_attempt必须1，无schedule/workflow_dispatch，无token持久化、无发布或adopt。Root需先全文审阅新owner、env worker最小diff、sealer、workflow、输入/源身份与本协议，然后填新fresh parent、分别授权两模式、计算admission SHA并把模板写入新workflow路径。原381包在f873bf…，所有新文件独立。

本包静态准备只用文件/JSON/AST/字节SHA，没有import候选或执行其控制。新152真实组合尚未发生；接口模式通过也不构成真实模型、native、resident rollback或多运营商结果。本轮仅一个本机runner，不声称分布式效率或全球保持。
