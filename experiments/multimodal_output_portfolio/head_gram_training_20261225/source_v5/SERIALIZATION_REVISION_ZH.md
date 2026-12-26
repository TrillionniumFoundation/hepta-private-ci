# GT-SERIAL-1：精确报告边界，保留 v2 真实失败

v2 commit863353a 的10项日志资格已真实通过；随后的 assembly 在完成 static42 个producer列及对应consumer后，于 assembly_returned_before_assert 将 metric_weights 的 Fraction 交给旧物理 Store，真实 TypeError 终止。旧8785591B ZIP及其失败、费用均保留；这不是0计算的准入拒绝，也没有发生训练。PRIOR_V2_FAILURE.json 明确记录根提供的实际前缀与尚未在本次源准备独立回收的其他计数。

## 最小改动

唯一数值接线附近修改是 gt_bridge.request 返回报告副本时调用已经冻结的 qp_store.plain。HeadRequest 的 weights 仍是原 Fraction 元组；原 encoded(bindings) 的digest算法、数值输入、全部42列、consumer完整KKT、真实梯度、接受规则、费用和cap都不改。plain对有理数保存 numerator_hex / denominator_hex，不以float或不透明str替代，零分数也不伪装为整数零。

新增JSON边界已静态逐一追踪：

- gt_study 的 assembly event 与最终 assembly_cases 都由同一已转换报告binding供给，关闭本次真实失败及后续finish中的同型风险。
- gt_bridge 的 ACTUAL_REQUEST / PRODUCER_RETURN / CONSUMER_RETURN 继续走原 qp_store.encoded，精确运算对象不变。
- gt_training 的 trial/iteration只保留固定float step、bool/int/string、普通计数和request_identity；不把proposal.alpha或精确direction未经转换送进物理Store。
- qp_log.result 的最后拒绝来自已序列化字节的JSON副本；计数及关闭错误为普通JSON类型。原11个日志执行模块逐字继承。
- 新准入、失败、资源、manifest均只消费既有JSON或元数据；没有修改86个vendor、checked_io或原物理Store。

## 继承与新资格

INHERITED_IO.json 绑定 v2 实际science FILE_MANIFEST67c75c6e…、旧source/commit及原10项。新准入逐字核对11模块、旧环境和旧io资源投影；明确这是跨版本的已审日志能力继承，不把旧成功伪称当前source MF。旧io表和文件保留作身份核对，新executor不提供io重跑入口。

新的serialization角色固定6项：static2、query4完整嵌套报告；有符号/零/非二进制/大整数精确有理值；unsupported类型拒绝；未经转换的旧Fraction event失败；未经转换的旧Fraction finish部分文件前缀。每项都用原observation_store.Store的实际event/finish（正例亦经Sink），先保存RETURN_BEFORE_ASSERT及实际文件原字，再断言。仅为加载该原Store导入已锁NumPy，不调用模型、矩阵运算、QP、exp/log或旧科学数据。HeadRequest本身不构造、不solve；gt_bridge实际返回语句另作精确AST接线检查，不冒称运行过它。

两个旧失败负例是明确新固定的序列化夹具，原v2完整科学不会重放。6项须实际同源成功和真实host exit0后，才可新版本完整84列assembly；成功后才可固定32更新训练。新assembly会重复其中旧已计算static42，但属于明确新源码资格，历史费用不退款。

所有角色仍create-only、首次失败终止、未知仅观察原作业。assembly/train的CPU、wall、20M Work、位长、迭代、全部原cap逐字不变；新serialization采用原小I/O规格10/12s CPU、512MiB、15s cooperative/18s child/20s outer/60s caller、16MiB原档。本文和全部新源现在均未执行资格或模型。
