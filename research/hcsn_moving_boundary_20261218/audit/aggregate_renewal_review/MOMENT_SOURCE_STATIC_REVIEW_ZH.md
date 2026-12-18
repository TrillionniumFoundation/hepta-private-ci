# 停止时刻矩风险：独立源码与运行器静态审阅

## 身份与结论

审阅源提交为 `4e10f259625b7057a77b98a3e1f258b7098cece8`；实际读回 manifest SHA 为
`f57d21029cde647f27437e1a919721879a9d0759529afe788509ccffdb96f014`。
15个声明文件逐项匹配，Python 源均通过标准库 AST 解析，机器身份见
`MOMENT_SOURCE_STATIC_IDENTITY.json`。

未发现阻止首次固定资格运行的问题。本审阅没有导入模型或执行科学计算；这句话
不表示数值面板已经通过，也不转移旧 q>0 资格。

## 算子语义与完整梯度

NumPy/Torch 均保留历史 F_flux、末段局部解析存活 S、全局时间矩奖励及原内部节点
尾界，没有用1−S替换命中通量。A/C 的边界、漂移、扩散梯度全部留在 Torch 图中。
第一入口密度、后续正入口传播、hybrid 首段入口导数及 contact curvature 的因子
与独立推导一致。signed entry jump 已明确为投影前 A 减去投影后质量。

局部 hybrid 保留 flat 解析项并另算负修正，实际 alpha/kappa 门、正有限 Mflat/M、
局部和全程矩上界均有对应检查。支持域失败会拒绝，未靠裁剪更改输出。
NumPy 路径/时间为自有复制，段缓存数组只读、段表为 tuple。

Torch 先选择 active 行再计算未来归一化，随后 scatter 回批次；stopped 价值梯度
连接为零，未计算 A/C 使用 evaluated=False 哨兵。NumPy 构造时已算归一化，stopped
结果如实标记 True；接口测试没有把真实 A/C 与未计算零哨兵混为一谈。

## 已修复的配置一致性缺口

首稿只检查 grid dtype/device，可能让可训练时间或异配置 checkpoint 混用新旧
缓存。最终代码每次使用都检查所有固定 buffers 的 CPU、FP64、no-grad 和权威
profile 数组一致性，并以 extra_state 绑定 q、时间、节点及全部接受阈值。

已实际读回 prefix-aware _load_from_state_dict：直接调用和 parent 递归加载都在
该 child 的任何 buffer 复制之前检查 metadata 及全部 incoming buffers。同配置
可加载，异 q 或损坏缓存拒绝。接口面板包含这些路径及拒绝后 child buffers 不变。
这不是整个 parent 的事务原子性保证；此前已被 parent 更新的其他模块不在此承诺内。

## 独立 reference

reference.py SHA 为 `13203a659e180d3b2d4c0af4d59f0b8f7e2565755cd5085018fb197741c2f114`。
它只导入 mpmath，未调用待测核、hybrid 或 NumPy/Torch。F/G 的反射与指数因子、
B=−G_x(0+)、q0 的 M/erf 入口式以及 x 导数均已逐式核对。
q>0 用任意精度差分商恢复矩，q=0 用独立显式公式；A/C 在 x 导数中保持固定。

运行器确在160位上下文先比较100/140位字符串，再将参考值转换到FP64；没有用
先转 double 后相等来冒充高精度一致性。输入解释为各输入的十进制字符串，已保存。

## 运行器与证据

静态计数为212阶段：36单段参考、80个2×2前向、20精化、5跨q、20梯度、40接触，
以及单位/phi/控制/接口/拒绝/覆盖阶段。20梯度组为272个坐标模板、1360项分量。
接触保留原始比值、不同 r0/x 预测及校正诊断；空间/时间前向精化与仅coarse/fine
梯度精化分开。6个单测也仅是将执行的面板内容，静态解析不等于它们已通过。

输出目录在科学 import 前原子预留，已有路径拒绝覆盖；完成阶段独立写文件，partial
保留各阶段文件哈希，最终 summary 保留全部阶段。阶段错误记录异常及 traceback，
最终源读取错误也进入失败记录；不足212阶段、任何失败或源变化均不能成功退出。
receipt 绑定 summary、console 与 partial 的哈希，elapsed 明确仅作描述。

完成阶段的记录是完整的；若某阶段内部提前异常，保留的是该阶段错误与 traceback，
不保证此前尚未返回的每个内部中间量都已写出。报告不能从该错误补造未保存数据。
固定数值域、有限 sweep 和首次资格面板均不证明全半轴精确 C1、全局误差界、
随机内生边界、全网络训练或速度优势。
