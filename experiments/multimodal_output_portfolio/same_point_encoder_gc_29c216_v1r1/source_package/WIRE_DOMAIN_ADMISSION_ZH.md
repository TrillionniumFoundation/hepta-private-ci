# 同点入口 V1R1：固定 wire 域

本版只做源码修订，0 候选/native/模型/FD/目标执行。它更新 V1 未被 NDU 主入口调用的可选资格辅助函数、六命令前置来源及新 namespace，保留实际 GC/F/R 数学与资源。

原 GC objective 严格 N2×4 模态，8 个 LINEARIZE 统一调用同字 ModalNativeAdapter.forward。每个调用先核 p 有限且在 [1/16,15/16]，每个 child 经有限原盒 [-.35,1]，然后同一 F64 语句 q=1.0-p 及 xm=-sqrt(p/q),xp=sqrt(q/p) 构造 wire。任何实际发出的 LINEARIZE 都满足 Rust FixedInteriorLaw；这不是未知新 F 实际 children 已被测试或所有协方差/残差门已通过。

原8次 VJP 仅使用同点 issued scalar 及原 handle/request digest，不重新构造 law/reset tape。返回 raw-weight 偏导属于底层正权归一映射的环境导数；规范 p 链是 weight_plus−weight_minus，再加两条标准化 increment 对 p 的导数。原 adapter 已完整累加；数学与 worker 都不放宽。

完整原源审计存于 provenance/worker_v1r2/SAME_POINT_WIRE_DOMAIN.original.md。其最后一节指出的 V1 未使用 helper/前置文稿问题已在新版本解决；原审计保持历史原字。真正 native compatibility 仍须外部独立 normal 原件，不能从 AST 或本修订填成 passed。

仍需两份原 W 的新 F、一次真实 N2、同点五列 embedding bar、十个独立 R 及每列两 partial 求和。固定 hard words 条件导数不等于 changing-generator hard 梯度；固定 tower 投影 W 也不等于全 foundation 训练。
