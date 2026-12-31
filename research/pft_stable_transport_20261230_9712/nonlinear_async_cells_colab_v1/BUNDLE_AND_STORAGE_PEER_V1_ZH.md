# 异步 bundle 与物理存储说明：最终独立静态审阅 V1

## 精确来源与结论

本件完成原文及修订差异的只读核对。接受下列指定版本进入根代理的执行前冻结；已报告的具体静态阻断项均已闭合。此意见不是运行结果，不代替后续正常Colab plan/execute/collect与终态证据。

| 文件 | bytes | SHA256 |
| --- | ---: | --- |
| bounded_bundle.py.in | 12870 | 7c951d6574c4d884b527594cd6df41fa59d95f770d102b4d0a9dc7e641fa1251 |
| experiment.py | 11990 | 537c6773addd22a86a47aa5417dc64524d4d2c715d34b71e7f8a40fb5370b378 |
| TRANSACTION_AND_STORAGE_THEORY_V1_ZH.md | 4102 | 210f50fc1058574822f5625679a76986fcb8f7adf4a768f513d3cb9416d768b9 |

继承的async_cells.py为202afd7d84c0281740ae8611a4d0e7d43e072664c5fbc2153324120fbf3a8603；cleanup原件为68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2；quadratic_chart.py保持46a6128a77051888f0ba1b96f644d61439552168bc8640c0f3944480bd9b389c。此前数学/进度补丁审阅和原始快照分别保留，没有改写旧结果。

## 运行封装修复闭合

总工件读取现在对每轮实际返回字节在finally扣额度，包含失败和cap+1探测字节；传入cap≤remaining−1，remaining为0不再open。故该stage累计返回字节不超过4MiB。receipt写入再检查已读工件加自身长度。它是程序已观察字节的预算，不是OS物理I/O测量。

cleanup代码从已经通过archive/manifest身份核验的原字节，在fresh helper_scope内compile/exec取得函数，不依赖父解释器sys.modules里的同名模块。字节来源与实际调用对象的连接已闭合。

experiment的BASE/sys.path位于相邻模块import之前，支持子进程-I。环境信息改用os.uname的一次直接调用、三个字段及sys.platform/sys.version，不再调用可能启动uname辅助进程的platform.platform。

science_completed新增not wall_budget_exhausted门；cleanup收到晚到的exit0不能再把越wall预算执行记为通过。原wait4 helper的有界kill/reap与未知终态CPU/RSS为null接线正确；完整stdout receipt fallback、独占输出和不自动重试保持。

来源ZIP有flat roster、成员数/单文件/解压总量及精确SHA约束，source前后核验保留。三条数值轨迹、八组检查、十六次预期拒绝的设计没有增加。普通异常caller-owned进度记录不增加完成数；强杀或失联不保证内存进度落盘。

## 数学与部署边界复核

R两列分别为(1,0,1/8)、(0,1,1/8)，共享第三个物理参数。因此逻辑坐标所有权不能称物理权重分片互不相交。

若两个读取时刻均不早于Km，逐坐标误差≤Em，混合向量仍在无穷范数积盒，完整物化Rv的残差≤(1+q)Em。修订已明确水位必须带主定理全局事件/状态索引或可验证epoch映射，不可直接用各Cell本地更新计数。

参考根物化为(1/16,−1/16400,8/1025)；第三参数误用旧0时误差恰为(−16/1050625,−1/16400)。完整物化与推理版本绑定不可由消息去重或坐标收敛代替。

在v∈K、rho=1/4时，|theta1|≤1/4、|theta3|≤1/16。展开F(theta+e)给出
D1=eta1+eta3/32+eta3²/4，
D2=eta2+eta3/32+eta1/128+eta1*eta3/8。
这两个逐输出存储扰动界正确，不要求误差独立或无偏；若实际前向另有计算误差，仍需另加相应界。它们不能外推为任意非零父模型或F32部署已经达到1e−18。

## 执行状态与审阅限度

本件没有执行模板、实验、测试、云任务、NPZ读取或模型前向。只读来源、计算文件摘要和保存文档不等于零计算。已有未知任务不因此重试或改变状态。

最终填入archive后的bundle、source archive、freeze和协议仍需根代理分别绑定精确身份；模板SHA不能冒充渲染后脚本SHA。本件未审查尚未提供的builder执行结果或云provider状态，也不预写实验通过。该研究范围仍是一个实验进程中的两个逻辑cell和固定合成多项式，不是物理网络、多运营商训练或任意LLM权重识别。
