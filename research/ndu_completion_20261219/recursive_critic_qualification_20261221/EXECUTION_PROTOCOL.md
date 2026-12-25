# 固定 critic 有理资格：代码执行合同

本目录是原 recursive_critic_bounds_20261221 六文稿的后继实现候选。当前仅编写与 AST 静态解析，没有 import 科学模块、生成实例、调用 reference 或运行 checker。原理论、常数和预声明计划保持不变。

## 科学输入与预算

INPUT_BINDINGS.json 绑定原六文稿及旧 finite_oracle.py。PLAN 固定 SHA4bc51e4491bd992c679fb33905c7e7cc3f3a201063ff4d2a3101f5e2d27d2899；参考源固定 cc70d23bcc9b64b73c345d439b0033abe397e30cc4c985ca77aac5acf7030c75。它只作为18次独立根见证，不修改原源、不调用其余旧资格。

新代码分为 exact_math、node_ledger、other_cases、check_critic。内部参数维度为1，仅θ求导，φ=1/2。T18/H9/N4/U31共62例、366具名数学检查，另列结构/身份检查，不混为新的数学断言。

T保留126节点；H保留48方向；N保留4反例；U保留31更新记录。9个真实负增益、6个正增益却拒绝案例必须保留。预期不当作实际观测结果；计数不符即失败。

entropic真实值和critic保存正有理指数见证，梯度为精确分数；值误差和残差用K=32固定有理log区间、几何余项和已声明R界。禁止浮点log/exp、改K、改常数或删例。所有Fraction输出分子/分母。

节点逻辑与旧Dual根参考分别实现。局部实际导数范数检查只覆盖所列点，整条子值线段及全参数域的常数仍依赖原数学证明；有限例不冒充全维证明、学习critic、真实模型泛化或无偏随机估计。

## 冻结接口

未来 SOURCE_FREEZE.json schema为 hepta.ndu.recursive-critic-qualification.freeze.v1，sources必须恰为本目录六项：四Python、INPUT_BINDINGS.json、EXECUTION_PROTOCOL.md。每项保存bytes/sha256。 正式运行目录也必须恰含这六项和 SOURCE_FREEZE.json，逐项要求普通文件且非符号链接，拒绝额外模块、目录或缓存。该目录清单在科学导入前记录并验证，退出时再次记录比较；实际进程同时必须处于 isolated 模式。此门修复仅声明的文件哈希不能排除同目录标准库遮蔽文件的问题；不声称锁住其他进程的并发写入。

runtime.version固定3.14.4；runtime.executable为path/bytes/sha256；runtime.files为所用标准库/扩展实际文件路径到bytes/sha256的完整冻结映射。正式冻结由实际ROG身份准备产生，当前没有新freeze。完整解释器/依赖闭包不能由版本号代替。

启动候选形态为固定CPython -I -B check_critic.py --freeze-sha256 <published> --publication <fixed40hex> --output <new-outside-source-root>。-I下仅在输入/自身/运行时验证后加入这个已冻结目录，再导入三个科学模块和固定旧参考。不得提前复用同名模块。

外层须独立拥有唯一科学进程，实际wait上限180s、HeptaRuntime监管300s、CPU100%、512MiB、请求nice10。外层源码/实际工具终态与完整分流由根后继单独冻结。这里没有编写或启动外层。

## 原件与失败语义

records.jsonl逐节点/方向/反例/更新、逐具名检查持久flush/fsync。日志异常锁存并传播，最终通过必须没有任一日志失败。首个具名检查失败停止，不修改输入后重跑。

RESULT.json区分意图退出码与真实OS退出；内部passed不能代替外层Popen/HeptaRuntime实际wait。main_wall_seconds起于main内部输出目录建立后，不是进程端到端时间。MANIFEST.json包含输出的实际字节和SHA，不含自身。

科学输入、原参考、六源、freeze本身、解释器及声明运行时文件前后核对。身份异常/数学失败/资源失败均保留首个失败、已有记录和外部真实退出。若最早mkdir或持久写入本身失败，可能只有外层日志，不能把缺少RESULT当作成功。

当前没有模型、训练、NumPy/Torch、原生调用、数据读取、云分配或未来执行授权。应先独立静态审阅、冻结发布与远端逐字核验，根再授权唯一运行。
