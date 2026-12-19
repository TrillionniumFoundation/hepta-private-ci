# ROOT 接纳 main 的单文件水位线修复

本提交只对产品源做一处替换：`codex-rs/hepta-infer-core/src/shared_feature_v2.rs` 从 `82617b24b7e136e11ec88c6a68a9efd7f91f475b` 更新为 main 已有的 `962147b3d3e517d7ce1fcc8364e313135a03a624`。固定父提交 `c18cb2b1140ee13fb15e2c64334f5c8bbba2df9d` 的前像已重新读取；并非宣称 main 仍有此缺口。

ROOT 全文阅读了 793 行后像、10 段精确差分、兼容报告和审计正文。94 项纯文本/身份检查通过，确认 +160/−4、目标前后像及精确正向重建。新增的同实例单调 epoch/generation 水位线阻止退休或过期后重新接受旧身份；有界 fence map 容量耗尽时拒绝复用。保留原 Arc 读者与载荷会计，仍由原 owner 负责最终使用准入。

公共错误类型增加 `Fenced`；仓内已核直接消费者未发现穷尽匹配遗漏，仓外消费者仍需自行验证。该缓存没有跨进程持久性，resident_bytes 也不代表全部进程 RSS。

本提交尚未编译或运行测试。已结束的四 crate run `50466428852` 绑定旧源 `e096905059ce961ff6c96b56d84f7b17aefd5a56` 且结果 failure，不能充当本后像的验证。后续门必须绑定本次实际提交，保留 whole infer-core/worker-host、真实 CLI 准备和原资源边界，按原顺序执行 scoped fix/fmt；旧运行的具体失败将另行诊断，不以新 focused 门掩盖。

同目录的审计和应用说明保留准备期原字（`applied=false` 是其历史状态）；本页记录 ROOT 的应用决定。历史注释替代方案没有套入产品源。没有改 Cargo、Route A、Group 或已有实验选择门。
