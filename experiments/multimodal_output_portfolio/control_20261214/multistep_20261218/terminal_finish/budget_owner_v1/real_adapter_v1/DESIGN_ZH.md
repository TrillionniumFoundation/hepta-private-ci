# 真实decoder入口接线草稿

owner接口源已由root发布为8806759cff956b29004f8f76fea5afb338e25a45，并于2026-12-18 11:19:11 UTC实际完成12/12无Torch情景。该结果支持其同进程会计合约，没有测量真实decoder。本目录准备独立的最小真实模型适配；原TerminalAction、PrefixCursor、equal-NFE 63c8b试验及owner.py均不修改。新模型执行必须在单独冻结和root授权之后。

## 接线与真实入口

`DecoderGate`保存原绑定的model.forward，只在运行期间用一个计数转接函数调用它，参数、返回张量、数值操作、CFG两分支顺序及模型权重不改变。gate的前置hook排在原meter之前：没有active owner、线程不符、allowance不足或账本不一致时，在原meter/network入口之前拒绝。原LinearMeter仍独立记录真实decoder入口、分支输入、Linear层和MAC；原forward成功返回后由独立post-hook累计completed。

进入原forward前，转接函数要求原meter恰好多记录一个入口，然后调用owner的attempt.call(original_forward, ...)。这使正常已登记路径中的owner entered/completed与独立meter分开计数。每个CFG分支各收费一次，整个CFG场不是一次费用。完成时必须核对两套入口和完成数完全相同。finally始终保存两套原始计数；若前置hook、取消或异常导致其不一致，保留差异并失败，不归一化、不退款或重放。

这不是对任意PyTorch hook组合或异步取消的原子执行保证。这里固定原CPU模型、原meter和已审hook顺序；资源guard在原meter之前。后续多线程、多进程、其他hook、CUDA或真实模型失败点需要自己的验证。owner依然只约束经此gate登记的可信调用流程，直接绕过原始方法不在资源沙箱保证内。

`OwnedTerminal`不分配新预算。它只接收已有checkpoint，并以真实cursor重新校验完整state identity：张量bytes、步数、物理clock、cursor的总预算及完整模型/context/noise/master-grid binding共同hash。这样相同张量bytes出现在不同物理时刻时也不能互换旧状态。绑定错误或同path旧revision会在模型调用前拒绝。

原TerminalAction负责已有的终端几何、prefix不变、实际call数和输出复制。适配器再校验原历史终点bytes，并把commit留到所有验证完成；只有上下文无异常退出，owner才terminal closed。原prefix保留，而owner的closed状态记录终点hash。单独恢复的另一个cursor、新TerminalAction包装器、旧checkpoint或重复注册相同path都不能刷新已消费的预算。

关闭gate时撤销自己的hook，并恢复model原先是否拥有instance forward属性的状态；随后核对75份模型参数hash、生成RNG及旧资产/source字节。没有调用训练、encoder、CLIP或全媒体渲染器。

## 仅三个固定情景

只选择原排序的第一个cohort：seed1011101、mean posterior、matched context、原八图整批。读取已存context/noise与已验真的prefix7/prefix25，不新采样、不重算prefix。固定情景为：

1. prefix7的14次已付前缀工作，加2次真实终端CFG调用，cap=16，成功closed。
2. 相同prefix7、明确分配的另一条路径，再付2次真实终端CFG调用；原输出bytes通过后注入已注册的验证异常。owner须failed、entered=completed=16、new=2；真实返回输出和完整费用照样保存。它不模拟网络内部异常，也不声称验证了所有失败点。
3. prefix25的50次历史前缀工作，cap=50、reserve=0、0新增调用的identity终端，成功closed。

每个情景在执行前构造两个分别恢复的cursor/包装器并附着同一owner；执行后测试第二包装器调用、再次恢复checkpoint和重新注册同path三种拒绝。另有一次reserve不足的零调用拒绝，共10个拒绝。每个拒绝须让原meter entered/completed/MAC都不变。真实source仍完整保留所有对照及失败。

全轮新增4 batch NFE、32 sample NFE、2,195,718,144 Linear MAC、144层调用；不是82次新增工作。各路径的14/14/50继承成本是显式的部署路径账面前缀，不得把同一个已存prefix文件重复读取当作新的物理执行。历史Natural36/prefix/FINISH采集记录仍单列，不能与本次新增4次相混。

只要求原场输入trace与原prefix一致、终点bytes与已保存FINISH一致、费用和所有者状态机正确。不重新评分、不选择质量更好方法、不宣称内容泛化或NDU最优组合。两个prefix7输出本来就应相同，不能当作两个独立内容样本。

## 准入、输出和后续边界

复用已发布并实际准入的equal-NFE commit `63c8b045b4478c9899cd1198a450214af02670c4` 的admission.prepare，仅加载其context/noise及同一75个decoder tensor；不调用FixedIntegrator，不读取新equal-NFE数值结果，不重新跑原试验。最终PROTOCOL Gitblob为`8202689a0e242e1503a00399369aca77b9e52fa9`，SHA256为`18500275edb7958ae738df4874fad7d008f6024800cf9df88362f5407fe2a78c`；DESIGN固定为`88629decc1ae3366ee0829b7299315807f4d55fd`。新runner先核对整个固定source集合，再把同一equal-sources路径交给prepare；prepare首行从该路径读取PROTOCOL，随后ctx.protocol及完整旧资产、prefix、FINISH、precision、Python3.12.3和包版本验证均使用这一最终版本。旧草稿曾绑定仅有Colab evidence字段名不同的5ca60d版本，保留其不可变review对象57fc3f8；尚未执行真实模型，校准发生在正式科学冻结之前。owner纯Python源保持d996e591，但这次真实运行会在原MUNI的3.12.3环境中重新检验接线。

接口为run_adapter.py --asset-root OLD_ASSET --prefix-root OLD_PREFIX --finish-root OLD_FINISH --equal-sources FROZEN_EQUAL_SOURCES --owner-source FROZEN_OWNER_FILE --output NEW_OUTPUT。新输出不得位于任何旧资产/source目录之下。owner-source由原冻结blob单独只读装载，不复制改写另一套owner实现。

优先正常HeptaRuntime Colab/Kaggle可用资源，但只有同一已绑定CPU参考环境和资产才准入。现有原CPU venv是允许的精确环境；CUDA不被本协议默许。源墙时240秒、外层300秒、内存4GiB、CPU线程/interop均1。使用一个明确的外部幂等身份；未知作业先对账，不另开命名空间自动重放。

保存三条owner receipt、原TerminalAction receipt、每条gate route的两套计数、独立真实trace/MAC、MODEL_BINDING、全部已产生输出（包括注册验证失败的输出）、partial/fatal、outer起止/stdout/stderr与源前后hash。检查失败必须保留差异。本目录目前只有静态源码/协议准备；不能把接线意图写成已通过真实执行，更不能替代未来持续控制器的状态/预算接入。
