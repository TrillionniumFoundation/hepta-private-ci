# main554 三后镜像正常验证 V2

状态：SOURCE_ONLY；此包没有启动 Rust、候选、模型、H、GitHub Actions 或普通 ref 写入。根已发布修复父头 a8ccb79679b3dd58e345592cbf9cc65b40abb67e；源码 stage 与实际唯一 marker 发布仍是两个步骤。

## 固定对象

验证完整基线仍为554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。控制 checkout 使用之后的真实 marker 提交，完整 validation checkout 使用原 main554，然后按精确前镜像核对并复制三个后镜像，执行真实 git add。不得将已提交后的 clean checkout 当作格式覆盖。

| 文件 | 后镜像字节 | SHA256 |
|---|---:|---|
| plasticity_owner.rs |19047|17025695025277f0e00b07c72abf3016fef2a93b74b593277232db8fde715d06|
| plasticity_owner_tests.rs |20063|81946947c764b87cd9fbde89730c593d4ba567ba96c18aef7129e80cd49e95aa|
| owner_service_tests.rs |25573|880fcb72f2072cb601a91ff73f009f054701aae81fd4ec9e639904f84691ac85|

完整六前后镜像在不可变组合包7a2c30fb26173bdc6287494f72dbb5b84302905a，128827 B /5dd2b0ab66b3066e6d6292a9ae77833eeaa04a0cd7bb0f28f21aac3f0c406bb6。前两后镜像与原9bb3e080提交逐字相同。新fixture与f5815dd40a596bc6b4b12677ddedfff25b0400b7全文一致，不放宽任何生产权限检查。

原 run53267873539 / job164961418359 始终是FAILED_OR_INCOMPLETE：编译成功，319测试中318通过/1失败，另1跳过，三个新增身份测试通过，FIX/FMT未进入；正常nextest第二次尝试也失败。它不重跑、不改结论。fixture原错误枚举和umask未打印，权限因果结论仍按源码前件说明。根正常Git compare为33add/13del；源difflib的34add/14del只是对齐不同，两者前后字节相同。

## 继承原控制器

RUN_VALIDATION.py、validation_io.py、validation_process.py 三件与84857f9dc067dd3004e2fee1f33259e8679c0f35完全原字。控制器按cfg.changes遍历复制/暂存/拍摄目标，名称集合与postimage数组均由配置生成，没有固定两个目标的执行限制。第三个文件只增加有界文件读/留存，不增子进程调用数。原128命令硬帽、git配置、异常/首错/次错、group kill/reap与父死亡约束未改。

原代码的STAGE_TWO_FILES命令标签、成功scope字符串two frozen edits是继承的描述缺陷；为保持根要求的已审控制器原字，本版不将它们当作实际文件数量或资格范围。V2 config已明确这点；真实范围以三个cfg.changes、每次targets/changed_paths、索引、全diff、tested_source_pins和三前后镜像为准，最终审阅不得照抄旧two字符串声称只覆盖两件。原schema.v1是保持兼容的格式版本，真实运行身份来自V2唯一operation/marker/path。

## 唯一新入口与发布

分支仍research/ndu-production-binding-282018-r399-v1。新workflow是.github/workflows/main554-plasticity-identity-282018-v2.yml；只接受该分支精确V2 marker路径push和run_attempt=1。无workflow_dispatch、schedule或自动重投。contents:read、原四个固定action SHA、Rust1.96/just1.51/nextest0.9.103全部不变。concurrency group、结果目录和artifact名均带v2，cancel-in-progress=false。

先从a8ccb79679b3dd58e345592cbf9cc65b40abb67e通过根的真实CAS分阶段加入控制源码、配置、模板、合同和workflow，stage不写LAUNCH_282018_v2.json，因此不会启动该job。完整源码回读并接受后，根仅把模板source_commit填为最后已接受的实际stage提交，另建只新增精确marker的单父提交。控制器实际核event.before、sole parent、only changed path、父中marker不存在、源/config/workflow pins。模板null不是有效启动请求。

## 正常门与预算

在validation/codex-rs固定运行：

1. just test --locked -p codex-hepta-learning-artifacts，1800秒。
2. 仅TEST完整成功后just fix --locked -p codex-hepta-learning-artifacts，480秒。
3. 仅FIX完整成功后just fmt，120秒；不传--all，不允许No changed files need formatting。
4. FIX或FMT之后不重跑TEST；记录tested与final source各自原字，不把格式后字节自动冒称原测试输入。

原nextest retries=1保持，其真实首试/重试和JUnit保留；不做whole-command重试。固定工作墙钟2400秒从job首step开始，step42分钟、job45分钟不变。进程AS8GiB、磁盘16GiB门、外流总32MiB、证据总64MiB、final预留2MiB、cleanup5秒、final retention grace30秒全部原值；AS是逐进程上限而非aggregate cgroup保证。不得为了通过放宽资源。

每个phase前后保HEAD/tree、完整index及行、status、cached/unstaged/total二进制diff、24个原build input、三个目标原字和pins；TEST前后严格同字。首错、非零状态、stream/evidence超限、source漂移或留存失败均阻止后继phase。失败尽力保存FAILURE_AFTER、原JUnit和原前缀；没有足够资料时保FAILED_OR_INCOMPLETE，不提升成功。外层完整CLI双流与原JUnit不等于每个内部成功child原双流。

## 已完成的静态核对

本地407da8退出0：三个Python仅ast.parse，YAML只BaseLoader，六源pins、三目标manifest、原commands/resources/build inputs/helpers、marker/request连接均通过。没有import控制器、Rust/CI/模型执行。第一静态源生成的目录替换计数5而真实4被拒，未产生source或dispatch；首次大参数AST请求在CreateProcess前被系统Argument list too long拒绝，随后只缩小纯静态载荷，控制源/配置/workflow原字不变。两次原失败范围均在本包保留。

唯一实际验收仍要求根收齐新run/job/steps、全部原artifact/RESULT/双EOF、三phase真实返回、各source前后/全diff和retention状态。此SOURCE_ONLY包没有提供或暗示Rust通过。
