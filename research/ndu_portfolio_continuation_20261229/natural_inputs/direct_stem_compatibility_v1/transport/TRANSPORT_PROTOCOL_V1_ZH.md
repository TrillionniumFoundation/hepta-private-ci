# B01 六前向：独立运输合同 V1

状态：SOURCE_ONLY。此目录只提供标准库包生成器、薄入口、独立监督进程和取证归档；尚未构建最终RUN或分配/启动科学。唯一执行者为runtime，须先有ROOT最终RUN门。

## 1. 执行身份

本包唯一科学目标为 qualification_source_v2 的20源：
SOURCE_FREEZE_V2.json SHA256 1729582e72597cc24b6065a1c756e55edd93ce963a7547c7f7a59c8d9b92c07b。
12个B01 V2依赖与原科学准入门不动。相对V1资格，仅full.child_resume修复清理/日志异常掩盖primary的F01。V1源、原peer、精确patch保留在既有版本目录，不复制成新版执行记录。

入口按路径调用，不用-m猜根：
python -B <science_repo>/tools/hcsn/direct_stem_20261227/compatibility_qualification_v1/qualify.py --mode full --repo <science_repo> --output <new_results> --source-freeze <frozen_manifest> --freeze-sha <exact_sha>。

BUILD_BUNDLE只读并逐字核freeze/locations/20源，AST检查，不导入科学模块。最终RUN、packet、source.py由runtime用本源生成，源前后身份再核。source.py不超过256KiB，压缩packet解开不超过2MiB，28至64个唯一公开成员；每源至多256KiB。不拆成多个作业规避入口限制。

## 2. 环境和路由

模型源已经固定Python3.12.3、Torch2.9.1+cpu、CPU/F32。ENVIRONMENT_BINDING_V1.json须同时绑定本科学freeze和明确route，并给python_version、torch_version、torch_git_version、cuda_version、torch_config_sha256、dtype、device七个环境字段。SCIENCE_CHILD在独立OS进程实际读取同七字段，逐项相等才进入原entry一次。包装导入Torch仅用于环境信息，不建模型、不读权重、不设置新数值阈值；线程由科学configure固定1/interop1。

允许route枚举rog或colab_cpu600；枚举本身不是可用性或准入证明。只有ROG记录H MemoryMax请求2147483648，cloud为null。最近qiqian实际3.13.18/2.14.1不满足此F32源的版本合同；此前FP64迁移不扩张到本任务。runtime须保留本轮safe route证据和最终环境绑定，不写入endpoint/session/key原件。现有route V1引用旧资格freeze只作为当时来源；最终RUN和环境绑定必须指本20源V2，不能修改旧route原件掩盖时间。

驱动固定1个可用affinity CPU、AS16GiB逐进程、FSIZE4MiB逐文件。继承上限不足直接拒绝，不抬高已有更严限制。内部活动120s、科学整树180s、外层H300s；child原60s/失败cleanup5s不改。监督器等待195s含原180s及有限清理，异常时终止监督器再等7s。cgroup路径、memory.max、cpu.max、本人PIDmembership只记录实际观察，AS或H请求均不算aggregate已建立。

## 3. 输入和固定工作

当前运行没有外部private输入，private_inputs={}、legacy_manifest_input=null。输入公式、解析smoke checkpoint均由既有科学源创建一次，不嵌私有payload。无新legacy档案，不用改标签的V2代替历史原件。此包装不启用可选legacy输入；将来如果提供真实旧manifest，需要另明示RUN/输入合同。当前历史覆盖false并不阻止current V2六前向资格单独判定。

固定成功工作：6 root entries/completions、96 Linear entries、1,830,400 dense MAC、6,400 cell-coordinate updates、30,688返回Tensor逻辑bytes；4次实际加载、148,848累计标量赋值、每模型37,212参数；一次解析构造、一次真实参数导出、25拒绝；0backward/optimizer/native数值调用。R1的Python admission helper不是native数值执行。驱动只核原报告计量，不额外调用模型/算子，不读NPZ/PT内容。科学失败时完整组合计量可能unknown，不填0，不重跑凑数。

## 4. 进程边界与原异常

