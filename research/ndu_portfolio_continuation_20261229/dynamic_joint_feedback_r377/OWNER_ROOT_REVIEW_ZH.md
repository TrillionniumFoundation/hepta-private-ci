# R377 动态联合反馈 CPU600：根源码审查

## 结论与范围

41 成员完整包装、10 个 owner 模块、bootstrap、builder、协议和静态审查说明已全文审阅。原 17 件科学源与 fddd47805b0468ac3543df4124255d40fadf2242 的完整包逐字相等。一次正常公共 CPU600 实验的源码前件就绪，科学尚未运行，正常生命周期与真实结果另行接合。

## 根实际核验

本地仅对完整保存源做字节与装配检查，exec chunk 6a9ac0，exit0，墙钟0.125333766秒：41个member pin、39个freeze pin、18个runtime member、10模块连接、5个恰好一次替换均相等。70088字节压缩载荷完整有界展开为223853字节原 runtime packet；生成入口150419字节，SHA256 a056ea2f2a7c3b283bdd2201cfa523dac16b27c78a797fabc69c3494288af889。此检查新增AST、候选导入、risk、H逆、模型和provider调用均为0。

子代理纯静态装配的原stdout/stderr、rc0和41件接合保存在STATIC_ASSEMBLY_RECEIPT.original.json；静态成功不继承父科学结果。

## 审查重点

真实动作控制共享latent下四种输出的联合事件、完整next-state和整数预算。选中策略以自身continuation独立评估，STOP置于H外，随机费用在NDU内配对。全量192个状态、256个grid backup及实际0–64个policy backup均须由原行与原RESULT交叉核验。每个backup保存两端风险；原isqrt和risk各为2B，H逆为B。

保存审查独立验证风险KKT和完整名义joint law，但不重算每个H点；H包围依赖此前全文审阅的冻结区间算法。该差别在结果中保留。

## 执行合同

使用public-ml-600s-work1g-art32m-v1（摘要ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc），0私有输入，正常外层600秒。科学child一次，CPU450/480秒、AS512MiB、单CPU，child capture最多500秒、owner合作式575秒。没有增加重试、放宽已有hard limit或接管未知runtime。

完整外部11工件上限26722308字节，小于32MiB；原文件、源、控制、ZIP分片及入口合计上限53084164字节，小于56MiB。全ZIP只在内存组装，磁盘保留原件与7分片；归档完成与科学接受分别判定。完整运行仍需真实exit0、双EOF、正常submit/collect/release和全部原件。

## 保留限制

这是固定有限模型，不能关闭真实encoder充分性、真实decoder联合转移误差、规划成本入目标、跨样本泛化或神经参数全局最优。旧训练speech heldout退化也不能由本实验关闭。同步系统调用或硬杀造成的缺件按失败/未知记录，不推断零工作。
