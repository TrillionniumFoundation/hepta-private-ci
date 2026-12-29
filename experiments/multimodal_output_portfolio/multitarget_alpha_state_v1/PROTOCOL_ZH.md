# 固定的新资格协议：15 cases / 17 AFW / 0 模型

状态 SOURCE_ONLY。仅允许未来新 intent 的一次 alpha_qualify.main；不调用原 80、one-hot、H5 或 multi-target 旧资格入口。没有候选导入、数值试算、参数挑选或结果驱动的阈值调整。

## 输入与菜单

所有输入为 alpha_config.py 中的公开确定常量。主 profile：L=(1.5,1.5,1.5,1.5)，alpha=(1/4,5/16,3/8,7/32)，z=(1/8,1/4,3/8,3/16)，d=(1/8,3/16,1/4,5/16)，law 整数权重 (1,2,3,4,4,3,2,1)。完整两组 4x4 目标、内部固定 q、时钟/风险系数全部源码预定。与旧四 profile 资格不是同一菜单。

1. 八个固定 q 偏导：z 的四维、alpha 的四维。各用独立 reference 的四个 +/-h、+/-h/2 值，h=2^-12。中心差分 D_h、D_(h/2)，固定外推 (4 D_(h/2)-D_h)/3。接受误差 <=5e-7+5e-7*abs(analytic)。保全部单值、粗细差分和带符号误差。
2. 四个 alpha 的重优化偏导：共同一个 base AFW，加每维四个固定 +/-h、+/-h/2 的 AFW，h=2^-9。每次必须原完整 20D gate 接纳，全部实际 q、Gamma、原 solve trace/counters 保存。用原独立 reference 在这些 q 上重算值，再固定 2 D_(h/2)-D_h 外推；接受误差 <=3e-4+5e-4*abs(analytic)。此项是 F64 观察诊断，不假定活动集稳定或保证外推阶数，也不是严格 envelope 误差证书。
3. 一个端点 case：第一维 L=1、z=0、x=1，所有 late 0；第二维状态 0。正确两维 alpha 偏导为 0，第一维漏分母消融严格为负。独立 reference 再取第一维 alpha +/-2^-12 固定 q 的两值验证零偏导。端点不改变固定预算定义。
4. 一个错误输入组，六个明确拒绝：不同 Profile、原子改动、原 root residual 超门、late slope=0、状态错绑、完整 gx 与原 z 梯度不一致。只改私有副本；不改原候选。root residual 失败必须发生在任何新 normalization/曲线偏导之前。
5. 一个种子/只读报告组：cotangent=0,-3/4,2；检查 z、alpha 和命名错误诊断的线性缩放，新增 root/full/solve/F/B 计数均为 0；修改返回报告的嵌套内容不改变原 solve 或既有报告。

总计 15 cases。成功路径精确 17 AFW、2 direct-full、53 独立 full-value、19 次 629 顶点 support、28 augmentation 尝试（22 返回、6 预期拒绝）。0 SLSQP，0 encoder/model/decoder/训练。没有重跑旧菜单。17 AFW 每次保持原 256 outer / 40 line steps / 1e-8 full-Gamma 门，IterationLimit 永远保留为失败，不提高上限。

所有 19 个候选保存点的完整20维梯度与独立参考对照，绝对容差 5e-10；值 3e-11；完整 support-gap 对照 5e-10。独立 reference 原字继承修复后的宽括区 Brent / pairwise variance / NumPy 曲线；本新参考不实现 alpha 解析式，不以复制候选 alpha 公式作唯一 oracle。

## 输出和失败

固定成功 allowlist 共 37 JSON：INTENT、PROFILES、SETUP、ORACLE_LOG、RESULT，17 SOLVE_00..16，15 CASE_00..14。每次 solve 返回后先完整保存原记录，再做 augmentation；不因比较失败删除结果。比较不通过可继续固定菜单，任何数值异常或 IO 异常停止其科学后继并留完整前缀。预期六拒绝不登记为科学首错。

重用原已审 Evidence 的 create-only、短写循环、fsync、close、请求字节/实际写入分账及 primary/cleanup 保留实现。SOURCE_FREEZE 在开始与结束按全字节+物理身份核；正常 runner 从 source/alpha_qualify.py 的 main 开始记 480 秒，模块前导入不在该计时内，须由未来外层总帽监督。外层建议沿已资格 ROG Python3.14.4、NumPy2.3.5、SciPy1.16.3，一 fresh child，-I -B，总 H600 / CPU100 / 2GiB；本包没有授权或派发请求。

源代码 freeze 15 件；11 件继承原源（包括旧 qualify 文件仅供完整依赖身份，不调用它），新增 binding、VJP、config、qualify 四件。所有阈值和菜单执行前固定。最终 passed 只在全部 cases/调用数/输出 inventory/源身份均符合且无 first_error/cleanup 时为 true。源码及数学条件通过审阅不等于实际资格通过。
