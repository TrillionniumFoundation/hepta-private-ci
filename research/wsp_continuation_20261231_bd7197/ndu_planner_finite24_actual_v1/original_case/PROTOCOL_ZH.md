# NDU planner 24-case 单次有限核验协议 v1

## 目标与当前状态

本包将已审 planner_bounds.py 的24个预声明语义病例展开成完整、固定输入和预先解析预期。它核验有理算术、UNKNOWN 传播、松弛上下界方向、严格 gain 与搜索停止的区别。不是实际收益优化、统计抽样、神经策略训练或 HIA 机器码资格。

当前仅源构造、文本/JSON 元数据、SHA 与 Git/ZIP 原字保存。新 Python 源未 parse/import/compile/run；24病例、25接口调用均未执行，所有未来实际结果为空。source review、实际运行环境、正常 provider 外部限额与 Root admission 分别绑定。源冻结不代替执行许可。

原 planner 的18,020 B保持原字；旧19件和原 freeze不改。原 p_t 概率量词修订另列 r2 正文与 diff、独立数学审查，不把旧原件悄改。当前没有改变真实收益定义，没有真实 ε/η/γ 的签发，也没有接受或生产权限。

## 固定输入和输出预期

FIXED_INPUTS.json：24病例，25个完整请求，输入顺序 B01…A04 固定。仅 G01 调用两次。所有有理数用 signed canonical hex numerator 与 positive denominator 运输；全程不经 binary64 或 JavaScript Number 数值转换。W01 bool、W02非约分形式为固定拒绝输入，不预先“修复”。

EXPECTED_OUTCOMES.json：97项明确字段相等断言、1项G01相等关系、6项精确错误消息。来源是 ANALYTIC_EXPECTATIONS_ZH.md 手工推导，不由目标函数产生。成功返回完整记录，不只保存被检查的子集。所有19个返回另有61项权限字段为false的检查。

每次输入最多2 cells、2 candidates、4项总残差、33个有理字段；总共487个有理字段，2580 JSON值节点，深度10。前置形状检查与SHA共同固定这些约束。输入分量≤8 bits；固定表达式的64 magnitude bits保守解析界见解析文。返回分量实际峰值在运行后记录，内部峰值未插桩，保持null，不以返回峰值代替。

代表点 θ=(1/2,1/2)在合法D内。有理外包只提供D内距离覆盖，绝不在D外套用Lipschitz常数。A02的较大支持例 coverage=UNKNOWN，不声称小矩形覆盖其新D。

## 成功计划计数

- Bellman loss 4、ratio 2、evaluate_bounds 17、a-priori 2，共25次。
- 19次返回、6次预期 ValueError、24病例通过。
- 显式断言97、关系断言1、权限字段检查61。
- 100条JSONL：起止2、病例起止48、调用开始25、返回19、预期错误6。
- 本包显式 compile/exec各2次，仅加载fixture_checks与原planner定义；解释器对入口与stdlib的正常装载不冒计入这个子账，也不是HIA编译。
- H/SDK/VM/HIA native、模型/forward/梯度/优化器/RNG/采样均0。CPython/stdlib内部机器码正常存在，不作相反声明。
- 开始边界、API返回、日志已fsync及病例已完成分别计数。失败时只报告真实已观察前缀，不把开始数当完成数。

## 独立资源界

科学组件为一个新CPython进程，不在累计CPU已消耗的长期kernel中exec。由已绑定解释器以 -I -B 启动，优化级别0。内部不创建子进程，不调用CLI、网络、SDK或模型。普通provider控制与事后收集不算本包内部进程，但须单独记录其资源与实际退出。

- 成功须在首个monotonic时点后8秒内完成最后目录fsync和输出检查。
- SIGALRM 8秒直接os._exit(124)，不是可捕获后继续的超时异常；它仍是CPython信号处理触发，不冒称OS硬期限。
- 独立外层必须从目标进程创建到退出最多10秒，覆盖Python启动及所有失败收尾。Root须按正常provider/受审外层合同绑定真实限额；未取得则不可派。
- CPU RLIMIT软5秒/硬6秒，从进程创建累计；SIGXCPU直接退出152。成功最终CPU<5秒。
- RLIMIT_AS=256MiB；RLIMIT_FSIZE=1MiB；core dump=0；单CPU亲和。两deadline信号在安装handler/限额后显式unblock。
- 数学输入原文件≤128KiB，预期≤32KiB；冻结单源文件≤256KiB，源码合计≤1MiB。
- 最多64项运行库文件，每项≤32MiB、合计≤64MiB；显式byte helper总读取≤144MiB，包括前后哈希。这个I/O账不包含解释器/stdlib导入器内部读取，后者不冒完整计量。
- actual_once最终整树≤1MiB、最多8个普通文件；RECORDS≤768KiB、单行≤32KiB；其他每件≤64KiB。成功精确5件，失败可追加FAILURE而不覆写已有件。
- stdout成功摘要≤4KiB；外部stdout/stderr各≤16KiB并原字保存。provider总artifact上限另由真实正常合同核定，不能因worker本地1MiB门就省略检查。

