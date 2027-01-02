# Canonical 模型目录与配置链 26 文件完整语义审计

## 状态和集合

固定 canonical：85f378d4738b655294ff3b31647a2817ba87232c。
根已正式接纳 2040/3898；本批 26 条仍待根接合，不能在此写成正式 2066 或当前 main 覆盖。
父 remaining1858：0ffc41a10b0d28b75f769b891b01b278f38ab2f4，318830 B，SHA256 e8d272388d62e2cd4822611dd0c0326db03b12fe7128636a5ba1e4a543b4dafd。
按原数组顺序、全部原字段仅删除本批26路径，得到1832条：
942bd5ca69f1298a1b94654fcd017664b7fd1962，314724 B，SHA256 a303e45f34536be7bbbb7718c88edf837f52f5d784a5ed4914858f68e3d048a1。
该新数组已完整 Git 回读相同。DELTA.json 是26条原父记录，不重排或改写字段；EOF_LEDGER.json 另附审读字段。

完整审读 570132 B / 15593 行，44个连续显示区间，26文件均从第1行到EOF；26份逐件语义笔记不是符号搜索摘要。
按职责为 app-server 5件、config 13件、core context 4件、protocol 4件。
生成的 thread-config Rust 只计其本文件；被引用的 proto、re-export 目标、外置测试与支持文件没有额外信用。
本轮 207 项纯元数据检查覆盖集合、原字段、字节/SHA、Git blob OID、连续范围、EOF和笔记存在；这些不是207个程序测试。

## 范围选择与项目关系

1858父表按路径定位仅有5个 Hepta 名称的生成 TypeScript evidence DTO；没有因这些名称推断其内容已审，也没有把它们纳入26。
本批选择能接上真实模型目录、远端配置、层合成、运行时feature以及用户持久化的完整链。它不替代已经单列的 current-main Hepta encoder/trainer/HIA审查，不把通用Codex配置修复算成NDU训练进展。
模型service tier、预算字段、环境id和requirements来源均不是已结算费用、真实净终值或owner授权证明。

## 真实数据流与已审语义

### 模型与能力投影
openai_models.rs 全1860行和 config_types.rs 全979行包括全部内联测试。已核未知wire值兼容、模板提升、personality替换、service_tier白名单及default哨兵、旧fast显示与实际请求过滤的差别。
四个context fragment全文分别核role、分消息标志、固定marker和legacy过滤语义。局部未截断不等于全链无预算；本批没有把DTO或消息包装误判为模型执行。
模型上下文乘法已接models-manager::with_config_overrides及Session::context_window支持源码；默认fallback有max限制，故不把任意巨大正覆盖直接外推为正常可达反例。负i64仍在所读片段中未被下界拦截，但完整Config准入未穷尽，无运行故障声明。

### 配置准入与层合成
ConfigRequirements 4640行含生产及全部内联测试已逐段审完。约束来源、legacy网络格式互斥、MCP/plugin matcher、managed hooks、模型slug和Windows类型各自保留语义。
RequirementsLayerStack 的普通TOML低→高覆盖，与高→低集合/规则union分开；空层/空结果和来源Composite不能被描述为每叶值独立证明。
旧 merge_unset_fields 的 apps.enabled=false 优先不能套到当前stack路径。外置stack_tests 411–470明确高优先true覆盖低优先false，loader实际调用compose_requirements，已关闭这条误报。
strict_config的serde_ignored+path错误是实际严格解析；schema注释本身不是运行期拒绝。Constrained的can_set不跑normalizer而set会跑，安装validator先验证旧值。
remote ThreadConfig client的5秒grpc-timeout元数据不含connect等待的硬界；已有测试只核metadata。wire枚举/timeout/path异常整体返回Parse；这些转换不认证远端身份。

### 读、写与运行期应用
ConfigManagerService在完整候选验证后调用现有配置writer，ConfigManager再应用runtime features与requirements。ConfigRequestProcessor的reload逐thread最佳努力不等于所有活动thread原子迁移。
expected_version针对加载层校验，但“同一server两个普通RPC并发lost-update”的简单推论被真实global(config)排他域和request_serialization测试反证。跨进程编辑仍不由该串行合同保证，保开放范围。
missing-user-layer会创建空层的fallback在普通loader稳定保留User层的路径上没有已闭合可达反例，不报告为实际先写后拒绝缺陷。

## 一项确定缺陷与最小源码候选

P2：嵌入式TUI profile-v2选择独立User文件后，skills/config/write仍用ConfigEditsBuilder::new(codex_home)写base。
完整caller从profile解析→TUI embedded startup→RuntimeStartArgs→ConfigManager/MessageProcessor→typed UI事件→公开RPC→真实writer已接合。loader在base后装selected User；skills规则按层合成。
选定文件对目标技能false，启用请求只在base删除不存在规则，成功回显true；选定false仍支配刷新后的skills/list。该反例是源级可达，不是已运行复现。
独立源码包96f3fb55fc7f4a400a5ae044c2719e950103ba6a：
1773729 B / a33c09790fae6a45f3a55a62ec8f1de8e7cdaffb037806cd626402628bc58c95，38成员。
生产只改为既有for_config；两name/path公开JSON-RPC实例、模块入口和README共145add/1del。全before/after、21支持原件、source join和未运行正常门均在该包。
它只修写入目标。启用删除本层规则后，低层同技能禁用可能重新显现；此独立多层语义缺口明确未修，不让新两fixture冒称覆盖。
普通codex app-server CLI拒绝--profile；真实受影响路径是TUI embedded。回归用既有debug-only user-file hook验证同一selected User层机制，而非伪造CLI入口。

## 主线漂移

本批另对固定main a576c6f70665e1ef8d8dd3874204c74e5ffa2407逐件完整取回26源并核Git OID/SHA：
25件与canonical全字相同，唯一变化config_manager.rs为9add/0del。
变化在required TokenBudget=false后清derived config.token_budget；末尾增加独立test模块声明。
当前整文件14775 B / 0117c08db273f908b0ac90c29d55d1074485b7ecf5cd7a81c9eed6b219679aa6；
blob c4a8bf615541c48a405d08e59c643e96bdf7437a。
已读变更上下文及完整diff；未把新test模块仅被引用当作该新文件全文覆盖。冻结a576之后的HEAD不在本项全量漂移声明内。

## 开放义务与限界

1. skills多层enable删除规则语义，独立于本次目的文件修复。
2. context*9的i64范围和完整配置准入；所读caller不足以宣称实际panic。
3. legacy fast标记与运行期service_tier字段的目录生产者规范化；不凭UI标签推费用。
4. expected_version与外部进程写入是否具有CAS；当前RPC串行不是跨进程锁。
5. context fragments真实注入与全链token预算；局部无cap不作全链结论。
6. remote config端到端deadline与部署认证；metadata和typed authority不替代物理验证。

每条笔记含具体符号、已读分支、反证及边界。对大支持文件只声明SUPPORT_SCOPE中的实际区间，即使完整字节已保存，也不冒称全部语义读过。
原一次截断显示已从V8缓存补读闭合；README/BUILD/错误justfile路径的另次未读显示作为erratum保留后按实际区间补读，没有重复Git读取冒充额外工作。
0 Rust/AST/model/solver/H/CI；没有改权限、费用或阈值，没有普通ref变更。修复门仍UNRUN，覆盖最终由Root逐条接合后发布。
