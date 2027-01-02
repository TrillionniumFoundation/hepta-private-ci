# Gaussian one-edit 原生桥接 R0：冻结源码与未执行范围

## 当前结果

本目录是 19 路径的独立源码候选：14 个完整父像与 5 个新文件。固定生产基线为
9629782fc3ce9789cb99f8b22e3b6716d94f2b26，Codex 树为
09685eb4dd9406292e68cfda8b061de6a141f94c，HIA 树为
d2e0f1d646680c15a41f6870e1d846a54d853a69。这一基线保留 Current120 和已晋升的 failure-terminal Gaussian 生产源。

独立文本冻结器实际退出 0：96 项字节、父像、组合路径、旧字段与新 feature 检查。
六个 Python 候选只做 AST 语法解析，未导入、调用它们。Rust formatter、Clippy、编译、
测试、官方 HIA parser、B3、VM、native、worker、owner adoption 和 CI dispatch 全部为 0。

数值 Core 只复制到正式模块位置，没有重新生成或改写：
62,809 B；SHA256 6f6b4d84bd01bfda69a81ae510f16760b555b2dd39d61cce921502df711053c4；
Git 44e83c6b1d1ce78e4edf05e9810537a7901f6cf3。
原程序名、27 函数、170 块、1,064 条赋值指令均保留；这些只是源码文本核对。
78-call hosted-direct 研究门由原独立任务负责，成绩不转移到这个正式静态链接候选。

## 完整父像与组合依赖

原 source-pair 六源胶囊为 c314a0e515e33a55421e07892d43f50fa964436f；
root 的 typed-prior 七源 R0 胶囊为 7c2377333f478e62be3000c8146fd11a68a85abc。
两个原件均保留在 prerequisites，逐字核对三份 typed 父像等于 source-pair 候选。
本候选 Neuron lib.rs 以 root 七源末态为父；其余 13 个修改文件均以固定生产树为父。
根七源原件没有被覆盖，新的 lib.rs 接线是本独立增量。

三层的前瞻组合共 28 路径、17 份真实生产父像及 11 个原生产树不存在的新路径。
PROSPECTIVE_COMBINED_SOURCE_R0.json 保存全部完整文件。这仍是候选组合：
source-pair 原 CI 的实际 fmt_final 尚未取得；取得后须逐字重基，不能以本次源码一致性
替代原 CI 末态，不能宣称当前 main 已含这些源码。

并行 ACT 候选未加入本包。它与这里的 Cargo、utility/build.rs、lib.rs、owned helpers、
consumer/role/toolchain 注册有交集。后继选取 ACT 时须逐项三方合并，保留其独立 profile、
source pin 与 feature；不得用本包整文件覆盖。当前本包只把 193 纯模块变为 194，原两个
platform components 完全相同；不预报合并 ACT 后的实际模块数。

## API 与保管

独立 Neuron feature 为 gaussian-prior-migration-native，utility feature 为
gaussian-prior-migration。default 与普通 hia-native 完整 feature 内容不变；
没有新的外部依赖，也没有改写原 Cargo.lock 或 MODULE.bazel.lock。

GaussianPriorMigrationRequestV1::execute_local_prior_migration_native 只调用一次固定
codex_hia_gaussian_prior_migration 静态符号。输入 21,072 B、输出 17,648 B、work 0。
返回的私有字段 attempt 保存原 typed request 全文、完整 output_before/output_after、
原 Result<u32, NativeAbiError>、完整 typed result、固定源 SHA、实际链接 archive SHA
及本地 elapsed_nanos。公开 getter 不授予业务权限，也不提供调用者构造正常返回凭据的入口。

elapsed 只覆盖该方法内的 request 克隆、输出分配、原生调用、解码及保留。
capture_numeric 在此前准备模型/状态的工作不在该时间中；worker 准备、CPU、RSS、
外部调用、货币和恢复成本均没有被测量，不记为零。正常返回与模型采用、lease、取消、
deadline、journal currentness 是不同事实。

