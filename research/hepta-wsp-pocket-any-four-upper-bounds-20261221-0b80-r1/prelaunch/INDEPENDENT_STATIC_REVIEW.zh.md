# 独立静审记录：任意四行 W1 必要上界

审阅者：`/root/hia_runtime_audit`。本记录不包含新模型、优化器或上界执行。

## 数学与初版完整源码

审阅了初版源码 `88f46c6da68f93031ac53e03c9227c866991e3bcdd2803ffefca5ff1f9e53a3d` 的 analyze、GELU/整数记录和 main。结论是：同一完整 ideal-parent 图使 dp 与支持集无关，top-four 父 W3 范数和全行范数替换成立。支持阈值的 B=0、空段和精确平方比较分支保守，阈值判定应与向上平方根版显示 U 分开保存。72 字节 preactivation 和50 字节 GELU 端点对有限 F32 的理论数量级足够。复用248区间、新47,368点积和36,378,624乘积计数与代码一致。

## 资源审查要求与修正后复核

审阅者指出初版在 finally 入口取消90秒alarm，最后输出序列化未纳入该保护，初版成本快照也未覆盖收尾。已在最终待根审源码 `fab31cef01a650964444958bacb7913cc21cab9c2ac4afd8e6a8de311006d81e` 修正：alarm延续到全部artifact fsync与终末stdout flush之后；增加artifact fsync之后的独立终末CPU/wall/maxRSS/aggregate/hash观察，事件完成须durable exit0；明确90秒受保护Python阶段与120秒外层supervisor不同；合计输出另加25MiB上限。

审阅者再次静读最终main，确认成功路径watchdog覆盖artifact fsync和terminal stdout flush，terminal明确guard起点与解释器teardown边界、需durable exit0；每文件8MiB、manifest64KiB和合计25MiB分别检查。异常超时若已触发alarm，最终guarded_wall断言仍可失败，但不会误报完整成功。数学段未改，无新增异议。

全部审阅均为只读源码，0模块执行/模型/优化器。静审通过不等于数值事件已经完成，也不替代根对协议的执行批准。
