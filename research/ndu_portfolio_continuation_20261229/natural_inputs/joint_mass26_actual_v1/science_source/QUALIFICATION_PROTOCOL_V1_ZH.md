# 联合质量敏感性 26 案资格协议 V1

状态：SOURCE_ONLY。原候选、参考和本资格入口均未在本阶段导入、执行或做 AST。当前只有文本及身份工作；实际 RUN 必须由 ROOT 末审及 Runtime 单次执行。

## 1. 固定目标和继承

原样继承 joint_mass_sensitivity V2 的12个payload：4候选模块、2原fixture/oracle、6原理论/计划/接口/依据/修订文件。原8P18R、全部Fraction、操作帽、5秒单次门，以及零NDU根/FD/AD/模型/媒体/采样不变。旧文档“资格入口尚未生成”保留其历史状态，本协议只新增独立资格入口，不改旧文件。

ROOT核心独审：ROOT_INDEPENDENT_IMPLEMENTATION_REVIEW_V2.json，blob 5ec3f4a77fdc1b6938d4acb75a74c49ae571fc09，11524B，SHA256 fe10a49a21b6fc607754f0b718aa133a0f993715a0fd37a4d8cf0c922b3a76ce。该通过不等于本入口已经执行或独审。

范围限有限声明b/K/db/dK和固定二次C的两矩方向。自然物理P、encoder/HCSN导数、learned critic、真实训练收益、费用标定与owner权限仍未闭合。输出DENY_ALL，physical_calibration/full_host_cost为null。

## 2. 具体入口和来源门

唯一脚本为RUN_QUALIFICATION.py，加入当前source_root/science_repo后导入joint_mass_qualification_v1.qualify.main。不使用python -m qualify替代路径。脚本在导入资格包前拒本source树的pyc和预加载资格包，并禁用后续bytecode写入；前后source门再次确认无pyc，避免用旁路缓存替代已钉源码。

未来argv：python RUN_QUALIFICATION.py --source-root SOURCE_ROOT --source-freeze SOURCE_ROOT/SOURCE_FREEZE_V1.json --source-freeze-sha256 RUN_PIN --output NEW_EMPTY_NAMESPACE

绝对路径和RUN_PIN须由真正RUN冻结，以上占位符不是已批准命令。输出目录必须尚不存在，父目录已存在且无symlink别名；不覆盖、清理或重试。为固定记录容量，source/output绝对根限定512字节内ASCII字母、数字、下划线、点、斜线和连字符；这仅限定本资格namespace，不缩减候选数学输入域。freeze必须是该source根的SOURCE_FREEZE_V1.json。

RUN绑定SOURCE_FREEZE_V1.json的SHA。入口核26个payload完整路径集合、bytes/lines/SHA256/Git blob身份，逐路径拒symlink。Python3.12、实际单CPU affinity、RLIMIT_AS两端512MiB、RLIMIT_FSIZE两端2MiB；仅记录进程限制，不声称aggregate cgroup。

候选包从固定目录一次加载，预缓存同名候选/fixture/reference拒绝。JointDirection/结果/异常/WorkSnapshot为同一名义类型。资格、候选、fixture及后导入oracle的file/spec.origin/package path和局部函数code filename逐项读回，前后模块对象与源码身份核验。此门用于受信冻结源码，不是任意恶意monkeypatch的安全证明。

## 3. 固定账本及事前原件

顺序P01..P08后R01..R18，每案只尝试一次directional_moments。ENTERED先持久完整输入、Fraction/tuple/list类型、预定错误、operation_limit、preexpired与输入身份；OBSERVED保留完整返回或实际异常/WorkSnapshot、输入后身份、调用时间与各判断。partial/candidate_NN逐次create-only记录已进入/未进入案名。

调用数是函数边界invocation_attempted；异步中断且没有返回或WorkSnapshot时，不推断已完成工作。成功须26个已观察结局：8返回、18精确拒绝。attempts/by_kind/completed_branches按原结果保留，不填充未观测计数。

R01–R16要求exact SensitivityError/指定code/completed_branches0。R17固定limit1500，要求WORK_LIMIT/attempts1501/completed_branches1/无部分结果。R18固定deadline0，要求exact SensitivityDeadline/DEADLINE/attempts1/completed_branches0/expired=true。R18只覆盖preexpired，不称late partial或信号故障覆盖。

候选单次有效门至多5秒、operations<=4096；R17保持1500。P08成功attempts2321。非预期call异常在计时/序列化前即登记primary，后续错误不能替换。输入构造、fixture内部构造、核对、写盘与来源检查都是实际host工作，不当native W或免费分析。

## 4. 先完整封存候选，再加载参考

