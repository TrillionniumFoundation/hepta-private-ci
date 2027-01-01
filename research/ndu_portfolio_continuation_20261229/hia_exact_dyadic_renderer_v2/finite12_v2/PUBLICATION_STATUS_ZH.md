# HIA finite12 V2：源码与原窗口部分执行

完整 52 件 V2 源码及其 V1 历史保留，ROOT 源码接受为 b32c1199f8d18f67bc9b225ea93abcb9718fd18c。原固定十二案例未增加或重跑。

原窗口完成一次 prepare、十二个独立整数 oracle、四件 artifact、一次 context、一次 candidate 和 core_admission verify。emit、evaluate、VM、native、postcheck、adopt 的实际次数均为零；不能称有限执行通过。

原科学期限为 540 秒、总期限为 600 秒。最后停止观察为 578.303747799 秒，Library 本地身份核验为 638.018171515 秒，后者已超原总窗口。旧 context 绝对到期，不能继续或换 key 冒作原窗口完成。

actual_partial_v1 保留首次截断 stdout、完整 prepared ZIP 字节载体、safe 原 service 响应、真实成本和失败 handoff。私有 H 控制 envelope 已单独保存在 Library，不入 Git。ROOT 对原部分执行的独立审阅为 64c84e17594f7d1f0e100aff2b2512ae8cba3591；它不是科学 PASS，也不声称全部服务 artifact 已完整交付。

此发布没有新 prepare、candidate、VM 或 native 调用。未来串行调度修订须独立冻结，保留这次全部失败及成本。
