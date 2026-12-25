# selected-leaf 形状与线性 MAC 预算最小修订

## 1. 范围与原失败反例

这是独立 source-only 后继。原 selected_leaf.py（f5ae5828…）、原十二测试及其已报告实际结果均保持；新八测试结果为 null。本稿没有执行 import、AST、Torch、AD、测试、训练、H、host 写入或 Git ref 更新。

旧 _model 只核 dtype/device/训练臂，允许同一 JointLowCost 的 encoder.0 被外换为 (262144,128)/(262144) 参数。B=1、五路各一时原计划32768，而第一 linear 为33554432 MAC。新回归只调用原 _model 确认该门接受，不执行旧超额 linear。大形状用零步幅 view：weight 实际 storage1024 B、bias8 B；新门必须在第一算子前拒绝。

## 2. 三处差分及保证

CORE_DELTA.patch 是3 hunks、+25/−3；完整候选258行。原 _linear 开始至末尾的实际五路算术、概率、reward、FEE、importance、梯度图和成功结果结构逐字相等；_plan、采样函数不改。
模型门完整核16项 theta key/shape、alpha(96,3)/beta(3,)、精确 ParameterDict/Parameter 类型、固定三个普通 buffer 和注册集合。
接受的模型精确类型为原 JointLowCost；linear/context/features/reward 必须解析为固定已审操作。外换相同形状合法参数仍允许，额外/缺失键、模块替换和算子方法 shadow 均拒绝。
这明确收紧 v1 对子类的宽接受范围；原 NoFullTree/FailingLinear 十二例属于原 v1，不伪称它们原样覆盖本候选。这里正常对照使用原构造器的真实实例。
每次 _op 在记录 attempted 与调用 operation 前检查实际 MAC 不超过剩余 planned_mac；被预算拒绝的操作不产生 attempted 记录。已进入但抛错的操作保留 attempted、returned=false；公共 selected_moment 的原首错保存不改。
原 schema 的字段和有效输入数值语义不变；新旧来源由完整 SHA/freeze 区分，不靠篡改原输出 schema 宣称执行过。

## 3. 有界性证明与前提

原构造器形状给 encoder 128→32→16、text head16→10、image head16→64、refiner90→32→10/64；context90维加固定6特征成为actor96→3。
因此固定B和各路n的线性MAC恰为 B*(5792+288*n_STOP+3776*n_T+8704*n_TI+5504*n_I+8704*n_IT)。所有整数都在 Python 精确整数域。
先核该总计划≤显式forward_mac_limit，再由逐次预留归纳：已登记 attempted≤计划；任何下一操作不满足剩余量就不能进入原操作。完整返回仍核25事件和attempted=returned=计划。
原模型函数/Torch来源须固定，输入为合同中的普通CPU Tensor，调用期间参数、buffer、proposal/words及模块全局不得并发修改。源码身份不提供任意Python对象沙箱；此计量只计线性MAC，不把softmax/exp/AD/内存或CPU时钟混入。
检查不会证明任意硬件F64正确舍入、全域概率梯度正确性或物理九门；它闭合已指出的公开形状预算漏检。正常值/梯度相等由新增固定点回归检验，尚未执行。

## 4. 八个固定方法与独立预期

| 测试 | 固定手算预期 |
|---|---|
| S01 | 同B=2、同参数/20位整数proposal词，原/新全部strata、moment/loss和18参数梯度逐位相同；各65536线性MAC、10个moment exp |
| S02 | 原 _model 接受巨大逻辑形状；新API在任何forward前以fixed_parameter_shapes_types拒绝 |
| S03 | 独立逐个给16个generator参数多加一维；全部以形状门拒绝且0 forward |
| S04 | 缺1键/额外1键共2例；固定完整键集合拒绝 |
| S05 | alpha(96,4)、beta(1,3)共2例；固定actor形状拒绝 |
| S06 | module/ParameterDict子类/两个普通Tensor伪参数/额外模块/Parameter伪buffer/缺actor/额外actor，共8例指定门拒绝 |
| S07 | 计划8192：真实4096 MAC返回；接着4128 MAC在剩余4096前拒绝；另4096尝试进入后指定抛错，attempted8192/returned4096 |
| S08 | 一个模型子类和4个已用方法shadow，共5例均在forward前拒绝，shadow函数调用数0 |

总新API35调用：1完整返回、34指定拒绝；原API1完整返回；原 _model 单独1调用不进入forward。另直接 _op 单元3调用：1返回、1预留拒绝、1进入后抛错。
登记线性 attempted=139264，returned=135168；其中新API65536、旧API65536、直接单元8192/4096。新/旧moment exp各10；2次有限autograd，无optimizer、随机采样、数据集、checkpoint或完整320叶树调用。
具体失败/未完成通过原 finally 保存实际工作表。手算预期不当作已运行结果；任何新门误拒、漏拒、测试错误/skip、数值不等或计数不符均非零。

## 5. 现有薄入口与固定预算

入口只机械继承旧十二例 runner：改目录/固定模块名/八个名字/工作表聚合。原14critical、source首末、解释器/CPU NumPy/Torch、线程2/interop1、FE_TONEAREST和完整两文件收尾保持。
H180秒/2GiB/CPU200；内部150秒工作、170秒最终与stdout后门不变。SIGALRM只在Python得到控制时生效；不返回的native调用仍由H180限时，不能将协作检查说成硬实时。
新物化仅9 payload+SOURCE_FREEZE，共10件；6件复用原字节。source每件≤65536 B、两遍完整读；RESULT≤4MiB，固定MANIFEST≤512 B，两原件及H完整stdout/stderr由Root核收。
新请求没有实际H/passed值，不调用旧common.runtime、不重新资格703文件、不改变已冻fit/科学源或任何旧结果。Root唯一物化、发布和执行；新独立源审核后才可实际一次运行。
