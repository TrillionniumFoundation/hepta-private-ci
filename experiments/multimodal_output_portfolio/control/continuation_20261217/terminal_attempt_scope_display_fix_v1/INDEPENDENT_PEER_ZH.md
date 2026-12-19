# Terminal attempt workspace digest 一行修复独立审阅

结论：PASS_STATIC_NARROW_FIX；仅确认已观测 E0277 的类型修复，无编译或测试通过声明。
前像：ad753c1dcc4d6a61132198758b0e0b98eb1091f2；后像：d0a2a558ca394fd94a5f5cbedc6c87ee8b206dc4，163 行 / 9932 B，SHA256 91ddea45c00394c0d9ffde1783985da1bd66fd387b6e6c0d71b3c2b27b4a9014。
完整后像已读；唯一替换为 workspace_binding_digest(&identity.workspace) → workspace_binding_digest(&identity.workspace).as_str()。
独立正向替换逐字得到后像，逆向逐字恢复前像；没有改其余域标签、owner/签名检查、attempt 容量或结算流程。

实际 stderr：89e0520edaf5fd91047157fa27b60db4daac5117，64684 B，SHA256 17effe8003d32828775622c5b48b6a9f7286d3fa378fd4332777add7ae7f3294。
该完整原字已取得并核身份，语义审阅限定 E0277 段及末尾：Sha256Digest 不实现 Display，旧 aeea 第 30 行格式化失败；cargo test --no-run code 101，随后 just test code 101。
不能从此日志推断测试用例失败；这一调用尚未进入测试运行。本审没有重新编译、测试或执行候选。

实际 framing.rs cab115c3246c0dfc2f0f262e0cf536c38b0f9878 全文明确 workspace_binding_digest 返回 Sha256Digest，原路径字节/域 framing 保留。
实际 receipt.rs bc8bb81d4e29d54877fb406899aa9269a924c444 全文的 for_bytes 产生 lowercase hex，公共 as_str(&self) -> &str 直接返回存储字符串。
故 .as_str() 为 format! 提供可 Display 的字符串引用；临时 digest 在该 format! 表达式使用期间存活，未保存悬垂引用。
该修复不使用 Debug 外观、不添加另一哈希、不改变 workspace_binding_digest 的既有内部哈希过程；它也不是新的授权或已运行历史迁移。

此 peer 绑定当前 163 行后像，原失败 stderr 与旧源保留。ROOT 仍须按实际当前前像决定 apply，并在冻结新 source 后正常工程门验证。
仅正常 Git 读/create_blob 和原文/哈希比较；0 AST/import/compile/test/H/ref。
