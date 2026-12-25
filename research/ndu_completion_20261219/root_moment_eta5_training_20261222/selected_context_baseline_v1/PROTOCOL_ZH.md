# Context-baseline CV：有限资格与交付合同

## 1. 固定范围

这是新的 source-only 包。原 selected fit、原 public-shape 八资格及所有失败/结果不变。本包没有训练输入、checkpoint、USPS、原1078数据或外部候选选择；全部 Torch 输入为文件内固定合成数组。
生产只加 selected_context_baseline.py；原已修形状预算的 selected_leaf.py 和 model.py 原字节复用。没有改完整树默认路径。新有限入口复用原 shape runner 的十四文件物理运行库门、失败收尾和两个输出原件。
十个精确测试名字及全部手算预期在 CASES_AND_BUDGET.json；ENTRY_DELTA.patch 是父 runner 到新 runner 的4 hunks、+49/−35，已由纯JS正反逐字重构。尚未 import、AST、执行测试、模型、AD 或 H。

## 2. 唯一新增估计器

每个 context 的单一冻结 b 在所有五条路线共用，估计器为 raw_moment+b*(1−estimated_total_mass)。proposal 与 b 停梯度，mass/reward 保持原图。b 只接受原CPU float64有限( B, )、无grad且0≤b≤2。
原 selected API 每次恰调用一次；不先 full tree 再抽叶，不增加 linear 或 exp。原公共完整 shape/type/逐次线性预算门照常执行。baseline不合格在原 API 启动前拒绝，static/greedy/不足MAC继续由原API拒绝。
随机估计允许负数，因此只有有限门，没有非负loss门、log或CE派生。b全零分支返回原moment/loss对象。固定对照核值及18组梯度；b=M0不保证方差改善，两个反例保留。

## 3. 事前固定案例与观察

C01原估计器逐位对照；C02原完整320叶proposal加权值/18梯度；C03带符号loss和预算失败；C04两个精确反例；C05六种baseline拒绝；C06 n=1/重复n=2归约；C07固定4context与1+3加权；C08原三拒绝；C09无fulltree/隐式RNG与默认不变；C10固定16组完整梯度方差观察。
C02完整树/加权校验是在测试中明确付费的参考，不能作为生产抽样步骤。C06重复词不声称独立。C10固定seed1511103，不按结果重抽；其样本方差比值无有利排序门。实际两种方差均完整保存；raw方差为0或比值非有限时ratio为null，不补零。
预期33 wrapper调用=24完成+9指定拒绝，另原core1完成；内部reducer1与scalar1单元；4完整参考、40反向、0optimizer。内部scalar单元另外有1进入后异常、1预算前拒绝，不能把它们记为wrapper拒绝。
输出完整WORK/REJECTIONS/REFERENCES/REVERSE/OBSERVATIONS，包括错误时的partial。生产所有新scalar操作和C10统计算术均先登记attempted，返回后登记returned。原参考每次在调用前登记整次MAC上界及returned=false；若失败，不声称取得逐算子的真实前缀。
这些整数是源审预计账；通过条件必须是实际十方法、无failure/error/skip/expectedFailure/unexpectedSuccess，并且实际完整账逐字段相等。

## 4. 有限资源

| 项 | 上限或成功路径精确数 |
|---|---:|
| 原物理Python / CPU线程 | 固定venv / 2线程、1interop |
| H / work / final及stdout后门 | 180 / 150 / 170秒 |
| H内存 / CPU | 2147483648B / 200% |
| 前向linear MAC总计 | 5745088 |
| moment exp / reverse / update | 1110 / 40 / 0 |
| wrapper scalar attempted/returned | 2092 / 2092 |
| internal scalar attempted/returned | 30 / 29 |
| C10统计scalar attempted/returned | 1852288 / 1852288 |
| C10保存梯度元素 | 463072；3704576B payload |
| 物化文件 | 9 payload + SOURCE_FREEZE |
| 命名source首末完整读取 | 20次、177050B正常返回 |
| source单件cap | 65536B |
| 14critical首末 | 28文件读取、1002 read、998606496B返回 |
| runtime预约 | 998606552B；保留原2GiB/8192read/1024open帽 |
| 输出 | RESULT≤4194304B、固定MANIFEST≤512B，共2件 |

source最大请求241425B（首个freeze请求65537B，其余按pin+1）；正常及可达错误路径的有界返回均不超过177070B。文件正文/冻结身份必须完整核对，额外源码成员拒绝。
有限Fraction反例只操作固定两叶有理数，结果分子/分母均不足128bit、算术数小于100；不是生产Fraction框架或原超大LP问题。Torch比较、拷贝、RNG、Python bookkeeping、运行库导入及backward内部工作不伪称属于上述linear/scalar计数，受固定有限源码与时间/内存帽约束。
SIGALRM在Python获得控制时打断；不返回的native调用仍受H180。既有收尾先锁first_error，保存源/runtime末核及cleanup；任何最终或stdout后错误都要求真实H失败，即使RESULT早已写出。
结果≤4MiB才exclusive写/flush/fsync/全文回读，MANIFEST由实际RESULT SHA构造。任何超限不截断成成功。Root保留完整stdout/stderr及全部失败。

## 5. 来源、物化与后继

MATERIALIZATION_MAP.json指定全10目的文件与完整blob/bytes/SHA；Root唯一create-only物化、发表ref和派发。新源目录不得复制支持文档进去；运行时只接受冻结9文件加freeze。
bootstrap/recovered_runtime/RUNTIME/EPOCH_BINDINGS保留原全部字节。门仅重新核14critical，不冒称重新资格完整703或安装树。source加载按 model→selected_leaf→selected_context_baseline→test 顺序，实际路径必须等于新冻结根。
REQUEST.proposed.json是类型正确的180秒模板，actual_H=null；没有启动任何进程。执行需要Root完整源码/身份审核和唯一实际请求，旧资格结果不代替本包实际十测试。

未来CV训练候选按原1103、600×64、同批流和同初末完整评分建立独立新请求。仅从本次初始评分已产生的M数组冻结b0，完整ID对齐；不会读取外部失败点来挑baseline。n=1和n=2是两个预先固定比较方案，预算各列，不将n=2的两次样本偷算成n=1。当前只交资格和公式，不预填训练结果。
