# core-api/src/lib.rs 全文语义审阅
固定85f；blob 566c2bc62f4ddd55fec90c64710e14362e1174ac；1–135 连续 EOF；fixed main 同 blob。

A01（1–135）：这是 public facade；文件仅模块级 lint 与 pub use，没有线程启动/事件循环/模型计算的函数体。private_bounds/private_interfaces/unreachable_pub 三 lint 是编译合同，尚未执行验证。

A02（5–8、28–71、108–135）：导出 ServerNotification 与 item_event_to_server_notification、CodexThread/ThreadManager、Start/Steer/Recover/Suspend turn 类型、Config 和 UserInput 等；外部可以通过这些类型接入已有实现，但导出本身不证明 media 字节解码、完成通知已发送或预算已计账。

A03（72–107）：EnvironmentManager/RuntimePaths、extension registry、image-generation extension install、AuthManager/model provider manager 等均为重导出。这里没有训练、损失、费用或NDU调用。与身份/通道有关的类型只确认导出关系，不做密码学分析。

信用边界：此文件按原 canonical 成员计一件完整语义审读；被 re-export 的模块均不因这份 facade 获得覆盖。无测试定义/运行。
