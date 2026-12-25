# 已验证源码字节加载：最小修复及6项独立功能资格

状态：SOURCE_ONLY，0 loader执行、0旧数学模块import、0旧18/25重跑、0模型/DP。本次仅准备新唯一请求，待根全文审阅。

## 1. 保留原失败，修复真实加载缺口

原policy/DP18唯一执行的18数学例和全部操作数通过，但6次未绑定pycache读取被原audit拒绝，故整体exit2/FAILED。末尾source/interpreter/resource读回未执行。它们不被本版回写；另行later字节核对只说明核对时源码和解释器相同。

-B不能阻止普通import尝试读取缓存。改为直接消费caller已经核完的source bytes：全bundle先核唯一模块名、规范绝对origin、大小/SHA与当前sys.modules无冲突；再把全bundle编译完成，最后按固定依赖顺序注册ModuleType并exec。无SourceFileLoader、不改sys.path、不读或写pycache，也不放宽audit。

模块在exec前注册，支持dataclasses等对__module__/sys.modules的正常查找。exec后核原module对象及__name__/__file__/__package__/__spec__/__loader__/__cached__身份。异常时只清理本调用创建的名字，保留先存和无关模块。清理步数与实际有绑定被移除的次数分开计数。上限8模块、总源码1MiB；caller仍须提供CPU/AS/文件审计，helper不是不可信Python的安全沙箱。

## 2. 与原入口的最小联系

`SOURCE_LOAD_ONLY_INTEGRATION.diff` 和完整 `ORIGINAL18_LOADER_INTEGRATION_REVIEW_ONLY.py` 只用于审阅：inline加载函数AST逐字语义等于本helper；保留原所有数学循环和断言；将原六次import改为已核bytes的顺序加载，并记录新loader计数。顺序为rational_f32→f32_coordinate_interval→exact_affine_policy_cells→exact_incremental_fixed_law→frozen_value_core→functional_cases。

原v1 runner完整字节不变。review-only副本的main guard明确拒绝执行，没有新protocol/request指向它。不得用本次新loader资格许可重跑原18数学例。这份静态接线图也不等于改过的整个旧runner已经运行通过。

## 3. 恰好6个新loader例

|序号|用例|冻结判据|
|---|---|---|
|1|冷启动的3个固定合成source依赖|依赖对象相同，dataclass module身份正确，无cache；定义的algorithm trap不调用|
|2|完整source SHA不匹配|在编译/注册前拒绝|
|3|重复模块名|在编译/注册前拒绝，无部分安装|
|4|预存模块冲突|原对象与内容原样保留|
|5|第二模块SyntaxError|全bundle预编译阶段失败，0module exec|
|6|第二模块执行抛错|首模块与失败模块都清理；无关sentinel保留；不重试|

fixtures只含少量常量、class/def定义、依赖import及字面异常，不包含旧policy/DP模块。新runner显式禁止导入functional_cases、两个旧数学后端、RN32/rank helper、原value core，以及模型/SDK/网络模块。算法trap只检查计数为0，不能调用它来证明“没调用”。

6次loader intent：1成功、5预定拒绝。总source-spec intent11、verified8、compile intent7/return6、module install5、module exec intent5/return4；执行失败清理2步、实际移除2个模块。另直接编译/加载helper自身恰好一次，4个bootstrap intent/return分别记录。所有实际计数与固定字面预期相等才通过。

## 4. 独立资源和完整终态

一次普通Python进程，-I -S -B；5/6CPU秒、15模块wall秒、AS256MiB、FSIZE1MiB、NOFILE64、CORE0、CPU0/nice15。不使用原18的key或execution目录；新key仅代表独立新loader功能，不是掩盖旧失败的重试。

只读3个固定输入：runner、loader源码、literal fixtures；bootstrap从核完的loader bytes直接compile/exec，自己也不普通import。audit只允许这些原件、协议、解释器、标准runtime和新输出，未绑定cache/数据路径继续拒绝。科学源码和任何真实H/V不是输入。

case STARTED/COMPLETED逐条耐久记录。成功后必须实际完成新source/interpreter全字读回、无旧目标模块、无denials及末尾CPU/AS/FSIZE/NOFILE/CORE/affinity/nice读回。失败保留两流、traceback、所有计数与前缀，不自动重跑。进程CPU为self快照及模块delta，非wait4；工具wall另列。

## 5. 资格边界

若6例通过，只获得这份新loader在固定合成模块的功能资格。原policy/DP18总状态仍失败，其18数学例实际结果仍可独立引用；不宣称已经重新通过旧入口。这个修复也不提供BLAS单调性、模型质量或任何真实参数族最优性。

本准备只执行源码AST、文本差异与完整byte pins检查，没有import这个helper、没有运行fixture，也没有修改原失败结果。
