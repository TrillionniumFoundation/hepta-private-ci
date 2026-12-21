# 全局 NDU 训练/推理接口：静态交付

本包将恢复任务与真正的全局效用训练分开。当前正常半步仍79/96、thetaF=null；本包没有科学请求，不可用占位参数启动。

## 主要决定

1. 现有过程是四输出共同生成、max2 refine、joint=sum/8+min/2、一次终点费用、原Q32；不是单模态互斥选择。
2. 未来三臂从同一正常共同thetaF起步：mean、recursive implicit、资源控制。提出primary=legacy_hamilton16/implicit cubic1/64；全部三律三profile报告，此选择尚未改当前作业。
3. 新目标LP优化各臂效用梯度，不能继续最小化恢复H/S。共享重新计算的48方向、72 VJP、2448收缩；三次同4秒/10000iter LP；固定九候选。
4. 九候选全都warm与cold验证。真实96门和原theta0总半径决定可行性。NDU对mean的比较覆盖mean全家族与共同seed，不只挑较弱mean推荐。
5. 现有DAG adjoint、Torch两输出桥、anchored feedback都有实现，但“全局NDU+当前feedback”bundle仍缺；公共alias的tangent与虚拟mean根必须显式处理。
6. 当前policy rollout可不看target生成全部四输出；部署时显式NDU规划还缺公开信息下的quality/value critic或可验证评价器、MP1数值producer与同模型loader。HIA二点Q16 toy的1/32 cubic不是本研究1/64。

## 文件与状态

* THEORY_ZH.md：数学、真实源映射、三臂定义、离散验收与前沿策略。
* INTERFACE_SPEC.py：297行静态Protocol/dataclass边界；无模型/求解器实现，无run入口，未import/compile/AST/执行。
* COMMON_PLAN.json：有限调用计数和原门；整体资源/共同thetaF/具体H请求未绑定，ready_for_dispatch=false。
* SOURCES.json：原始源码、独立证据与peer来源完整针和阅读范围。
* SCOPE.json：作者实际做了什么、未执行什么。

原半步与整步可另存有限partial archive，旧selected不变。partial前沿不是已可行前沿；出现真正thetaF后才用真实NDU/费用决定可行家族推荐。旧固定catalog的global gap不能移到当前变化媒体/完整theta上。

下一独立工作是从已有真实Q32/public DAG核验伴随链；它不是重复恢复器，不会产生新theta，也不要求把17个质量缺口解释为NDU梯度测试失败。
