# a809：71 件实际正文审阅与356条来源接合

## 范围与结论

固定 ref `a809850338fd53a8474991415adb501df5b9981e`。原表的356个 `not_content_read` 是跨阶段重复来源行，去重为71路径，合计1048903字节。70个源码/配置正文逐件全文读取；Cargo.lock全部1525包和7673依赖边经无损字段索引阅读全文，原checksum与全部字节保存核对。这不是第三方依赖包源码审阅。

356行现在全部与阶段冻结字节相同。原515行完整表成为505 same、10 different、0 not_content_read；10个原差异未被覆盖或重新标相同。71路径均不在9198→a809的647项变化集合内。647增量旧覆盖表另有346路径没有全文取回；完整名单及原因在 `SEPARATE_DELTA647_CONTENT_MISSING346.json`，本交付不宣称该增量或整仓语义审计完成。后续继续该独立集合的正文读取。

71原始工具对象、原请求与正文均保留；原FETCH_INDEX的FETCHED_NOT_YET_READ是取回时状态，最新已读状态及逐件语义笔记见SEMANTIC_READ_LEDGER71。未以状态JSON代替阅读；10组笔记包含具体函数、条件、成本边界和缺陷。

## 可复用能力与确定问题

1. `owner_terminal.rs` 是可复用的实际 ledger 接缝：由 owner 的 DatasetSnapshot/decision/outcome 导出标签和action，核来源全集、episode唯一、目标、时间与单位，并在fit前再次验证。它只覆盖常量状态terminal baseline，不是一般自然联合law或无偏策略收益。
2. `joint_world_model.rs` 保留 `(next_state, outcome)` 配对及count/N，`joint_entropic.rs`按该联合law计算有限entropic值与共享successor导数。旧`world_model.rs`仅mean outcome及successor marginal，不可替代前者。两者均synthetic、DENY_ALL，无总体/全程序误差界。
3. 确定的严格fit准入次序问题：`learned_strict.rs`在底层cap/checkpoint前复制全部evidence并排序。隔离SOURCE_ONLY候选删除重复预处理，复用底层原有拒绝逻辑并映射DuplicateEvidence。取消/超限对多重非法输入的错误优先级会明确改变。原三测试原字保留，新增两项有意义回归均UNRUN；无编译、测试、科学入口。见source_only_fix。
4. `scripts/format.py`两处仍把BUILD.json归Starlark，是研究分支既有CI修复已处理的同类问题；应复用原已审补丁，不把a809当作包含它。研究目录任意Python也不自动落入该formatter域。
5. types中的角色/分裂/metrics/topology是严格结构与身份契约，不能当实际迁移、激活、独立评估或物理执行实现。AuthorityPosture本身私有deny-only，不能将合法该类型的grant防护描述成可绕过漏洞。旧split Copy未直接核schema相等，与较新role transform不同；真实迁移owner仍须补兼容性证据。

## 历史负结果与当前状态

原range `FINAL_GATE_RECEIPT.all_passed=false`、原stationary48个SLSQP失败、旧自然video learned显著劣于COPY、原baseline guard零replacement全部保留，不由此次源码同字接合更改。

Root新提供的独立video residual实际状态只作时序更新：同dd1a08d owner原H `rog/1a2c2b49f9b-49c7-18279` 已结束；Root报告完整254F/204B等菜单、functional=true、learned=false，两臂均选择step0/COPY。AGGREGATE为164944B/SHA256 9f017a520ac1b78857dc5560e4ce98c51ff8629062ded2bb5dbd8d7fbabd7236。这里没有重新审阅或运行其科学内容，Root已恢复的全50成员另保于video_residual_originals；不覆盖旧SOURCE_ONLY/UNRUN冻结文稿。

## 执行与权限边界

只有Git只读取回、本地保存字节身份/字段解析和源码作者工作。0 H、0候选import、0模型、0编译/测试/参考数值重放、0普通ref。checksum/SHA只用于正常文件完整性；没有密码分析或破解数学。SOURCE_ONLY修复尚未应用到任何既有checkout或branch，后续必须由Root选择并走原正常gate。
