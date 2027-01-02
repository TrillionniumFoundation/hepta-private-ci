# ACT 生产计算桥有限资格控制草案 R0

本包已经给出完整可审控制实现；执行身份仍为 **UNBOUND**。所有源代码构造、恢复、AST 和字节检查都不属于候选资格。没有启动 B3、Rust 测试、原生面板或新的数学算法。disabled workflow 不能直接作为活动工作流发布；entry 在任何依赖准备、官方构建或 native 调用之前拒绝未绑定父像。

## 1. 资格对象与版本边界

科学 Core 是原 79,438 字节，SHA256 为 243e6b8e156c09d95667b3de11500d7ba73d576188a126145e80e0d069ceb174。本轮不修改其数学、数值容差或概率域。R3 hosted-direct 的8633次成功是先前事实，不能替代本轮生产 native-source/B3、静态归档和真实 Rust 调用资格。

当前生产候选恢复使用原23文件R0胶囊095b02d7e6dd90dce74ed092c0882b721d0efab8。重新完整读取该候选后，已确认它原本就定义 owned.GAUSSIAN_MODULES 为两项，并使原Gaussian测试的setUp及循环使用这个专用集合；其ACT五例已经覆盖三模块组合。先前依据旧main父测试9ed756而误判候选存在阻断，是静审来源选择错误，现已纠正。

后续误提议的ec90a700胶囊有24行但只有23个唯一path：同一个Gaussian测试追加两份。因此它是未执行、未晋升的静审拒绝件，不能作为资格输入，也不能称原23源缺少修复。原拒绝件Git身份及纠正记录保留。本控制要求任何row转字典和任何源码写入之前先核完整path唯一且规范，不能让重复行静默覆盖。4 Gaussian与5 ACT注册例仍须全部实际执行。

胶囊仍以历史5be885e8dd2ab7aa4e1e90c202dc28e2cdf5badb记录before像。最终必须对实际晋升后的生产父提交重基，保留 failure49、source-pair 和其他并发导出/注册变化。父commit/tree、完整23文件before/after、最终格式化字节、精确控制提交父像及changed-path集合均须重新固定。根审阅前不得只把UNBOUND布尔值改成true。若届时模块数改变，当前194+2合同也需显式新修订，不能动态放宽为“至少194”。

## 2. 实际调用与有限范围

计划应用调用总数为 **8676 = 8633 raw ACT + 40 typed ACT + 3 typed forecast**。它们不是8676个独立样本。

- 8633 raw：8591成功、39 Core域拒绝、2 ABI extent拒绝、1实际共享allocation alias拒绝。原8630 Core输入与1 alias完全不改。
- 唯一两项ABI转换：原98字节超限输入改为生产1MiB上限加1。只在尾部补0x5c；旧数学Core期望和packed状态不变。source和output分别超限，返回仍为1<<32。
- 25条typed保存请求逐96字节复现；另从真实seed/t1/t64 frame调用只读forecast各一次，再把实际返回的8字节概率各交给5个fee。后者15 ACT计入40，不能再说15个不同forecast。
- 两个原native单元测试函数只编译不另执行；同一语义由完整capture harness实际执行一次。单独 just test 只选4个纯测试和1个注入返回解释器测试。该解释器不调用FFI。
- Python注册测试实际4 Gaussian + 5 ACT，完整verbose身份和Ran/OK数量必须一致。

原下一观察8字节分别是3fe0000000000000、3fdaaaaaaaaaaaac、3f9f0ff4d35661c3。source/model/frame在调用前后完整保留。本轮purpose是DeterministicReplay，没有当前业务owner、采用writer、效果执行或训练。单个真实snapshot仍不自动证明完整历史可达或当前owner认证。

## 3. ABI、拒绝与完整返回

生产入口为 codex_hia_fee_aware_act；共同借用extent是1,048,576字节。Core精确输入32、输出96、work0。raw harness给空work独立真实有界allocation，给所有allocation保存前后32字节redzone。唯一alias是单个104字节allocation中的source[0:32]和output[8:104]；仅使用raw pointer，没有构造重叠Rust引用。

整个96字节返回都必须绑定原32字节输入、实际归档/源SHA及typed来源。p域固定[1/128,127/128]，费用basis points为0、1、5、10、50。动作word K位于[1024,130048]，实际动作为(K-65536)/65536。不得裁剪、偷换为旧RNE converter或声称任意概率域。

返回96才是成功。Core domain为0xffffffff，uncertain为0xfffffffd，算术不变量拒绝为0xfffffffc；ABI extent为1<<32，alias为4<<32，不能折叠成低32位Core码。任何拒绝后的输出变化均拒绝。本固定面板期望uncertain数量是0；注入解释器测试只核语义，不声称找到合法binary64精确tie。

