# G/C v2 r1：objective 导入范围补充

这是独立说明，不覆盖已冻结 r1 的源码、执行器或 manifest。r1 packet：644671 B，SHA256 `62e20f8ef9be98fe248d02aee8994d31a0e49e63968aaaae9e009cd0e7948fc6`。source/executor manifest：`3f70d9e082908ad0166e1dbcf7d3eca99f77945b3f8591fe6301348f0033328b` / `33c041094e064cdf2d3a68f0a3985433e9174ba3b3ae1b4039446a47fe5b3cf0`。

## 元数据错标与正确范围

继承的 SOURCE_PINS.json 和 DEPENDENCIES_RECOVERED_445.json 对 natural400_objective_adaptive_actor_native.py 标记 not_imported_by_generation_or_cache=true。独立 peer 指出，actor72_external_ce.py 顶层确实导入该模块，使用其 _ce 和 _context 聚合辅助函数。作者已对该导入点、child 两角色分支和惰性 native 入口再次只读确认。该 objective 原字为24358 B，SHA256 `23b4fde3168831fb7bc8775109df65f269cc64ddd107d07e81c177adbf3f10cb`；来源及算法字节 pin 无误，错误仅为上述导入说明字段。

C 分支导入 a72_consumer，继而导入 actor72_external_ce 与 objective helper。其完整物理路径外部 CE 及72词 actor 反向使用固定硬 moment，不调用 recursive NDU、implicit driver 或 native weighted adapter。objective 对 native_weighted_adapter 的导入位于未调用的惰性入口内；run_actor72 的实际 imported-source 检查还明确拒绝 native_weighted_adapter、torch、transformers。实际 G/C 的 imported-source 记录才是运行事实，旧说明字段不能代替它。

因此，0 C0 / 0 native / 0 物理模型 VJP 指计算路径，不能解释为整个 objective 模块从不导入。C 固定35次命名调用原本已包括 path CE 和 context CE；此次说明不新增调用、预算或资格。当前只有源码物化与 AST/compile，G/C均未运行，本说明不声称实际数值或硬收益通过。

保留 core v2、原 full-v2、r1 和所有正常静态原件；不修改任何科学结果，也不冒称恢复了环境丢失的 v1 原字。
