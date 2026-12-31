# 正常 Backend 与两项 import-only 的覆盖差异（独立静态核对）

## 结论与证据边界

两者不严格等价。V2R1 实际只执行 importlib.import_module(name)，随后核模块 __file__ 和前后源身份；没有解析正常 Backend 所需的指定导出，没有调用 authorize、cached_credentials、cached_account、任何会话或 Client 构造函数。模块导入成功不能单独推出这些后续步骤成功。

但固定源码还给出更窄结论：Client、Prod、AuthorizedSession、Request 都是模块中无条件定义的类，没有在本轮静态源码中发现“固定导出已改名或缺失”这一具体问题。不能仅因 import-only 覆盖不足，就把根因写成这些类缺失。

本次仅读已保存的源回执，恢复原 Library 包并核原字节。SDK import、认证、凭据读取、HTTP、normal plan、模型、测试、H 远端动作均为 0。根线程另行执行的生命周期检查与正常 filetrace 不计为本审阅执行；本稿未读取该 filetrace 的实际结果。

## 原实际 import-only 到底覆盖什么

diagnose_imports_v2r1.py 第 162–175 行逐个执行两目标导入和来源检查；第 165 行是 import_module，第 166–168 行只取 __file__。没有 getattr(module, "Client") 等检查。固定源码 SHA256 为 9b2cd2cfb957a768dcee676f650c664437819540ec63731034614cb26d97357b。

已完成 V2R1 的公共结果报告两目标 imported，normal flags、净化环境、release 插入、五个源的前后身份均通过。这支持该次、该路径、该执行环境下的模块初始化成功。它既不保证另一次正常进程中的模块状态相同，也不执行任意函数体或其晚加载依赖。

## 正常调用顺序与确切差异

以下行号对应已固定源，完整身份见文末。

| 正常源码位置 | 真正操作 | import-only 未覆盖的部分 |
|---|---|---|
| manage_colab.py 225–226 | authorize(... non_interactive=True, open_browser=False ...) | 整个正常 OAuth/keyring/身份校验链先于后续 SDK named import |
| manage_colab.py 227 | from colab_cli.client import Client, Prod | 指定属性的实际解析；固定 client.py 53–55、187–192 有显式定义 |
| manage_colab.py 228 | from google.auth.transport.requests import AuthorizedSession | 指定属性的实际解析；固定 transport 源 414 行显式定义 |
| manage_colab.py 231–232 | cached_credentials("oauth2")；cached_account(creds) | 下述导入、keyring helper、凭据构造/刷新、身份 HTTP 调用 |
| manage_colab.py 235 | AuthorizedSession(creds, max_refresh_attempts=0) | requests.Session、HTTPAdapter、Request 等构造体 |
| manage_colab.py 236–238 | 设置两个正常 SDK 参数；Client(Prod(), self.session) | dataclass 实例化及 Client 初始化；未在本审阅执行 |

Client.__init__ 的完整主体仅为 client.py 189–192 的 env 两个属性读取、保存 session 与获取 logger；没有显式 import 或 HTTP。Prod 的 dataclass 字段在 53–55 行。这降低了“此固定 Client 构造体缺少一个显式新导入”的可能性，但不把静态分析冒充构造成功。

AuthorizedSession.__init__ 在 transport 源 501–541：先调用 requests.Session 的父构造；缺省 auth_request 时再建立一个 requests.Session、HTTPAdapter(max_retries=3)，mount 后构造 Request；service-account 类型分支可调用 _create_self_signed_jwt。其中未出现新的显式 import，但被调构造/方法体没有被 import-only 执行。正常 self.session 的 max_refresh_attempts=0 只约束此参数，不能描述为所有内部操作全局“零重试”。SDK auth.get_credentials 在 auth.py 366 行还会先构造另一个默认参数的 AuthorizedSession；本稿不改变任何原行为。

## authorize 与 cached_* 中的晚调用及包装边界

