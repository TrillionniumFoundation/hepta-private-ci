# Durable drain 失败夹具的最小修正

状态：SOURCE_ONLY，Rust 编译、测试、fix、fmt 均未在本修复上执行。原 run 53267873539 / job 164961418359 的失败完整保留；不 rerun 该工作流。只改一个既有 Unix 测试函数，34 行增加、14 行删除，生产代码与原四项身份绑定不变。

## 已观察事实与证据限制

原 JUnit 精确文件 76990 B，SHA256 fa1b332cfe13a19ed1be4bf5d68ba6c6b58d3fb36b8bc8980dfb06d56662f713。该测试首次与 nextest 正常 retries=1 的第二次尝试都在 owner_service_tests.rs:335 的精确 IdentityConflict 断言失败。原日志没有打印实际错误枚举、文件 mode 或 umask；不能宣称旧 CI 已直接观察到 PathBoundary 或0644。本包保留原错误原文及保存数据提取回包，不把静态推断改写成旧运行事实。根已有209件完整原实际归档，本包不代替它。

## 确定的源码缺口

原测试用 fs::write 新建 writer/DRAIN.v1。标准文件新建权限默认为0666再由进程umask移除位；没有显式满足 owner 私有权限前件。若 umask=022，文件为0644，即使内容是预期的 malformed bytes，也会在 owner_file_metadata 的 mode & 0077 检查返回 PathBoundary，先于内容不匹配的 IdentityConflict。

实际调用链逐项为：

1. service.begin_drain_durable 先 begin_shutdown，将 draining 设为true。
2. host.persist_durable_drain 使用受信 root 相对路径解析，再调用 write_create_only_or_exact。
3. 文件已存在时进入 open_small_record → open_owner_file → owner_file_metadata；regular/nlink1/无group-other权限在读取和内容相等比较前检查。
4. 只有通过这些文件前件，existing != expected 才返回 IdentityConflict；service 的 From<ArtifactOwnerHostError> 保持 Host 原枚举。
5. reopen 的 has_durable_drain 同样先经过 read_small_record 的权限检查，再将非精确内容转 IdentityConflict。

原权限 guard 正确；缺口在要验证 malformed-content 分支的测试夹具没有建立合法权限前件。storage 相对路径解析未修改；它不把最终文件自动改为私有。

## 窄修

只在本既有 cfg(unix) 测试内部引入 Write 和 OpenOptionsExt，使用 create_new(true)、write(true)、mode(0600)，写入完全相同的 incomplete drain record 字节，sync_all 后关闭文件。此创建规则与 owner_host 的真实写入器及现有 recovery-reader 测试相同；不更改进程 umask，不chmod共享路径，不覆盖已有文件，不加权限豁免。

两处原断言仍精确匹配 Host(IdentityConflict)，draining=true、ready=false 原后态断言不变。仅先保存原Result再在断言失败时输出 Debug，因此下一次真实失败会显示实际枚举，或意外成功的真实返回。没有放宽为 is_err、跳过测试或把权限错误重新分类。

现有 owner_artifact_recovery_reader_rejects_link_and_permission_substitution 对0644明确要求 PathBoundary；本修复不改变其目标，也不再添加同实现镜像测试。

## 精确版本接合

原 main 为554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。已正常只读观察生产分支头2df7c3160793a92ee18eb9f603ca69974868a36f，并在该固定提交全文读取待改文件：Git blob9f45ad4f3ebd0d0768c21463fb976eeb0262a612，与 main 原件逐字相同，24945 B /00bd816607fda2623c9a68b112f214e963efb68ae4bc832f5dea2dc638d5b52b。修改后25573 B /880fcb72f2072cb601a91ff73f009f054701aae81fd4ec9e639904f84691ac85。发布仍需根对真实当前父头作CAS，不能把本观察当持续冻结。

已完整审读测试文件706行、drain模块，以及所列调用路径/错误转换/安全读取器/原权限回归；没有声称全文语义审过2664行owner_host或全仓。

## 正常验证后继

后继V2应在完整main554隔离checkout上，将原已审plasticity_owner.rs、plasticity_owner_tests.rs与此owner_service_tests.rs三个精确后镜像形成真实暂存差分。保留原 Cargo.lock、nextest retries=1、just test --locked -p codex-hepta-learning-artifacts → just fix --locked -p codex-hepta-learning-artifacts → just fmt。TEST不通过则不进入后续；FIX/FMT后不重跑TEST。另立新的路径、operation、marker与workflow，先源码阶段后唯一marker；本包0启动、0普通ref。Rust语法/格式是否通过须由该真实门报告，本包未声称formatted或测试通过。

参数注释：新增 .write(true)、.create_new(true)、.mode(0600) 的唯一非self参数名分别与方法名相同，符合本仓 argument_comment_lint 的明示豁免；没有新增不透明位置参数。
