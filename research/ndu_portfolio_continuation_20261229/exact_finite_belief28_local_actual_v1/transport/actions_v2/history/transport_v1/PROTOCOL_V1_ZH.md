# Exact belief28：GitHub Actions 运输候选 V1
## 当前状态

这是未激活的 SOURCE_ONLY 草稿。没有创建活动 workflow、admission、实验 job 或新请求。
原资格 V1 的两项源码阻断继续保留；本稿不把它作为可执行通过的资格。
新的 V2 资格、可移植 freeze、独立源码审阅、实际 RUN 和两文件激活提交均须 ROOT 最终审核。

## 科学边界

唯一目标是 28 个固定标准库案例：8 个功能/合同正例、20 个预期拒绝。
资格自身先写出并封存全部输入，再调用原 update；候选结果整体封存后才做独立整数参考。
不导入 Torch，不读取权重、媒体或旧私有输入，不调用 native、NDU 根、训练或旧 UNKNOWN 任务。
三份 core 执行源码保持原字节；V2 资格仅采用经审阅的最小异常/终态限时修订。
原 core 只恢复了 8 件源中的 6 件，加原 candidate 和 freeze。缺失两份元数据只列原身份引用。
新的 portable freeze 是独立包装，不能冒称原 20 basis 或原 author freezer 已全部重新核验。

## 首次运行准入

普通 hosted ubuntu-24.04，声明 Python 3.12.16。旧 SDK container 曾观察到该版本，新 setup-python 的可用性仍未知。
原科学入口允许 Linux Python >= 3.12；本运输要求实际版本精确等于 3.12.16，失败不换版本自动重跑。
第一阶段仅发布已审 source、RUN、前置审阅，活动 workflow 和 admission 均不存在。
之后读取 main 为不可变父 B，渲染 workflow 的 B/RUN/guard 字段，再让 admission 绑定渲染后的 workflow 原始字节。
ROOT 批准后，只用一个普通 FF commit 增加 workflow 与 admission 两件。该次 commit 的唯一父必须是 B。
工作流只监听固定 admission 路径首次 main push；run_attempt 必须是字符串 1，event.before 必须是 B。
Python guard 再核 event、一个父、恰好两项 ADD、父树不存在 admission，以及全部原件身份。
任何已有 admission、第二 attempt、分支不符、源码不符或正式资源不可用均停止，不能另换 key。
workflow 中没有 schedule、workflow_dispatch、rerun API、self-hosted、secret 或权限修改。

## 资源与时间

专用 Python guard 把自身及后代 affinity 固定为单 CPU，AS soft/hard 同为 268435456，FSIZE 同为 2097152。
科学入口保持自身 60 秒内限与 CPU 60/65 秒；运输不扩大该科学预算。
原 8ab67a16... supervisor 在独立进程中成为 Linux subreaper。等待最多 84 秒，清理最多 5 秒。
实际整树耗时须 <= 90 秒；在时间不足时先拒绝 launch。未知启动状态记录 null，不推断 false。
job timeout-minutes 固定 2。首个元数据步骤记录 monotonic，guard 在该点后 108 秒置持久超时，预留上传时间。
最终还必须读取平台 job 实际时间并验 <= 120 秒；setup、checkout、上传和 post steps 计入这个平台验收。
CPU/AS/FSIZE 的进程限制不覆盖 GitHub 的 checkout/setup/upload helpers，不声称 aggregate cgroup memory 已证明。
平台超时、runner 丢失或无法完成上传时保留失败/未知，不自动重复科学。

## 精确源码与导入检查

RUN 绑定 5 个执行运输源、portable science freeze、必需 ROOT/peer 原件和历史引用。
guard 先逐字核运输源、逐 AST 核 Python，再对 science_repo 模块做相对导入与 stdlib 闭合检查。
禁止科学导入 Torch、NumPy、网络库、multiprocessing 和 subprocess。
动态导入只指原 qb_admission 已全文审阅的固定模块；实际 origin/code 文件检查仍由原资格执行。
新进程的环境仅保留最小 PATH/locale/单线程设置，不把 GitHub token 或工作流环境传给科学入口。
源码在运行前后均核字节；不为消除失败修改任何源或结果。

## 输出与失败保留

先确认 kernel ECHILD 和所有原子进程已停止，才读结果、计算 hash、制作交付清单或允许上传。
仅保留原科学 writer 的字面路径，加固定运输记录；V2 的 exact-success 和失败 union 还未冻结，不猜名字。
当前 V1 writer 的正常文件计数是 110；这不是 V2 实测，也不沿用协议上界当成精确件数。
原 QUALIFICATION、局部 journal、stderr/stdout、source-before/after、监督回执均不改写。
原数值 passed、原子进程 exit、运输状态、清静状态、平台 job 状态和完整下载分别验收。
第一异常和 traceback 保持为主因；诊断、close、manifest 或最后 flush 的失败只能追加，不能替换它。
迟到错误另写记录，不回写旧 manifest 的成功字段；manifest 字段明确为 passed_before_final_exit。
最终接受还要求平台成功、guard/科学原 exit 0、全部只读核对和实际容量都通过。

## 容量与取回

belief28-results/ 的实际原文件集合（含科学、两流、运输记录和交付 manifest）合计 <= 128 件、32 MiB，每件 <= 2 MiB。
这个上限不冒充 Git checkout 全树或平台日志大小；源码/依赖读取另受 8 MiB/4 MiB 与单件 2 MiB 的静态门。
不造第二份本地完整 ZIP；upload-artifact 仅传已静止的原文件，compression 0、overwrite false、retention 30 天。
include-hidden-files 只作用于新建、精确受控的本任务结果根；该根不能含 provider resource、token、媒体或旧输入。
平台上传生成的 ZIP 另记录实际下载字节与 ZIP overhead；不把它算作新的科学输出或第二次科学。
使用现有 github_download_workflow_artifact 取回原 ZIP；逐成员核名称、CRC、bytes、SHA、无重复/逃逸与精确输出集合。
平台 stdout/stderr 需保留并量测，缺失时不宣称全部实际证据收齐。
容量超限不删除原证据，不分多 job 绕限制，不提高 cap；保留已存在文件和失败，后续只读验收。

## 待闭合项目

1. Natural V2 与 ROOT portable freeze/新 peer 原件。
2. V2 writer 字面名称和所有固定 case ID 的逐项交叉表。
3. 新运输完整独立源码审阅；本稿准备阶段没有 Python AST 或模块执行能力。
4. 最终 RUN、渲染 workflow/admission 的字节门及 ROOT 激活授权。
5. 正常 hosted runner 排队/版本准入；当前不承诺即时可用。
6. 唯一实际后的计数、精确输出、资源、所有原失败和平台生命周期只读验收。