raw和typed都在值断言前落盘完整实际返回。异常时保留原已完成行和原意图；没有返回的意图不能自动算成已进入FFI。现有forecast方法不公开其失败时局部输出，harness准确记null，不能伪造零或重建值。

## 4. 生产构建与仓库门

实际执行原 hia/build.py --hepta-root <完整dc7> --output <独占输出>。完整3546文件由dc7固定Git树逐blob/SHA核对，不能用250文件hosted投影冒充。实际B1/B2/B3必须同515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a。报告必须精确194模块和fd_transfer/fd_sync；ACT与Gaussian独立allocator profile、单一命名导出、calloc/free未定义符号和实际归档SHA都核对。

同源 just fix、just fmt、格式检查、scoped clippy、nextest list及5纯测试不能跳过。list本身会实际编译，不能称零编译；原完整列表中ignored和excluded均留存。只对同一个test ELF做前后hash和JUnit/log身份核对；其完整字节不在包中。两实际raw/typed caller二进制及全部B3产物则完整归档。

本候选没有新增依赖，但Cargo feature/BUILD确有变更。按原AGENTS处理，仍执行真实 bazel-lock-update 与 bazel-lock-check。Cargo.lock及MODULE.bazel.lock受全源码字节守卫。任何格式、fix或lock更新导致的字节变化都在应用面板前拒绝；不能在已启动门内自动接受新代码。当前草案未进行Rust格式/编译，最终绑定前仍需按原工具获得并审阅最终格式化源。

Bazel只允许原两个mod deps lock命令，固定实际9.2.0二进制和独占缓存；不宣称跑过Bazel全库。B3自身执行native编译器的成本另列于原完整报告，不计作ACT应用调用。

## 5. 进程、资源与一次性

17个阶段的字面argv/CPU/AS/FSIZE/wall详见PROTOCOL。每阶段保留原leader的start_ticks/PGID/SID，在WNOWAIT状态下两次完整procfs扫描后才reap；清理只针对该原身份。此机制本身不覆盖逃离session的后代，外围真实systemd cgroup另负责全后代。

外围保留原Id/Description/InvocationID、原pidfd和原cgroup目录fd；成功后观察实际empty，再停止原unit。ControlGroup空字符串不能单独作为closed证据；必须原终态及捕获目录确为空或已删除，无替换路径/新Invocation。不得停止foreign unit。

服务上限12GiB、swap0、4096 tasks、200% CPU、7200秒；内部7185、外围观察7220、最终7250秒。实际聚合CPU不得超过14400秒。所有阶段都零自动retry、零warmup。工作流总240分钟；这些是相互约束的上限，不保证各阶段能同时用满自己的最大值。

冷准备至少60GiB可用、过程保持8GiB可用；Cargo6GiB、target48GiB、native4GiB、Bazel4GiB、resources8GiB和原件512MiB分别封顶。完整B3归档256MiB。上限是实际拒绝条件，不依赖估计压缩率。Python stdlib全清单4096件/192MiB，stream读取前后身份和精确EOF，避免重现先前.a的32MiB截断；冻结和复核两端都使用同一完整命名空间规则。明确排除site/dist packages、bytecode缓存；不声称整个OS映像已认证。

## 6. 保管和权威闭合

所有原source/compiler/工具/stdlib及准备输入在前后检查。所有B3完成产物完整封闭，原caller执行前后再次核全字节。准备或B3失败时也尝试保存实际部分原件，受既定空间和时间限制，不能从expected补造缺件。

collector先保留全部frozen输入和原输出，再形成CLOSED_RAW。collector自身后续终态在外包；Actions上传终态由独立原API证明。任何FAILURE文件、实际stage失败、缺失原件、CRC/SHA差异、未知进程闭合或上传失败都使总体不接受。历史说明文件不使用会触发该守卫的FAILURE basename。

in-job reader只解码原期望与实际buffer/请求/typed provenance，不重跑数学算法或candidate。另一个冻结download reader核原attempt1 run/job、所有必要步骤、artifact API大小与SHA、全ZIP成员和实际service身份，保留完整workflow logs。它不第二次执行数值算法。

外部post-CAS authority由根端真实提交/原run/job记录单独生成，绑定已执行workflow全文pin。它不放在预执行capsule里，避免workflow含manifest SHA而manifest又含workflow SHA的循环身份。

原R3及其失败历史始终保留；此新生产资格不能冒称恢复或重跑旧R3。最终结果只能由原全终态、实际calls、完整artifact和独立读者联合判定。当前全部仍为source-only。
