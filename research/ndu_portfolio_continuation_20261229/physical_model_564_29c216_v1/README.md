# Four-coordinate physical primitives v1

这是 c76f2cf94c78097c98bd444b81e77aac9eee6761 固定合成图的独立源码实现；最终数学域依据115b006ff244a1fc960443049a5fc3444a7d87e8。全部实际槽为null。

## 内容

- source/physical_model.py：一个新活跃模块；严格Fraction参数、完整两请求历史树、三基primitive总JVP、显式有理JSON编码。
- FIXED_INPUTS.json：原固定模型、两请求、费用与时钟、Q4策略、13个theta、未执行的原补充输入。
- GRAPH_CONTRACT.md：完整字段、顺序、own可达与完整合法图、总JVP与local VJP的区别。
- PRIMITIVE_JVP_AND_SIZE_PROOF_ZH.md：结构、导数、bit与单graph逻辑保存上界。
- INTERFACE.json / FUTURE_INTEGRATION_PLAN.json：机器可读范围、交接与未执行状态。
- provenance：完整根契约、原与最终证明、单段文字纠正、原Git响应。

## 已做与未做

作者只做全文静读、字节/JSON/AST/ZIP元数据核验。没有import新模块，没有调用图构造/编码函数，没有任何G+值、反向、模型、native、H或训练执行。数学peer属于根证明；本模块是同一审阅者新写代码，仍需另一reviewer源码核验。

逻辑完整图为564节点、814动作、104Flow、146Reset、416atoms；Q4 own策略28可达节点另列，不删去其余完整图。所有计数当前是证明/源码门，不是实际测量。主目标root是固定mu期望，Flow使用gamma乘G+，Reset不折扣；不混用初始G+或其他旧profile。

调用接口为build_graph(tuple[Fraction,3])。后续ndu_theory实现own/optimal、moment-JVP与scalar-NDU reverse时，使用已保存总theta方向，不能再次沿physical parent重复传播。此包没有owner、installer或可派发normal，不能作为实际调度授权。

通用64-bit theta入口单JSON帽32MiB。13个登记theta的纸面JSON界每件<16MiB，完整保全预留208MiB；下游结果、负例、源码/生命周期与内存另算。不能借用旧小profile的总artifact帽。

这是有界合成参考模型，不是自然媒体输入、已实现全模态模型、共享actor训练、浮点或HIA资格。所有future准入由根独立决定。
