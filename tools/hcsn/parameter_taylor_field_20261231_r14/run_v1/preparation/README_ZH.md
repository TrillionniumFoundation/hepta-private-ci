# R14 唯一运行的准备与正式准入

本目录保留实际透明源码包、四普通输入声明、构建原始回执、正式 Colab plan 和全部准备阶段异常。此快照为 PLANNED，科学尚未 execute，不能作为 13 门通过证据。

源码 fe71fe29 固定；实际 payload 129,836 B，SHA256 `6e0c3548322c146809b4decd906b84a20e9e322a4c9f61c2213cf8ce0ff379c5`。H 分两段按同一 version 全字节读回并独立合并校验。普通输入共 1,790,802 B，正式平台将其打包为 ZIP_STORED 1,792,780 B；并非把数据压入源码。

fresh 读取 qiqian 已有 1 runtime，不接管；sunfo 双读均 0 且 ready，因此以 sunfo 正常 plan。tomas 历史 UNKNOWN 仍隔离。Kaggle 三个账户当前 401。第一次 plan 将平台自动加入的两份证明文件又作为手工 artifact，接口在建立 request intent 前拒绝。修正只涉及 CLI 的 14 个手工产物，平台自动补两份，最终仍为原定 16 个；源码、输入、预算未变。原拒绝完整保留。

更早 capacity 只读任务的 launch UNKNOWN 仍未知，不冒称未执行或回收，也不作为科学任务重复派发的理由。真实构建另有明确 succeeded/exit0，内部约 0.084 秒，0 ODE/0科学模块导入/0 wrapper 执行。材料物化和读回、路由成本单列，不并入科学时间也不隐藏。后续唯一执行须沿 PLAN_ACCEPTED.json 的 request 恢复与收集，最终有效性依赖完整科学和包装回执。
