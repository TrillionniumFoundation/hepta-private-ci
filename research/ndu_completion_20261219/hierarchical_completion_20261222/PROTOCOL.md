# 分层完成核：固定有限资格协议

状态：SOURCE ONLY。根代理逐字审阅、正式冻结并发布后，才允许一次执行；本目录不调用 Torch、随机数、数据、生成器、原基数核或任何优化器。

## 固定范围与两条路线

32配置：30个总基数配置与2个互不相交2+2分组配置，见 THEORY H7；全部概率和导数为 Fraction。
参照路线直接枚举联合支持，用双数对 Bernoulli 与 softmax logits 求导；每个条件归一化 Z 都由联合 mask 求和，分组情况也不使用乘积捷径。
候选路线对各组卷积 Bernoulli 个数分布，以排除第 i 位的边界概率求 log Z 导数，然后形成后验混合分数、完整后验返回梯度。
两路线共享固定事件定义、参数配置与明确 U/c；不声称完全不同生成模型。无基于结果的阈值或配置修改。

## 预声明计数

32配置、360边际mask、806 joint原子、3060边际score坐标、1448二阶矩元素；4个独立反例；总6494命名检查。
检查分组：normalization32；joint_mass_and_score806；marginal_mass360；marginal_score_coordinate3060；conditional_return_and_direct360；conditional_full_gradient360；global_complete_gradient32；second_moment_element1448；nonnegative_trace32；四个counter各1。
二阶矩参照从双数 joint 概率导数构造；候选条件梯度经完整 posterior direct 项构造；逐元素比较矩阵差与成对外积。非负trace只作附加有限核验，不把它当PSD的独立充分判据；PSD来自成对外积证明。
四个反例原样保留：门logit漏费梯度、单独l1漏费梯度、最后一步混合配额未完成、耦合约束错误乘积Z。计数之外的源／解释器／支持集合门必须同样成功。

## 执行与冻结

执行入口固定 check_hierarchical.py，以固定解释器的 -I -S -B 启动；禁止 -O。唯一参数为新create-only --output、已发布40位 --publication、实际 --freeze-sha256。
SOURCE_FREEZE.json 固定 schema hepta.hierarchical-completion.freeze.v1，files为本理论/checker/协议3件的字节数与SHA256，plan取AST字面值，python为实际sys.version与最终解释器普通文件identity。
源码目录严格只有这3件和freeze，均为普通非链接文件；输出必须在源码目录之外。publication参数记录身份，不单独证明Git发布，真实Git回读由根外层收据提供。
科学内层只输出 RESULT 和返回码，不能观察自己的进程终态；后继外层须保存真实Popen.wait、完整stdout/stderr、超时与异常。拟科学wait60s，失败保留不放宽或自动补跑；具体outer另审。

## 输出与范围

成功输出：cases.jsonl（32行，含360mask和806atom全部精确值与32组矩阵）、NEGATIVE_EXAMPLES.json（4项）、RESULT.json、MANIFEST.json（绑定前3件）。
首次失败保留已完成case前缀、FAILED.json、RESULT及可得到的manifest；源码/解释器身份在计算前后核验。不会调用旧成功资格来制造新结果。
所有Fraction写为精确字符串，负值、不完整概率和错误梯度均不得过滤。当前没有真实模型、四模态、全局PDE或降实际训练成本的结论；也不改变已冻结LHS有限格点合同。
