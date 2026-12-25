# 有限半马尔可夫前沿资格协议（SOURCE ONLY）

## 固定科学范围

仅标准库 Fraction；不加载模型、输入数据、标签、网络或旧资格结果，不生成随机样本，不训练。不把实例通过写成一般证明或真实四模态/NDU系统通过。
候选四源为 THEORY_ZH.md、frontier.py、check_frontier.py、PROTOCOL.md。源目录正式执行时仅允许这四件与 SOURCE_FREEZE.json 普通文件；任何其它目录/文件或链接拒绝。
本轮根代理审阅、正式冻结、Git发布/字节回读之后，另行授权唯一执行。当前没有运行授权，也尚未创建正式freeze。

## 两个原样目标及费用

mean：Φ=ΣqV；hybrid：Φ=(ΣqV+min V)/2。hybrid是单调、局部、非线性的独立有限profile，不声称是原Hepta参数式，不拿mean结果代替它。
资格资源为一个加性资源坐标和单独物理wall；根已付encoder资源1、wall1，以此公共初态条件化。每次STOP再付资源1、wall1；未完成不取终端槽。
终态η=0，hinge=base_loss+fee×total_paid+total_wall/8，value=quality−fee×total_paid−total_wall/8，M=20。费用完整计一次；本合成核中资源和wall恰完全正相关，不外推一般真实费用模型。
全部概率与数值均精确有理数，无容差、浮点替代或probability floor。

## 预声明数量与独立性

108模型=2 profiles×3 fast概率(1/4,1/2,3/4)×3资源cap(3,4,5)×3deadline(3,4,5)×2费用率(0,1/4)。
每模型6项精确对照+2网格步长(1/2,1/3)各5项检查，共16项；预算查询固定0,1/2,1,2,4,8,12，每个命名检查可包含多个布尔子比较。
cap/deadline九格按min分组为5格min3、3格min4、1格min5，对应每模型1、3、5完整政策；12个其余参数组合故总228政策。
每政策按原原子回放；根fast有两个不可辨隐藏原子共用一个public receipt，slow有一个。九格原子叶数5×1+3×7+1×13=39，乘12得468终端原子记录。
额外12反例，每例2项：均值时长、时间质量相关、隐藏信息、非线性不等于均值、子预算上升、非单调剪枝、共享参数不闭合、聚合重分组、付费规划/STOP、未完成与零时长环、零余量网格、风险/价值拼接。
总120例、1752项命名检查=108×16+12×2。数量不是独立随机样本数。其它入口/身份/总数assert属于结构门，不计入1752。
独立路线：all_policies只枚举完整public policy树，不调用候选frontier/pareto/select/public_groups；replay逐物理原子展开，风险最后从终点hinge求和，价值单独按原子计算mean/hybrid；候选用public groups反向剪枝。二者共享不可变fixture与数据类型，故不能称完全独立的模型规格。
参考前沿用全部(R,V)两两支配，而非候选排序算法；候选见证还必须属于未剪枝完整政策集合，并通过每条账本、风险继承、同策略值的核对。
非单调例有意违反定理前提，预期完整枚举值0、剪枝值−1；测试应确认该差异，不能修成一致。网格零余量例、所有拒绝和负值必须保留。

## 正式freeze草案与运行合同

science SOURCE_FREEZE.json需含schema=hepta.semi-markov-risk-frontier.freeze.v1、files四源{bytes,sha256}、plan等于check_frontier.py的PLAN字面值；计划必须只用AST literal读取，不先import/运行候选。
固定解释器和必要stdlib身份由外层另绑定；科学程序要求-I -S -B、optimize=0，先查closed inventory/四源SHA再按精确文件路径import frontier.py。
publication参数仅是固定40hex身份记录，不替代根代理实际Git内容/blob回读。外层应绑定真正启动的同一checker、源freeze自身及前后字节，不能只核同名另一文件。
执行格式：FIXED_PYTHON -I -S -B check_frontier.py --output FRESH_OUTPUT --publication FIXED_COMMIT。输出独立create-only；不放在源目录内。
可使用根已审轻量外层，预声明60秒science wait与有界清理，保存真实Popen.wait、上游实际tool exit、全stdout/stderr。超时/首失败保留并停止，不改源放宽或自动重跑；该文本不是授权。
成功输出4payload：IDENTITY_BEFORE.json、IDENTITY_AFTER.json、cases.jsonl（120行，全政策/原子/前沿/网格/反例）、RESULT.json；另MANIFEST.json绑定这4项，不含自身。
失败额外FAILED.json、部分cases/实际stderr；若异常早于post-hash，IDENTITY_AFTER为null，必须报告未完成后核而非伪称来源不变。源校验/输出mkdir失败也不算科学通过。
内部passed0仅在全部计划与身份通过时生成；外层真实exit与其日志完整性仍是独立必需门。没有新的云任务或既有成功实验重跑。

