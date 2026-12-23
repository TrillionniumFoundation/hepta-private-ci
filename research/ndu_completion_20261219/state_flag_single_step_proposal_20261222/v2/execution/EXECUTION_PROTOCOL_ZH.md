# Scalar-c：唯一完整执行合同（SOURCE ONLY）

本v2修正候选尚未执行完整科学。v1已实际完成31例71检查，随后首条P* JSON因NumPy int64失败，q+未调用；原失败全树保留。v2仅将positive_cast_underflows显式转为原生int，不改变数值、reference、阈值、提案或PLAN；不使用default=str，也不放宽非有限值门。正式运行前，root统一核候选、生成/发布完整freeze并回读；本稿不预写成功，不新增用户审批。

## 固定入口与来源

新独立任务根 `/home/qian-qi/.cache/hepta-ndu-scalar-c-282018167c22-v2`，frozen_v2与run_v2分离；输出全新create-only，不覆盖旧stateflag/shared-credit源或结果。source文件、4个原字节reference、execution源、原Owner与RUNTIME、完整INPUT_BINDINGS都进入单一SOURCE_FREEZE；freeze自身由调用者SHA绑定。

调用receipt必须为 `hepta.scalar-c.publication.v1`，含publication、全部frozen文件（含freeze）的bytes/SHA256字典files、readback_all_equal=true、actual_ls_remote={exit_code:0,observed_commit:publication}。receipt内容及SHA在运行前由root实际Git读回生成，不能把40位字符串当发布依据。它放任务根，不能进入已闭合frozen目录造成自引用。

gate在科学import前核完全闭合普通文件树、AST字面RUN_PLAN/边界PLAN、旧10输入、48缓存及3个原RESULT的完整身份和元数据关系。原7770B freeze另绑定；不得重写旧c_accept。全部科学及输入/runtime字节在结束后再核，前后快照必须相同。

RUNTIME严格复用7555B af63a277…：Python3.14.4、Torch2.14.0+cpu、NumPy2.3.5以及14个选定入口/native文件。原legacy_gate不改变函数逻辑：两个明确runtime普通文件保留nlink10/3，其余1；声明的Python/libpython链接逐段核对。这里不是整个stdlib/发行版闭包、恶意解释器防护或任意时间不变证明。legacy_gate.py实际5773B/490496cb…，Owner7343B/a242cbb4…保持原字节。

## 顺序、资源与退出

parent使用固定Python `-I -S -B`，child同Python `-I -B`以使用原科学环境。两者拒绝-O，路径通过显式已核source/reference目录加入。先确认numpy/torch尚未导入，只运行31/71固定边界资格；通过后才导入run_scalar和真实模型。旧6337、46/260、8/78以及MNIST/原33点均不重跑。

至多创建一次child：在owner.launch之前锚定绝对900秒deadline；launch内日志时间不延后起点，wait仅传剩余时长，wait返回时已到deadline即保守拒绝（即使Owner刚观察到terminal）。该窗口包含child门、边界、导入、58文件解码、三个proposal、48个body批/双actor端点和收尾。Owner之后独立5秒leader wait、5秒后代收口；H请求960秒/CPU100%/2GiB/nice10。输入首末hash/IO和系统调度不获绝对时长保证，外层H是真正独立上界。完整stdout/stderr保存到文件，所有已创建child的正常/失败收尾均需实际Popen.wait及ECHILD；创建前失败不伪造wait；最终还须读取H权威终态和双EOF。

emit日志错误只锁存，不阻止Owner cleanup；terminate/reap/drain各自try，任何失败整体fail closed。只有actual_child_exit=0、无timeout、空后代ECHILD、日志完整、首末身份一致、inner manifest和driver/science计数全通过才 outer passed。三seed收益为负可以是完整执行结果，不能因accepted=false伪报运行错误或删负项。

## 失败/IO的真实范围

qualify_intervals的mkdir/open在其try前，close/RESULT也可能I/O失败；不能保证任意失败都有完整CASES/RESULT。seed setup也可能尚无模型或BATCH。此时由外层真实退出、stderr、可得部分文件/DRIVER_RESULT承接，不能伪造缺失原件。新law失败尽可能保留P*先写记录和counts=-1/valid mask；任何保存失败继续传播为失败，绝不把不完整manifest当完成。

scientific RESULT保留scalar完整执行判定；DRIVER_RESULT另记首末来源门/导入/边界/封存状态。两者都必须成功；不可覆盖一个以掩盖另一个。outer RESULT只说明受控child实际退出与保存门；H terminal另存，不由内层JSON代替。

## 数量与成本

新科学预算由RUN_PLAN字面固定：3×512×2端点；1536 body输入/48批；body939835392、actor实际106168320、audit106168320，合计1152172032 MAC；0BP、0optimizer、0抽样、0GPU。58 NPZ只含原10输入和48分卷的12个c=0成员。所有提案在任何body前固定。

P* actual节点400896另列缓存提案节点216576，baseline exact law复用后精确叶983040；q+逻辑请求400896、支持对983040、指标行6144。compiler真实cache miss/整数操作另计；不能把400896当全部compiler执行次数。真实loop、compiler、区间、hash、解码、输出和MaxRSS分开保存，不能仅凭MAC称端到端提速。

SOURCE_ONLY请求模板只有publication与receipt SHA待root真实发布后填入；唯一key不复用失败或未知任务的新身份。任何未知只读同一job，不自动retry/调阈值。新actor是独立研究候选，无生产pointer和旧acceptance修改。
