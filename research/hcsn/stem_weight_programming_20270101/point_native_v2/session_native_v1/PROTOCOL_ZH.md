# 原生坐标进入 Session 的首次集成核验

本协议在 point 原生镜像的首次构建、资格结果以及本集成程序执行前固定。
它不修改 point 的 4,716 点冻结矩阵，也不把该矩阵的通过归给新 Session。

## 被核验变化

Session 增加可选的精确类型 NativePointHead；构造时绑定整个 Model，
observe 仍在数值程序及坐标均成功后一次性发布状态和 Proposal。
默认路径保持原数值实现；选择原生后端后不回退到默认坐标计算。
原生 ProgramCell 复用已有父、子两个镜像，不重新编译。

## 固定案例

1. 严格父模型产生一次提案，原生整数与坐标均被消费，并由 verified 完成。
2. 恢复子模型第一次 no_effect 后产生第二次提案，由 verified 完成。
3. 严格父模型收到 no_effect 后停止，后续观察不再计算坐标。
4. pending 期间的观察不重复提案、不计算坐标。
5. uncertain 导致原 Session 的原有失败结果；不声称该 Session 自身保留未知效果。
6. missing、ambiguous 和超龄观察均不进入坐标核。
7. 反向时钟、同 revision 不同内容在调用程序及坐标前拒绝。
8. 同坐标、不同 Program 的完整模型绑定在 Session 构造、首次程序调用前拒绝。
9. 非 NativePointHead 对象在首次程序调用前拒绝。
10. 第二坐标轴注入 Core 拒绝：保留第一次轴的实际原生调用记录，Session 所有字段不提交。
11. 第一坐标轴注入非零 ABI 高 32 位：拒绝提案，Session 所有字段不提交。

第 10、11 项是明确标记的故障注入，不算原生 kernel 自身实际产生了这些错误。
其余实际原生调用与注入返回分别计数。数值对照使用原有 Model/Session 默认路径，
并比较状态、输出、尝试次数、pending 的完整任务内容和观察前沿；随机 Session ID
分别记录但不作为跨实例行为差异。

## 输入与执行

运行前锁定本集成程序、新 Session、point 两个模块、现有 Model/objects/numeric/
compiler/editor/NativeIntegerCell、两份 canonical Model、两个整数包全部原始文件、
point 的独立受信 admission 和构建包。使用已通过首次资格的同一 point 镜像；
独立核对实际受测源码、build 和 artifact 哈希后才能导入并执行。
新输出目录、独立进程、一次执行，无隐藏重试；保存 stdout、stderr、退出状态、
完整事件轨迹、源和输入前后哈希、失败时已有计数。

本阶段不操作设备，不接入 Workflow，不授予动作权限，不更换模型权重。
结论限于原 Session 的整数规则与几何头均消费 HIA 结果，以及提案发布的事务边界。
