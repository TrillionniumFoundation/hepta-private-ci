# 真正冻结 Dataset → 共享 ModelUpdate → 原 child：PRETEST

新增预览只能从真实当前 PolicyToolStateDatasetEntry 与原 Observer/Evaluator FrozenToolStateDatasetEntry 构造。完整 proposal digest、parameter scope、完整 descriptor、实际 Memory owner 和固定八字段 request 绑定；旧 preview 只是数据。ModelUpdate 使用原共享 Registry/lease/witness/ADMITTED 实现，无新权限 owner。

预览退出所有 Memory/Artifact live scope 后才建立等待 child。真正 submit 必须收到新 opaque live 来源与冻结入口，重新构造全部 request/descriptor 并比较原字节；调用方不能传 true/current closure 替代这些入口。每次原管道检查仍核 source、roles 和真实 ModelUpdate lease。

一次 update_policy_tool_state_v1 负责 preview、prepare、重新入场、实际 child、真实 roles/Dataset/Artifact/Memory 所有 postchecks。Captured 的可变权限和 raw metadata 字段私有；过程完整 digest 防返回后改写。原数据输出可读，checked_completion 只有原全部后置检查通过才返回描述性完整结果，依然 NO_ADOPTION。成本保存整段时长以及嵌套来源/签名检查；不相加重叠区间。

依赖父线 3f73f8f 的窄 custody 冻结接口（本线 cherry-pick 0048d17）。本阶段尚无新 child 或科学样本；Rust gate 由根端隔离源树统一运行，真实 native fixture 下一阶段加入，同步包含当前 grant 撤回拒绝及已执行原件保持。当前 PRETEST，不称已闭合实际执行。
