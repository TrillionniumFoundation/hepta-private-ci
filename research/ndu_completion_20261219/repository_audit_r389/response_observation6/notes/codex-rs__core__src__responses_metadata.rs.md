# responses_metadata.rs 全文语义审阅
固定源：85f378d4738b655294ff3b31647a2817ba87232c；blob b42ab50cc071737e3ed287fcb757b4d006800386；1–620 连续 EOF。新 main e336fc408c75453cd1f33fc5e8ca0b0b34c4896b 的该文件 blob 相同。只源码审阅；0 Rust / 0 H / 0 模型。

R01（26–88、527–547）：RESERVED_METADATA_KEYS 防止覆盖 Core 拥有的字段；validate_extra_metadata 逐条检查最多16项、key最多64字节且满足ASCII标识符规则、不可保留字段、value最多128字节。这是此函数的验证合同，不自动覆盖任意调用入口。

R02（549–556、438–441）：filter_extra_metadata 仅过滤保留键并收集成 BTreeMap，没有调用上述数量/长度/ASCII验证。注释区分 config 装载验证与 app-server 进入 turn state 时过滤；本批未全文核两入口，故不把 config 上限宣传成所有 app-server metadata 的已证上限，也不单凭差异判生产漏洞。

R03（90–136、139–205）：CompactionTurnMetadata 保存触发、原因、实现、阶段及固定 Memento 策略；请求种类控制序列化的 request_kind/compaction 和身份字段。它描述请求派发元数据，不计算真实费用、时长或 NDU 风险；后响应结果位于别处的 analytics，尚不据此认定费用已经进入 NDU。

R04（206–319）：CodexResponsesMetadata 持有身份、sandbox/workspaces、工具命名空间及 extra 等快照；client_metadata 始终建立若干 flat 兼容字段，按可选值增添父/根 turn 等，并只在 has_turn_metadata 成立且序列化成功时增添 x-codex-turn-metadata。Memory 等请求对 payload 的身份裁剪不等于整个 client_metadata 删除这些 flat 字段。

R05（321–349、398–443、521–525）：compatibility_headers 在构造 JSON 时把 tool_namespaces_info 置为 None；这确实去掉这一份工具清单，但该函数没有对整个 workspaces/extra/JSON 施加统一字节上限。HeaderValue 拒绝的值不会插入。不能把源注释“headers remain bounded”提升为本批独立证明的所有输入全局界。

R06（351–396、559–620）：恢复兼容投影明确省略 session/window/时钟等字段，保留列出的行为字段，并省略默认 turn 的 request_kind；start_state 另保存 final_output_json_schema、父/根 turn、extra。这里只核功能序列化与字段分工，不进行密码算法/强度分析，不证明外部恢复消费者已逐字段使用。

接续义务：真实 app-server extra 准入与兼容 header 体积限制须沿调用方另核；本批不新增任意 cap。完整文件没有 inline test 模块。定义与注释均不当作测试通过。
