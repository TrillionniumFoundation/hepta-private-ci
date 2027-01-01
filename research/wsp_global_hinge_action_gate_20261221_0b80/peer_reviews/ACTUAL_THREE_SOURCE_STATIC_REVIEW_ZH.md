# 真实177风险动作门：三件实现源码静审

本记录仅审源码，未打开或求值177个实际law/PMF，未导入目标模块、运行分布求值或执行新权重前向。完整读取：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| saved_inputs.py | 10461 | `134cd4a139e52a53b7a23cc5176dd4d7a3861808f92de9d2430402339378ef1a` |
| gate_pipeline.py | 5897 | `98d4d7f6f54aed3ee5e74f54e8e7bd386ff35df7871656d7bd4bb9dde91b87d0` |
| run_actual_once.py | 6432 | `08ed3d7ea29b3cafaf9f9938d5434719ffd4b8ad6218dacd487d73f4425cd640` |

未发现这三件实现的科学阻断项。实际协议尚待最终冻结与身份审阅；以下结论不单独授权执行。

## 输入闭域与原件绑定

reward与PMF两个manifest都拒绝重名、绝对/上跳名字；两个CASE_INDEX各完整177行。PMF结果必须 complete，声明177/76984、仅E6 learned来源、原字符串保持，所有其他law/候选/graph解码与数值新计算为0。两个来源中的reward manifest/index SHA再交叉相等，不能只碰巧有同样case数。

每行按 `development_NNN` 绑定原OWN_SAFE_INPUTS、原PARENT_ACTIONS和刚完成的PAYOFF三件；case_id、ordinal、group、split、states与输出pin再核。动态增加读白名单的对象只来自已固定manifest中这三种角色，不使用其内部保存的旧 world、checkpoint 或 independent 路径。根PMF先全部按既存pin读取，之后的Q128共同η确认还会完整核每PMF的正质量、唯一支付与质量1。因此早先只读导出的lexeme检查不是此处唯一的概率资格。

每个实际文件通过无软链路径检查、O_NOFOLLOW、regular/link-count、完整SHA/长度及打开前后inode/stat稳定性核验。gzip使用zlib单member展开，拒绝尾部额外数据、未消费尾或不完整压缩流；压缩读帽4MiB、展开帽16MiB。整个实际科学阶段禁止外部网络/子进程/不在白名单的读取。这里没有NumPy、Actor、AST unparse等147旧事件的启动依赖，也没有重新打开它的目录或identity。

## canonical law 与支付分布

从已完成reward177原导出源码交叉核过字段结构：终点edges原本为None；继续边是精确归一后的 `[prob,child,fee]`；canonical_parent_Q/advantage与源生成器语义一致。新reader要求六bool mask、STOP与两终点合法、父动作合法、所有字段完整n轴。概率与费用为非负精确Fraction，child严格向前，每合法继续行总质量精确1，非法字段必须None；每action保存优势必须等于Q−V，父Q=V且父优势为0。

反向父分布逐状态核 `−E[X]=canonical_parent_values`；对于可达状态的所有合法动作，core另核其一步父续接分布均值等于canonical Q及advantage。每个世界的新根PMF必须与刚导出的原E6 learned分布逐atom精确相等，不能仅依赖均值碰巧相同。root crosscheck、输入pin和每状态输出都保存，新增177次固定策略分布pass被明确计账，不称0 DP/0新数值。

所有合法继续边（含零概率形式边）传播精确费用区间。费用使用原binary64字对应的Fraction加总，不是Owner逐步浮点charges；根0、strict DAG、最大形式深度6限制清楚。对完全形式不可达状态，保留父动作一个可接受bit，risk_rows=None；这种状态没有求所有其它动作的风险值。因此“完整状态轴”与“全部可达合法动作的精确风险核验”应分开表述，不能说未计算的不可达动作也已有精确B。

## 安全位图与风险价格

共同η由全部177根原PMF统一求证后才输出，代码不按每世界单独优化η。每状态保存精确mean优势、最大hinge优势和达到最大值的费用位置。joint门蕴含κ=0、1/4、1、4四个研究效用门，父动作始终被保留，源对此逐状态断言。κ=0按mean直接判断，不因乘0引入无意义的风险算术。

这是固定父策略/own law的充分风险门，不是全局最优策略、独立law鲁棒保证、实际修改参数的成功结果或生产NDU价格。真正候选仍需实际binary64原AST winner落入位图；本事件不运行该步骤。若费用区间包含不可能历史，门可更保守，不能以拒绝数直接证明小权重表示能力不足。

## 预算与最终冻结待核

源里有180/181 CPU、768MiB AS、220秒alarm、单CPU nice≥15、64MiB写前输出总帽（含锁）、1MiB终末保留及4MiB单件。Arithmetic另有60,000,000显式操作、170 CPU/195 wall子预算，解析16384bit及事前32770bit帽继承已审核心。每case释放大对象后继续；只读文件计数上限1024、open trace上限2048足以涵盖固定轴，且超限拒绝。JSON序列化/压缩之前的临时内存仍由AS硬帽约束，不应把文件写前帽描述成每个中间对象都预分配计数。

最终实际协议需要固定全部来源pin、六项metadata与成功合成RESULT pin、原remote root、实际外层timeout/H请求，以及合成已资格8源和当前科学核心的对应关系。runner对合成结果完整轴/拒绝数进行核验；来源相等的审阅依据仍应放在最终协议中。源末尾预算检查在stdout flush前，时间字段是生成终末输出前快照；实际终态、完整stdout/stderr与外层时间另存，不将快照当成全进程的精确结束时刻。

本审阅未改变任何源码、协议、门或研究参数，也没有碰旧147历史UNKNOWN状态。