输出最初是完整 0xa5 哨兵；只有精确返回长度 17,648 才调用 root 原 decode_output。
非成功返回若改过任何输出字节，给出 OutputChangedOnRefusal，仍保留全部 raw status
及完整输出。未知返回值保持 Native，不映射成已知正常拒绝。

| 原调用结果 | typed 分类 |
| --- | --- |
| InvalidRequest，即固定 f0 的 0xffffffff | Core::Structure |
| InvalidResult(0xfffffffd) | Core::Numeric |
| InvalidResult(0xfffffffc) | Core::Compatibility |
| 其他 NativeAbiError 或非完整成功长度 | Native，保留原值 |
| 完整长度但 header、模型、generation、clock 或 frame 绑定失败 | Output |
| 非成功返回且输出有写入 | OutputChangedOnRefusal |

三个 Core 家族只是固定数值图的正常返回语义，不证明外部请求、模型历史或 owner 权限。
allocator NULL、trap、进程崩溃、未 wait、调用者取消不进入这个正常返回 enum。
本接口没有故障结算或自动重派；未来采用必须接独立 worker 和原 journal admission。

## 正式闭集

新增 gaussian_prior_migration_allocator_profile 必须明确等于 libc-calloc-free-v1，
并独立绑定 exact borrowed-buffers-u32-v1。Python builder 与 Cargo helper 都固定完整
Core SHA；报告、receipt、锁、源、helper、B1/B2/B3、object、archive 原校验链保留。
选择 seed-only 明确拒绝。

named ET_REL admission 只多接受这个单一符号。七个 section、唯一定义符号、
calloc/free 两个导入、CALL rel32 relocation、原 raw/named text 等价条件不变；
旧六节非 owned 路径没有放宽。source bound 是六个 buffer.new，显式峰值 payload
56,080 B，包含两个模型、旧 frame、header、candidate frame 和 scratch；不把它当 RSS，
work 0 也不代表无分配。

独立 consumer route 严格核 feature closure、固定 helper 名、cfg 和调用位置。
原 Gaussian 两条 route 保留；原注册测试仅将其两模块测试域明确限定到
GAUSSIAN_MODULES，原断言和期望 feature 未删除。

## 新用例与后续门

新增四个 Rust tests。其中两个实际原生用例计划共九次调用：

- 三个原 seed/t1/t64 frame，各做 fresh/replay 两次：六个正常调用，比较完整回复与重复
  结果、原 request、typed binding、原链接 archive 身份。
- 三个完整 typed 请求分别携带非 finite model node、错误 mass sum、错误原 prior_sum：
  三次明确 Core 拒绝，要求原 complete output 不变和原返回值正确。

另外两个测试只检查 Rust 状态解释与拒绝前写入识别，明确使用合成状态/shape-only 数据，
不冒充真实 native 回执。九次真实调用现在均未执行。
正向 Rust 用例不使用独立 word oracle，故即使通过也不能宣称全数值迁移准确；
正式资格需要另绑定完整输出数值参考。root 七源的四个纯 codec 和两个原 journal 结构例、
source-pair 四例也须在实际组合源按必要范围列入后继门，不能沿用未执行结果。

新增五个 Python 注册用例覆盖独立 profile/B3、原与新 route 的 feature 组合、
错 feature/helper、default/普通 native 隐式启用、旧/交叉 link helper。
它们同样未执行。使用的 model/seed/t1/t64 四个原 compile-time fixtures 已在原
Neuron BUILD.bazel compile_data 中；没有重造 fixture 或假定它们有新迁移结果。

根 AGENTS.md（Git faa57cc0db48123e1011f1eb47692cd3bbbcfc3a）适用，
相关 hia/Neuron/utility 路径没有额外 AGENTS。依 root 本轮明确 source-only 指令，
fmt/fix、Bazel lock update、B3 和 tests 均留待受审独立门。Cargo.toml 改动需在该门用
原 just bazel-lock-update 生成/核对真实锁结果，不能手工推定无漂移。所有 formatter/fix
末态须完整冻结与审阅；若 helper 身份改变，必须重建对应正式产物，不能沿旧 receipt。

不存在已经创建的 execution request、CI ref 或自动触发入口。
