# N7 私有目标运输协议 v1（源码资格草案）
本协议只实现已固定 N7 原始目标的运输与原 n7_install 安装接口；不是训练、生成或质量评价。

## 放行条件
在读取 desktop 的任何本轮目标 descriptor 或 payload 之前，独立 gate normal 必须完整成功。gate 全量准入原 N7 G/R 与新 joint/Direct G/R 的实际 normal、科学/控制两份 ZIP、源身份；新 R 必须指向同一 G，1120 个新候选 payload 全读回。gate 同时核对完整 S 源清单及独立审查 JSON 的 passed、source_manifest_sha256、canonical_string_to_int_binding_reviewed=true、private_target_reads=0、science_calls=0。最终 RELEASE_PLAN.json 固定上述 pins、七行来源路径和公开 descriptor 承诺后，与源码共同冻结，不在 target 后更新。

## 原件访问
固定35次 h_binary_read，offset=0，limit=65536；先完成7个 descriptor 请求，再完成28个 payload 请求。首个源请求前保存显式 attempted/unknown 标记，每个请求开始与完整返回分别即时保存；返回为空也不允许自动重新读取。先核对 gate 的 request/start/status/logs/job_id、实际 stdout 返回的 RESULT pin、该文件全量读回与全部35个请求逐项一致，再读取。跨主机时间戳仅作诊断，因果顺序来自这一实际门。每一带内并行；采用事先固定的 episode/mode 顺序登记，而非完成顺序或质量筛选。保留每个完整 MCP 返回（包括原 content.text、版本、全量 base64 和 SHA）、请求、开始/结束时间及失败/未知状态。任何未知或失败停止本轮正常链，不自动重取或换样本。仅同一 normal/idempotency key 的状态核对允许恢复，不重复未知目标请求。

## 运输装配
装配器先保存完整输入和原始返回，再检查来源 path、offset、EOF、size、next_offset、全文件 SHA 和版本字段。7个 descriptor 必须与生成前公开承诺完全一致；其 source/window/participant/episode 身份必须一致，28个 payload 必须与各 descriptor 的原成员 SHA/长度一致。装配不运行 codec、模型、encoder、native C0 或分数。输出原 n7_install 所需 operator-private-packet.v2 和 operator-transfer-history.v2，保留35源尝试与35接受原件的逐一映射；原T依然独立 once-key 实跑，S 后续再固定顺序 release/decode。

## 历史与公开边界
窗口预处理者和 collector 已在历史阶段接触私有原件，整个 annotation CSV 也有历史访问；此协议不声称项目历史全局未见。新候选在本轮 T 前冻结了输入策略/事件律、全部分支、费用及精确 cohort 权重；T 后只按冻结代码评分，不能更新参数或以风险 posterior 替代生成策略。
原私有 descriptor、payload、base64 packet、包含签名访问 URL 的工具原件仅保存在受控 ROG/desktop 目录，不进入 Git。公开包只包含完整源码、去敏的身份/计数/费用/normal 小证据。

## 装配 normal 的私有 stdin
装配 normal 的原 request.stdin 含35完整源工具返回，必须完整保留在私有 OPERATOR_NORMAL 目录；不能把它嵌入公开 publication，也不能把删减本标为完整原件。T publication 只保存该实际 normal 的 job_id、四份完整原件 pins 与私有保留标记；normal 校验仍读取全部原件。这样也保持原 publication 的1MiB上限。
