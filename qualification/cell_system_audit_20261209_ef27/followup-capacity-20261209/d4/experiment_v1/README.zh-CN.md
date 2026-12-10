# D4 两时步 D/E 四臂：冻结候选包

**本包冻结候选内容，尚未执行模型，尚未提交远端。** root 已独立审阅原 worker、区间实现、两时步梯度/cold Adam/Jacobian与源差分逻辑，并核对了 `d52d7ea7… → 36041dcee…` 的精确差异。本轮继续增加外层执行与两层注册；实际提交仍等待root审阅最终bundle。冻结文件本身不代表已经产生科学结果。

原 `experiment_draft/` 和其源文件、113项有限区间检查、初版文稿全部保留。本包 `worker.draft.py` / `verify_draft.py` 沿用文件名以减少无关改动，运行协议为 `protocol.json` 的 `FROZEN_UNEXECUTED_CANDIDATE`。附带 `D4_FOUR_ARM_DESIGN_DRAFT.zh-CN.md` 是冻结前设计原文，保留其历史状态说明；本文和协议说明当前封装。

`FREEZE_STATIC_REVIEW.json`保存17项AST/字节身份检查：原数值worker区段、profile/forward/query helper、verifier数值核心与区间模块均未改变。改变的是注册、文件布局、外层执行和费用绑定。静态builder还会独立验证Git路径成员证明、payload往返，以及6项当前code.py前导参数处理案例；它不执行launcher main或模型worker。

## 一个只提交一次的机制实验