候选阶段原目录恰79件：SOURCE_BEFORE一件（完整源码及模块origin均在内）、26ENTERED+26OBSERVED、26partial。CASE_SEAL完整列79件实际bytes/SHA，fsync/readback后为第80件；重新核全部80件、source及module后，才导入原polynomial_reference.py。

REFERENCE_MODULE保存seal完成、import开始/完成monotonic时点和真实module来源。独立参考恰8次，只接原b/K/db/dK/C，使用原多项式卷积/商式，不使用候选adjoint生成参考。每次ENTERED/OBSERVED/partial全留，参考25件（含MODULE）另封REFERENCE_SEAL。

逐分支exact比较m/dm/q/dq、kind、四矩/方向，再比六全局量；没有容差。检查posterior/null/birth、总概率/切向与DENY_ALL。P01/P04/P05/P06/P07手工值不变；P08参考steps2569。P02明确同原例的g=(-7/2,-13/2)，只检此固定点，不称完整Jacobian资格。

参考每次8192算术步、至多5秒；失败不重试。最后重新核80候选原件、全部source/module，写SOURCE_AFTER。参考不得回改候选或指导重选。完整成功总候选attempts上界26*4096=106496、参考上界8*8192=65536；实际总数记录，不把上界冒充测量。

## 5. 时间和失败

PhaseClock使用monotonic_ns及唯一45秒SIGALRM；过期flag持久。候选/参考入口前及返回后、正常IO检查、最终stdout flush后与disarm后都有检查。既有process timer不覆盖。单次core预到期异常与全局QualificationDeadline是不同名义类型。

调用错误先登记原primary/tb；计时、编码、OBSERVED/partial、close/fsync、最终回执、stderr和disarm失败仅追加secondary。每案finalization自身也受保护，保留错误后立即raise_first，不能消费一次deadline后继续下一候选/参考。

超时后的失败原件保存不再走科学phase clock，但仍受具体RUN的整树60秒/外层90秒监督和文件帽；这不是继续科学调用的权限。失败保存本身出错时原异常仍重抛，partial原字节不覆盖，不能称完整收取。预定的全部文件名不因失败增删后改成通过。

QUALIFICATION或TERMINAL已经写true后若发生final输出/时限失败，原文件不改，另写FAILURE并真实非零退出。必须同时核最终exit0、所有固定门、完整原件、实际监督/保留门；单看Q=true不足。

HOST_TIMING明确只覆盖CLI解析后main建立PhaseClock到最终语义/source/resource检查，排除process启动/资格包import/CLI与其后最终写盘/stdout；terminal、stdout和最终phase检查另有时间点。真正整过程wall/CPU/退出和ECHILD由复用的外层监督记录。所有未知货币/计算费保持null。

## 6. 输出、位数及容量

所有输出是纯JSON元数据。Fraction编码为带符号十六进制分子/正分母；tuple显式标记，list不重标签。固定案例有理数的纸面界小于4096bits，资格wire按此门；生产core的524288-bit门不变。本wire不对任意生产输入宣称完备。

正常110科学文件：8顶层、52case、26candidate partial、16reference、8reference partial。失败允许独立FAILURE一件，实际白名单最多111件；写入器另硬门120件、24MiB总量、每件2MiB，已写partial字节也计入。全部文件create-only，零原件删除。

固定形状容量的保守纸面估计：每个Fraction wire不超过2080B；P08完整返回至多130个Fraction，正常正例OBSERVED<=320KiB，负例OBSERVED<=64KiB；oracle完整返回至多102个Fraction，<=256KiB。34份ENTERED各<=64KiB；34份partial各<=192KiB；8顶层各<=512KiB。合计不超过19MiB，低于24MiB。来源path/固定标识与检查名受已冻结文本限定；任意异常超帽会实际失败，不裁剪数学输入或扩大帽。失败trace字段有明确截断标志，原异常对象/tb仍由真实进程重抛。

完整RUN仍须另计外层回执/原两流/manifest；不得把110/111当作整个任务文件数。复用已审supervisor/retention模式并重新冻结名字和预算，不能把belief28旧128件或其旧RUN直接当本资格通过。当前没有RUN或执行授权。

## 7. 依赖与审阅分组

新增12Py：entry+package init；contract/clock/wire；evidence/admission；checks/collect；oracle/run；qualify。所有原core/oracle/fixture正文逐字继承。无第三方包、网络、子进程、模型、媒体读取或外部数据。来源文件自身由RUN pins保护，可信模块边界如原API所述。

所有逻辑审阅组小于500人工源码行。Freeze/candidate/locations只做身份元数据，不冒充Python语法或数值测试；本阶段不调用AST、candidate、reference、supervisor或decoder。
