# 新的 provider_open 失败：保存证据与限定源码分析

## 实际观察

一次沿原 R14 身份的只读 status refresh 已返回；H 作业成功只表示查询程序返回。原 adapter 仍为 unknown，原提交次数仍为 1，没有云收据或 artifacts，cloud_execution_stopped=false。原首错 ConnectionError 被保留；最新 refresh_error 是 IntegrityError。所有原始输出和生命周期均在 private_originals 中保留。

原 52,915 字节 / 38 行阶段链是新 55,739 字节 / 40 行阶段链的逐字前缀。新增两行是 provider_open ENTER、provider_open RAISE；错误仅保存模块 __main__ 和类 IntegrityError。文件 SHA 为 39db6025232270c9adfca12e6bc5b5a7ff50473c8e08baf3f391dbe5e61e427c。

尚未执行候选 decoder、plan 或维护。静态读取表明：既有 v1 与 a8fa 的失败语法都会拒绝新增尾部，判据 POST_FAILURE_EFFECT_UNKNOWN。该门未修改。停止继续调用会追加阶段记录的远端 adapter status refresh。

## 可定位的调用边界

精确 adapter 源为 491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756，完整原文已在 71269a13 的 source_snapshots 中保存。

status() 在 provider_open 的 try 内调用 OfficialSDKProvider(profile)。构造抛异常后，它记录一次 observation_problem，再返回 unknown / unavailable / refresh_error。此次没有 provider_open RETURN，因此该次 status 不会进入之后的 _refresh 或该成功构造分支的 finally provider_disconnect。不能由此声称构造期间没有本地/认证效果，也不能声称部分构造已清理。

OfficialSDKProvider.__init__ 的直接步骤包括：核验预期账户字段、读取/必要时刷新授权缓存、tokeninfo 身份查询、读取固定 StateStore 会话、校验代理 URL 与 endpoint/kernel/session、必要时读取 assignments 更新代理令牌和本地会话、构造 ContentsClient。源码中 allocate、kernel execute、upload 与 unassign 不在该构造函数的直接方法序列里；这不是对全部传递依赖或远端历史效果的证明。

## 无法重建的具体 raise 点

保存数据有意不含异常 message/traceback。以下多个直接或间接路径都产生同一模块/类：

- 缺失预期账户字段；账户查询非成功、过大、无邮箱、解析/请求失败；账户身份不匹配。
- 固定会话不存在、固定会话身份不匹配、原或刷新后的代理 URL 不合规。
- 代理令牌刷新时原 endpoint 不在返回的 assignments 中。

授权刷新、第三方 SDK 构造、会话存储等传递路径还须按各自源码和实际数据区分。不能从异常类名唯一确定其 message，更不能把它改述为“云 runtime 已不存在”。原 token、账户响应和会话内容没有为这个诊断另行访问或公开。

## 允许继续的工作

只读现有源码和保存原件；准备新的、独立语义的当前资源缺席退役合同。旧 pre-science 关闭不会因新合同而判通过。任何新合同必须保留历史科学/远端效果 UNKNOWN，同时另行验证当前资源缺席、原 worker 终态和持久未来重放栅栏；仍需完整来源、输入、作业和账户绑定、正常授权及两次真实类型化缺席。资源仍存在或任何观察不完整时继续保留 custody，不执行云 mutation。

原 a8fa 候选保持冻结、未安装；它解决精确源码族接线问题，但不足以接受新的 40 行原件。没有再次运行科学、没有修改原源码、没有执行资源释放。
