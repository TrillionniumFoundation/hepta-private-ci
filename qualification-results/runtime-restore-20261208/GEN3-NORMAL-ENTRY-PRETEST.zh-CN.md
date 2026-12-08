# 完整父模型的普通 gen3 入口（PRETEST）

本阶段新增 `continue_publish_research_readout_v2`，目前只是源码与调用链，未编译、未执行、未产生 gen3 或任何采用证据。原远端测试 epoch 不变。

入口仅打开明确传入且已存在的 research namespace、Memory 与 Artifact owner；不创建根、不更换主体、不延长任何旧期限。外部命令须显式给出当前 gen2 的 payload/readout/full manifest/native Dataset 四个 pin、原 NEXT session 的完整 PREPARED 与 ORIGINAL-RETURN pin，以及不同的新 session、ModelUse、ModelUpdate 和训练事务身份。

执行顺序：完整实际 `/proc/self/exe` 哈希与持有 FD → 实际冷读 gen2 → 对原成功 NEXT session 仅做历史验证 → 新普通签名及实际 SQL exact rev2→rev3 → 新累计 native Dataset 签名 → 新行实际 Replay → 双 Model 入点 → 用完整父参数进行 BCE 更新 → 原件 material → 实际 sole-owner publication → drop owner → 独立 floor 冷打开 → 全 readout 原字节与实际 ACK head 比对。原历史 program 不重执行，旧 source grant 不通过 first-grant 覆盖。

数值预算继续是最多 5,000,000µs；Memory live 最多 30,000,000µs；Dataset 操作签名和两 Model lease 最多 60s；新 source session 保持既有协议的最多 120s，不能将它与 Dataset 操作签名混称同一 TTL。运行时哈希发生在新 source/Dataset 签名前，其完整耗时进入原 runtime receipt 和整个正常命令的成本。最终 NORMAL-RESULT 的归档前时间与外层命令返回中的归档后时间分别命名；publication 返回计时包括其 source sidecar 的写入，sidecar 自己只记录写入前的 scope 耗时。

所有实际 signature、Replay batch、source batch、fit、material、publication 原返回先进入独立 create-only 阶段记录，再执行后续可能失败的检查；拟合的 partial steps 和原始 ACK 不能被后置拒绝覆盖。新的目录已存在即拒绝，不自动重试失败或未知操作。

冷恢复本身 0 数值调用、0 新授权。该入口仍为 `NO_ADOPTION`：它不证明风险校准、跨任务收益、正式 Selector/activation，也不使过期的 enrollment/Artifact manifest 重新有效。跨会话长生命周期需另行处理实际当前授权与持久历史 provenance 的分层。

待下一源码阶段：正常 CLI 原字节 JSON 解码及明确六命令冻结配置；父线统一执行实际 crate 测试、fix/fmt 和新独立正常 namespace。此阶段没有使用当前未决原 normal run。
