# 启动前成本精度修订

独立初审确认数学目标、7 源及 21 输入、原端点和旧保护区间绑定成立，指出一个真实计数问题：原 helper 用 generator 传给 all，在第一个端点关系为 false 时会短路，虽然两个 margin 都已插值，但没有执行第二个关系比较。

唯一科学源码改动是先用 list comprehension 计算两个关系布尔值，再调用 all。这样每个 allowed-action pair 确实执行两个端点关系比较，与冻结计数一致；所有数值、目标、选择顺序、预算和停止规则不变。

保留原协议、原 helper 字节、全部原资格记录。仅重做固定的 7 个纯合成 helper 案例，全部精确输出与原保存结果逐项相同，并静态核验 eager list 的 AST；无新 fake child、实际输入、Q 线性形式、模型或求解。新资格 CPU 0.00434444 秒，wall 0.00459490 秒。原控制资格和两次 bounded fake worker 没有重跑。

V2 在原协议中仅更新 helper pin，并增加这次补充资格的协议、源码、结果和工具回执 pins。实际科学 execution_v1 尚未建立，待最终独立准入后仅执行一次。