薄entry只解包driver、IO和stream三个已核模块，在新的OS driver内执行。driver再起独立Linux subreaper监督器，监督器起SCIENCE_CHILD，后者预检后runpy进入原entry；原entry内部只产生一次fresh resume子进程。监督器负责整个后代树，包括leader先退与独立session孤儿。

completion_supervisor.py逐字来自已执行structured_context运输，SHA8ab67a16fe91aa72a7daf8d3fb18d79d593b729424dd67961f3f016d89e43bde。它是原ff8d监督器仅两处deadline上限literal改600的已审派生；不能标成原ff8d。实际本任务只传180。ECHILD/收养/杀后代流程未改。没有为本运输重跑旧清理夹具。

driver将wait异常存primary，并逐项记录terminate/wait/flush/fsync/close的retention_errors，不让secondary替换primary。只有监督器明确complete_tree_quiescent=true之后才允许结果/日志/source-after hash与归档；未到ECHILD只写QUIESCENCE_FAILURE_RECEIPT，拒绝把可能继续写的文件称完整artifact。外层runtime仍须处理自身终态和资源回执。硬kill只保证已持久化原件，不补算丢失工作。

## 5. 明确公私清单

科学公开白名单固定7项：

- QUALIFICATION.json、EVENTS.jsonl、child.stdout.log、child.stderr.log；
- resume_child/QUALIFICATION.json、resume_child/RESUME_RESULT.json、resume_child/EVENTS.jsonl。

再加入精确公开源、RESOURCES、CHILD_COMMAND/PREFLIGHT、SUPERVISOR_COMMAND/RECEIPT、RUN_RECEIPT及四个监督/科学stdout/stderr。未列入白名单的科学输出一律归私有并使正常inventory门失败。

private/与resume_child/private/下所有checkpoint、snapshot、参数、模型输出、输入数组、mutants和source副本都完整归私有。遍历最多256文件、目录深度最多10，不跟symlink/硬链接。此上限溢出即保留原目录并失败，不删项；原write_checkpoint会自行清理尚未发布的construction临时目录，本包装不声称恢复库已删除的文件。归档不反序列化Tensor/NPZ/checkpoint，只做字节/CRC/身份。成功时还逐项核parent/child Evidence.artifacts实际文件，未被Evidence列出的checkpoint文件仍由完整私有树inventory保留。

## 6. 流式交付和容量

复用已通过的volume_stream.py原字节dbc93beb3c5d374351199b10561467ceb7211b07af35744c314b56491572b3ad。其历史training_public/training_private文件名前缀只是运输元数据，不表示本任务训练。

两份逻辑ZIP不先写成大磁盘ZIP：4个公开volume+24个私有volume+1manifest共29用户regular artifacts，另给平台2reserved留位。每件<=4MiB；逻辑片段至多4MiB−4096。未用volume是实际存在、可核CRC/SHA的22B空ZIP，manifest明确unused，不能把缺文件冒充正常结果。规则来自既有installed末端检查与已成功structured运输，但最终本任务仍按真实文件计量。

用户全部payload+manifest<=88MiB，另外保守预留2×4MiB给平台reserved，上界总量<=96MiB。manifest列actual_user_delivery_bytes、reserved_provider_maximum_bytes、total_with_reserved_upper_bound_bytes，不虚构平台实际尺寸。共享LogicalBudget先留完整4MiB manifest和每volume4096开销。到任意上限保留源文件/已写分片并失败，不删不利结果、不开第二任务绕门。

RECOVER默认仅public；private必须显式选择。每volume和fragment逐字核，完整logical ZIP再核每member。archive_complete=false时只在显式--preserve-incomplete-stream下重组原字节，不称valid ZIP、成功科学或可反序列化Tensor。成功交付门不保证任意失败残件都一定能落进固定容量。

## 7. 交接与未闭合范围

本运输源冻结后，runtime负责最终环境/route/bundle和ROOT末审；builder输出状态PREPARED_NOT_EXECUTED。科学只能一次，失败原件照实保留。current六前向通过也只闭合加载→状态跨进程→真实参数导出链，不证明legacy执行等价、七类head有自然语义、HIA原生模型实现、质量优势或foundation完成。