固定 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8` 的原 `Model("diag_ssm",4,2,3,4,41)`，使用其真实Wx与Wh state块U。精确Fraction消元核实际矩阵，可逆性不成立就记录前置失败，不替换seed、父体或probe。cold readout fixture、两零事件、四臂D/E以及原Adam与草稿一致。

所有候选共享同一parent，四臂分别为none、D-only、E-only、D+E。每臂一次显式BPTT加一次原fit内BPTT，恰一次原Adam。固定两时步probe和16点history stencil；后者的源state由原forward得到，额外一次batch48 head查询复用它们，不增加recurrent事件。

| 原方法 | 物理调用数 | 样本工作量 |
| --- | ---: | ---: |
| constructor | 2 | parent与wide template |
| forward | 21 | 81条T2 history |
| BPTT | 8 | batch1；4显式＋4fit内部 |
| fit_step / Adam | 4 | 四臂各一步 |
| predict_from_state | 13 | 9×3＋4×48=219次query样本 |
| head | 34 | 300个head样本 |
| recurrent step | 42 | 162个事件样本 |
| initial_state | 21 | 每个forward一次 |

source code对象profiling保存真实梯度返回值，拟核显式与fit内部BPTT字节一致。Wh/Wy及未用权重保持不变，bh/by也真实更新；读出式使用更新后的bh。没有warm-moment迁移、owner重绑、生产采纳、任务收益或RSI结论。

## 两层注册消除循环依赖

先生成 **WORKER_REGISTRATION.json**，逐文件绑定worker、protocol、vendor、source manifest、verifier、interval模块和随包说明。它不绑定自己，也不绑定尚未生成的launcher。root保留这个原始注册。

然后将这些文件和WORKER_REGISTRATION一起生成确定性payload，写入`source.py`。launcher包含内部注册的固定SHA；提交时它必须与root原始内部注册一致，且worker通过显式`--registration-sha256`再次核对后才导入NumPy/source。

最后生成 **REGISTRATION.json**，绑定原始WORKER_REGISTRATION SHA、完整`source.py` SHA与payload SHA。该外部注册不进入payload，所以没有“注册需包含自己最终hash”的循环。root保留原始内外两份注册及静态BUILD_RECORD。

独立只读verifier必须由root提供：

- root保留的原始 `WORKER_REGISTRATION.json`；
- root保留的原始外部 `REGISTRATION.json`；
- provider返回、在archive外保存的launcher最终JSON receipt；
- 原始tar及provider返回的tar SHA；
- 安全提取后的attempt目录。

verifier拒绝把collected目录里的自报注册或receipt充当上述外部输入；它还核自己的实际运行字节、interval模块字节、archive中launcher的SHA与嵌入payload/注册pin、完整tar成员表和所有原件。

## 外层执行与失败留档

`source.py` 复用此前CD包已经审阅的POSIX受限执行路径：调用原 `scripts/hepta_ci_exec.py::execute_logged`，只dispatch一次worker；worker超时60秒，stdout上限1MiB，异常/超时/超输出杀掉该worker进程组并回收直接子进程。worker源码没有subprocess/session创建；逃逸session不在这个清理承诺内。没有自动重试或替代账号重放。

provider可能把自身`code.py`路径重复放在argv首部。launcher仅在该参数解析为**当前source文件本身**时移除一个前导路径，并同时记录received/effective/removed；不会用`parse_known_args`忽略其它未知参数。未知参数导致真实parser失败与失败tar，不会静默转成一次实验。

目录与artifact均exclusive-create。若失败发生在worker dispatch之后，缺失实际步骤计数记为unknown而非0。正常失败保留已有RESULT/ledger/事件/数组。若打包或入口层再出错，应急tar还会包含本次调用确实创建的原attempt与额外错误日志；不把原数据丢掉，也不将预先存在的陌生目录归为本次所有。

launcher结束时输出 `completed_unverified` 或失败状态。即使退出码0，也不宣称mechanism已通过；严格区间归档核验在root侧另行运行，并分别记录实际CPU。source本身不执行归档verifier。

## 完整费用边界

source最早在首次导入time后开始记self CPU/wall；之后的stdlib导入、解析、payload解码、Git成员证明、NumPy前置检查、worker等待与回收、失败处理、成员清单、tar生成/读取/hash全部包含。OS `RUSAGE_CHILDREN`的实际回收子进程CPU单列，最终总量只加一次：self CPU＋回收child CPU。不能再把worker自报CPU叠加进去。

tar内部LAUNCH是打包前checkpoint；tar完成后的CPU/wall通过外部最终JSON receipt返回，避免试图把“包含自身最终打包成本”的receipt塞回同一个tar造成循环。verifier核外部receipt的archive/source/payload/内部注册SHA、单次dispatch、回收状态和CPU加总。最终receipt打印自身的费用、解释器启动/代码编译到首次time时钟之前的费用、provider分配/队列/渲染/传输不在此时钟边界，另行记录，不能填成0或与模型CPU混同。

已有NumPy才运行；不在launcher下载或安装依赖。实际Python/NumPy版本、路径与仓库2.3.5 pin的匹配状态留档；不匹配时只报该环境的数值机制观察，不冒充正式CI。无GPU需要。

## 实际数值方法

连续参考函数把归档Float64视为精确dyadic，再以实数sigmoid/tanh定义方程。区间端点为固定2⁻²⁵⁶网格，每次四则运算向外舍入；exp有固定range reduction和48阶Taylor余项，矩阵中点消元为精确Fraction。运算/CPU/位数/定义域预算超限会保留partial checks并返回incomplete，不降精度或选新seed。

实现直接严格夹住**保存的source FD−参考Jacobian**，同时夹住**参考端点FD−Jacobian**，分别报告源端点偏差与参考截断量。文稿中的三阶导数不等式仍是数学解释；**本实现没有额外执行三阶analytic acceptance gate**。不能把未写入代码的检查计入通过数。

history参考rank8、源history分辨8方向、readout参考rank8、源history→readout复合分辨8方向分别报告。active还需越过负控自身的完整差分误差。无E两臂有Wy前两列精确0、对比导数行重复与源FD行重复见证；E-only的参考state→head仍rank≤4。D+E病态或未通过是允许保留的结果，不添加query、epsilon或γ补救。

梯度/norm/clip/Adam的有限操作数绝对接受预算与严格区间几何门明确分开；没有将这些接受预算称为任意BLAS/libm平台的全局误差定理。已有113项常数/有理数区间实现检查的原始JSON随包，科学实验样本仍为0。

## 只读核验接口

未来由root从原始冻结目录运行 `verify_draft.py`，参数包括 `--root`（提取后的attempt）、`--protocol protocol.json`、`--worker-registration`（root原件）、`--registration`（root外部原件）、`--launch-receipt`（provider外部最终JSON）、`--raw-archive`、`--archive-sha256`、`--tar-root recurrent-history-readout-attempt`、`--output`。核验结果应保存在attempt之外，避免混入原tar成员。

当前仅准备与静态审查，没有运行这个模型worker，也没有运行该verifier读取新的模型archive。最终bundle等待root审阅外层封装后决定提交。
