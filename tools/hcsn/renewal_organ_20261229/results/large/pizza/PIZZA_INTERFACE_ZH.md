# 有序语义解析，开发冻结与外部控制器接点

作者来源、非商业限制和独立测试条件见 PIZZA_PLAN_ZH.md。本包仅含自写程序与聚合统计，不含数据源正文、作者词表、整句键、开发别名、逐例预测或盲区文本。原始数据与词典仅在限定的私有研究目录使用。

## 运行接口

使用小端 Python 3.14.4、NumPy 2.3.5 和 32 个上游 Hepta 依赖。上游来自 [Hepta 指定提交](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675)，源码 Git 标识见 compiler.json。操作数据前用 umask 077 并设置 OPENBLAS_NUM_THREADS=1。CPU 推断无需网络或外部服务。

~~~python
import pizza_machine as base
import pizza_scope as scope
import pizza_hia
lexical = scope.lexicon()
W = scope.weights()
rows = [base.lex(text, lexical) for text in texts]
direct = scope.batch(texts, W, lexical)
batched = scope.streams(rows, lambda addresses: W[addresses])
vm = pizza_hia.Engine(DEPS)
by_packet = pizza_hia.batch(vm, rows, W)
assert direct == batched == by_packet
~~~

scope 主臂 W 为 C 序小端 float32 的 512×16 ±1 矩阵，裸字节 SHA256 为 7953f497457223bcda952192c41dc1cd0b924f0e2df9e2cdbe1417025d1703b1。初态 0。事件值 0–15，地址为 16×state+event。可将 lambda 替换为对一维整数地址批次返回有符号 [B,16] 实分数的函数，或直接替换 W；非有限与零值整行拒绝。全矩阵逐项误差小于 1 足以保持每一步的符号、次状态与输出。该结论只约束固定词汇输入和栈、投影身份均不变的情况。

词汇适配器把大小写折叠并去掉词边标点的前缀匹配到稀疏 4 位权重，最长匹配优先。占位以外，原词原样复制。主臂有 548 条短语权重，包含独立人工词和作者类别目录。事件 0 为未命中，1 至 10 依次为计数、尺寸、主食标志、配料、风格、程度、饮料、容器、体积、否定，11 到 13 是连接与半边线索，14 保留，15 终止。未命中绝不触发外部检索。控制器只见当前状态与事件，词面没有进入地址或附加向量。栈执行器只看语义包和待复制词块。

| 列，最高位在前 | 功能 |
|---|---|
|0–4|下一状态|
|5–7|无效、延后、写入、新建、结束、写入并退栈、新建并退栈|
|8–11|叶节点标签表索引，0 表示只复制|
|12–13|保留或指定主食、饮料子订单|
|14–15|压入否定、复合修饰或二者的标志|

初版 hand 和 catalog 使用较早的包装格式，必须走 pizza_machine 的执行器。新格式从开发错误中修正后走 pizza_scope 或 pizza_hia，不能直接互换。分隔与非语义词先延后，后续指令决定挂在子订单内还是根下。每条最多 160 个源词与一个终止事件，包装深度最多三层，父节点索引允许在成员类型明确后更新。HIA v9 接收原始 16 位包和栈状态，给出先退栈、后退栈、父节点替换、压栈、保持、结束等位。无条件根节点、标记渲染、复制缓冲及父节点位置由 Python 持有。已用官方解释器运行，不声称原生机器码、无限栈或端到端神经学习。

## 开发结果与已知失败

| 臂 | 348 条中的有序整句正确 |
|---|---:|
| 读取开发参考前，手词汇 hand | 90 |
| 读取开发参考前，作者词汇增强 catalog | 144 |
| 开发诊断后，人工词汇 scopehand | 212 |
| 开发诊断后，作者词汇增强 scope | 315 |
| HIA 执行同一 scope | 315 |
| 从开发标注另加别名 updated | 326 |
| 禁止多订单分组 scope_single | 267 |
| 每事件清空 scope_reset | 0 |
| 去包装 nowrap | 127 |
| 排除自身的开发模板复制 retrieval | 57 |

首个手写程序把否定词错误地放进了否定语义节点，作者词汇增强臂的 166 个否定标注都错位。后续根据聚合诊断把标记留在词面，只对被否定片段包裹。另修正冠词、容器与边界。scope 的否定跨度命中 165/166。开发阶段还遇到一次 HIA 渲染器漏闭合叶括号，及新旧对照文件同名引发的防覆盖拒绝。修复后按独立名称从头计算，两次运行的原 hand、catalog 预测身份保持不变。对输出 JSON 计数作稳定排序，避免哈希随字典迭代顺序漂移。

开发源中所有参考都可按词序还原输入。scope 逐句输出与 HIA 以及数值批次接口完全相同，总计 5001 个事件、98 个曾访问的地址。命中不包含未知语义推断、食材适用性验证或下单操作。本程序处理封闭领域的树标注，可能推错否定、多个物件、特殊表达和省略，动作端不得视其为授权。

## 复核

复现时只取本地研究所需源。下载器默认跳过测试文件。DEPS 指向上游固定源码根目录。包内不含私有预测，需在全新的私有工作副本中复制下面三组脚本和固定清单，保留初始预案，先不要复制聚合结果。开发脚本以独占新建模式写私有预测，再用以下程序生成并与发布的聚合结果对比。

~~~sh
/usr/bin/python3 -I -B pizza_fetch.py
/usr/bin/python3 -I -B pizza_dev.py
/usr/bin/python3 -I -B pizza_score.py
/usr/bin/python3 -I -B pizza_trial.py develop "$DEPS"
~~~

后一轮可以加 --check 复算开发阶段。正式评估在确认方案和代码身份后，使用 pizza_fetch.py --test，再运行 pizza_trial.py predict "$DEPS"。预测阶段只投影可见输入。下一进程核实已记录的输出摘要后再运行 pizza_trial.py score "$SEAL_SHA256"。禁止发布 corpus 或 private 目录。