## 环境、准入与生命周期

source/prepare_environment.py 是独立metadata入口，不导入planner或fixture_checks、不运行任何病例。它在同样的8秒trigger/10秒外层、5/6CPU、256MiB界内，只核源字节、观察19个stdlib模块身份、散列解释器和实际模块文件，create-only写 ENVIRONMENT.json 与 metadata_once/METADATA_RESULT.json。它可能为观察路径而导入stdlib及其C扩展，不能把这描述成所有模块/native均未加载。

解释器名义sys.executable与实际regular文件路径分别保留。字节哈希仅打开resolve后的regular文件，O_NOFOLLOW不放宽，不再把symlink叶误当普通文件。真正科学进程必须与该环境的版本、机器、名义路径、模块路径/源字节完全一致，并在前后重核。该key集合明确不是全OS、libc、动态链接器的完整闭包。metadata成功也必须有外部exit0；仅存在ENVIRONMENT.json不够。

Root后续create-only填真实 INDEPENDENT_SOURCE_REVIEW.json、EXTERNAL_LIMIT_BINDING.json 与 ROOT_ADMISSION.json，不改 .template 原件。独审须绑定source freeze、FIXED_INPUTS与EXPECTED_OUTCOMES的SHA；只承认source eligible、science=false。Root admission才可把固定组件执行打开，生产权限仍false。外限额文件绑定已审正常plan/外层合同原件，仅作为Root审阅后的身份；本进程不能凭一个digest证明远端实际控制器遵守合同。

执行命令语义：
<已绑定名义Python> -I -B <ROOT>/source/run_once.py <ROOT_ADMISSION.json的SHA256>
ROOT由脚本父目录固定，实际admission必须与之完全一致。CLI只接受这一个SHA参数，不接受case列表、预算替换或任意参数。不存在运行时fixture构造或选择新输入。

先核Root/独审/环境/外层和完整源码，随后以os.mkdir创建actual_once；目录已存在立即拒绝，不重放、不覆盖、不在旧失败目录继续。新阶段即使只完成部分初始化也保留原字。普通错误可写FAILURE；deadline/OS kill可能来不及写，不能据此声称没有发生调用。

metadata与24-case科学身份分开。metadata key建议 EXECUTION_ID+"-metadata-once"，科学key是固定 EXECUTION_ID。由Root使用正常资源路由，account、profile、runtime所有权必须按实际plan验证；本包不提供绕过reservation、清理旧UNKNOWN或账号轮换的入口。当前正常route模板不可直接派发。

## 原始产物与失败收集

成功 actual_once 恰含 INTENT.json、RECORDS.jsonl、RESULT.json、ARTIFACT_MANIFEST.json、TERMINAL.json。manifest列前三件原字SHA；不自指，manifest/后写terminal由外部collect清单绑定。最终lstat检查覆盖manifest与terminal的真实字节，最后fsync后再次核时间和CPU。

TERMINAL状态为 WORKER_COMPLETION_RECORDED_PENDING_EXTERNAL_EXIT。必须再有authoritative外部exit0、完整collect及产物身份匹配，才可报告一次组件总成功。若后续final-check或stdout写入失败，早前RESULT/TERMINAL不能覆盖外部失败。

收集合同必须无条件收整个 ROOT/actual_once/**、原stdout/stderr、外层intent/request/start/status/exit。不以RESULT存在为收集条件；不只收FAILURE；不依赖成功ZIP。本worker根本不创建结果ZIP。正常collector应在成功与失败两路都接收原始目录。若最终一行JSONL残缺，保留完整字节；后续只可把它明确解析为已完整行前缀加原尾部，不能删尾假称完整。收集上限仍须满足provider原合同。

失败不自动重试，未完成case不补跑，输入/expected不改。后续修订需要新命名空间、source freeze、独审与Root准入，旧源/失败与外部终态保留。当前包不含伪造RESULT、实际计时或运行成功标记。

## 接受含义

组件通过只说明冻结的有限输入上，接口与固定解析预期相符，包括保留UNKNOWN、错误gap方向和缺失误差的拒绝。它不是对通用4096×4096输入域的穷尽验证，不证明所有Bellman/可实现/统计前提，不发行真实payoff误差，不认定负Brier即金融NDU，不改变AlwaysRestore。

下一阶段若要将算术planner接入实际系统，仍须绑定完整收益/策略/信息/费用、候选可行性、统一或联合统计前提及所有误差，并另审原机器接口。此包所有返回的adoption/scientific/native权限均为false。