1. authorize_colab.py 217–222：from colab_cli import auth 与 import requests 的 ImportError 被转成 AuthFailure(AUTH_DEPENDENCIES_MISSING)。因此若这一局部边界正常生效，它不会原样产生当前普通 dependency_missing 分类。
2. preflight_keyring 在 135–160 行的回调内导入 keyring、SecretService/chainer、secretstorage，并调用后端选择和元数据探测；普通 Exception 转为 AUTH_KEYRING_UNAVAILABLE。该初次后端选择失败也不能直接当成已定位的 raw ImportError。
3. authorize 291–303：先 preflight，再 auth.get_credentials，后再次 preflight 与持久凭据验证。其中 auth.get_credentials 调用没有包在同一个通用 Exception→AuthFailure 捕获中；持久化读取自身的异常另有局部转换。
4. SDK auth.py 25–31 的顶层另外导入 keyring、typer、Credentials、InstalledAppFlow。两目标检查没有直接导入 colab_cli.auth。其 _run_with_timeout 66–89 会保留并重新抛出工作线程原异常；_get_token_from_keyring 128–133、_save_token_to_keyring 136–141 调用这一机制。
5. SDK OAuth 凭据函数 211–225 的 keyring load 与 237–243 的 refresh 捕获 Exception 后继续回退；不能说这些内部错误一定原样逃逸。245–246 的 _run_remote_flow、346–366 的最终 AuthorizedSession 构造，以及调用者未转换的其他方法体仍可能抛出原异常。ADC-only 311 行 compute_engine 导入不属于固定 oauth2 分支。
6. authorize 313–318 的正常 tokeninfo 请求与 363–364 的 session.close 不在专用 ImportError 转换内；后者在 finally 中，理论上也可能替换先前异常。351 行查询正确发行包名 google-colab-cli；普通 PackageNotFoundError 的类名不属于当前 dependency_missing 的 exact-name 分类，不能凭继承关系认定它就是根因。
7. hepta_colab.py 938–949：另有 from colab_cli import auth、Request、Credentials、preflight_keyring/AuthFailure 的导入；preflight 的 AuthFailure 951–953 被转换，但随后 954、957、961、967 的 token helper、Credentials.from_authorized_user_info、refresh、保存 token 没有通用 ImportError 包装。Request 在固定 transport 源 119 行有定义；其 146–164 构造会真实建立 Session。
8. cached_account 的 import requests 在 hepta_colab.py 1002、try 之外。1004–1015 的 HTTP/解析段异常被 1018–1019 转为 IntegrityError，后续会呈 account_identity，而不是 raw dependency_missing。

上述是可达源码分支与异常边界，不代表本次账户实际走过这些分支。没有读取账户内容或配置来缩小分支。

## backend_construction 标签为什么不能定位到一个 import

manage_colab.py 1364 把 failure_stage 设为 backend_construction，1378–1379 调用完整 Backend；只有构造返回之后的 1383 或 1389 才变成 inventory/readiness。因此该标签包括 authorize、named imports、cached_* 以及所有构造函数，不能证明 authorize 已完成。

1423–1436 先分别处理 AuthFailure 和固定控制错误，最后捕获 BaseException 并产生 BOOTSTRAP_OPERATION_FAILED。safe_bootstrap_failure 的 1273–1284 使用 type(exc).__name__ 精确字符串；ImportError 和 ModuleNotFoundError 归 dependency_missing。它没有保存缺失模块名、异常文本或内部子阶段。普通 ImportError 还可能来自共享库加载而没有可用 ModuleNotFoundError.name。既有 module-only 成功与包 RECORD 完整均不足以排除这些后续可能性。

## 可复核的定位边界

当前可证差异是“模块初始化”与“特定符号解析加后续正常调用”之间的覆盖缺口。固定源码显式定义上述四类，尚无证据证明它们实际缺失。下一事实应来自根线程已获准的正常 filetrace 原终态或日后被单独审阅的安全异常元数据，不应新增一个未经准入的认证、constructor、inventory 或计划重跑。本审阅未派发这些操作。

## 固定来源与已读范围

| 来源 | SHA256 | 本轮已读范围 |
|---|---|---|
| manage_colab.py | 1235eeaae7e373d1fef49b3ce977853757b953842d4a1d5d8312ee3cf36c1964 | 原缓存 1–307、1250–1460 中的构造/导入/异常相关区段；不称 80372 B 全文阅读 |
| authorize_colab.py | 2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9 | 原缓存 1–395 的认证调用、preflight、finally 和元数据查询区段 |
| hepta_colab.py | 491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756 | 930–1027 的 cached_credentials/cached_account |
| colab_cli/client.py | 7081d2c9decbc9a4cafb4ab89202c7e7a644f72bd74a7e846bffce5344839a06 | 恢复完整 11772 B、1–360 行；重建 UTF8 字节与旧 file_info SHA 一致 |
| colab_cli/auth.py | e1afbd014ed5cd660186cb5a7a5016592eca4964500054bbabf3b89f20d7dc74 | 恢复完整 14145 B、1–366 行；逐字身份匹配 |
| google/auth/transport/requests.py | eae46f3e87edce8ff85fb533316dcce7c4ac9cc36e27650a55cbf83b9c91bc86 | 恢复完整 31807 B；本轮详读 1–46、119–170、414、501–645、818–821；不把恢复全文当本轮再次全文审阅 |
| 原 Library 源回执 ZIP | 47fb0a8e15996b38beb6d152c79adde4dc6ce9c77d329b5f45e67da4e494cb6d | 58957 B / 6 成员；仅恢复既有 19 项读取回执 |

