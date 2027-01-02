# HIA App 本地标量 r4：可复跑的生成与解释执行资格

r4 是新的生成器、探针和实际执行，不是丢失 r3 原件的还原。r3 的两份 RESULT、生成器和探针在环境恢复后均确认缺席，历史观察边界保留。本交付保存 r4 全部原输入、源、生成物、真实 javac/Java stdout/stderr、原 Core 执行报告和结果。

## 实际结果

qualification-r1/RESULT.json：103063 B，SHA256 d6efeee770b6b12a7d918c68db8ad85fbc59e7dbf552fc7d9fe0d604c3c33358。

- 12 个正式程序、26 次原 execute_program 与实际 Java VM 的逐例对照通过；比较返回值、Core SHA 和步骤数。
- 11 个运行时预期拒绝，包括 u8/u32/u64 范围、参数数量、规范十进制、预算上限和改变的 Core。
- 8 个原正式编译器/profile 拒绝：7 参数、65 操作、入口参数不符、重复 SSA、有副作用的 checked 算术、有符号入口、两个块和无定义返回。
- 6 个保持原 Core SHA 的错误 Java 表均被独立映射检查器拒绝：opcode、左右操作数、常量、返回 SSA、未使用参数的位宽、额外 Java 类体。
- 请求选择 ABI：3 次正例、4 次拒绝。它选择原样 UTF-8 测试请求行，明确不是生产 TaskIntent/session 执行。

全部使用真实本地 JDK 21 编译器模块与 Java VM，phone_calls=0。没有 Android DEX、机器码加载、NPU 推理、产品任务或手机执行。

## Core 到指令表的独立核查

source/prepare_app_scalar_r4.py 首先使用冻结原 assemble_program、verify_program 与 Android scalar emitter。正式输入固定于 TrillionniumFoundation/Hepta @ d5d9b688768c22c5e19cb7756da96386085afb51。原源码闭包和原 r2 helper 均按原 manifest、SHA 和 Git blob 验证；实际加载的 hepta 模块路径必须来自该闭包。

生成器只在原 Android scalar profile 通过后产生 Java。原范围不扩大：Core v8、一个函数和块、0–6 个 u8/u32/u64 参数、一个无符号结果、无 effects、至多 64 个 const/add/sub/mul 操作。

独立 source/mapping_audit_r4.py 不信任生成器另写的 JSON 说法，而是解析整个实际生成的 Java 构造模板并核对：

1. 入口参数身份、顺序和各自位宽。原 hia_program.py 要求入口块参数完全等于函数签名；原 runtime 从该签名绑定参数。
2. 每个输出 SSA 对应唯一、顺序固定的槽位，每个操作恰好有一项表记录。
3. 实际 opcode、常量的完整 uint64 bit pattern、有序左右操作数及其定义先后。
4. 精确返回的 SSA 值和位宽；不假定返回最后一个槽位。
5. Java 类只含闭合模板，没有额外执行体。

检查器不复用生成器的 slots 字典；它通过实际表中的槽号回读 Core 的值名后比较有序 operands。独立差分另覆盖反向参数命名、有序减法、返回较早 SSA、混合参数位宽、64 操作，以及无符号回绕。各程序的 MAPPING-AUDIT.json 与原 Core 执行报告均保留。

SHA 只用于身份绑定，不能代替这些关系检查。以上是此有限配置的映射审计和逐例差分，不是整个语言、所有程序或 Java/ARM 后端的一般性 refinement 证明。

## 真正执行与 typed owner 的边界

HiaScalarInterpreter 在 Java 调用时执行固定生成表；相同 A 程序接收参数 0/1，实际返回 0/1，预算随之改变。B/C 程序返回 1/0。生成阶段不执行程序、不选择预算，生成类没有 BUDGET_ID。原 emitter 的 ARM64 program.o 已生成并保留，但未加载或执行。

HiaRuntimeBudgetAdmission 和 HiaRuntimeTaskAdmission 保留已审 r3 源字节。这两类需要实际产品类依赖，未纳入本轮 javac 成功范围。它们接收真实 UI 的 GeneralAppBudget、实际所选安装、完整原 OWNER/已批准请求数组；HIA 结果只能在既有上限/请求中选择，再交原 Session.start、原 attempt 和原 permission preparation。它们不创建虚拟屏 owner，不续期，不增加工具权限，不自动重试。

实际 MainActivity 调用点尚未接入。现有 032 UI 只证明单个 OWNER 输入，不能把假设的多请求批准数组称为已有界面；真实 UI 当前只能提供 singleton。原请求选择必须在原 owner-specific attempt/permission 构造之前完成。

原 032 JAR 为 hepta-032-classes.jar，8368658 B / 185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378。此 JAR、Android SDK 不在本包，本轮未使用它们，也未用 stub 替代生产消费者。一般 App 与 HTP316 Notes 的 NotallyOwnerGrammar、316 权重 ABI、事件 admission/deadline/cleanup 保持不同消费者；标量选择不等于 foundation model 或模型理解。

## 复跑

包内 dependencies/hepta-hia-budget-causal-r2.tar.xz 是原 Library 归档的原字节，129744 B / b63757ba50f938b0697e5d0a32d4a1a9544f1e14cdba83c029353a38f57f245b。它提供冻结正式源码与原依赖，不能用最新分支替换。

先将该依赖解压到新的依赖目录，然后运行：

    python3 -B tests/qualify_r4.py \
      --r2-root <依赖目录>/hepta-hia-budget-causal-r2 \
      --java <实际JDK21>/bin/java \
      --output <新的结果目录>

结果目录必须不存在；不要覆盖 qualification-r1。本轮 javac 通过 java -m jdk.compiler/com.sun.tools.javac.Main 调用，使用 -Xlint:all -Werror；这不代表 Android --release 8 / DEX 构建通过。

原结果中的绝对临时路径是实际执行记录；归档内文件位于对应相对路径。DELIVERY-MANIFEST.json 给出每项原件的尺寸与 SHA。SOURCE-MANIFEST.json 区分新 r4 源与未改的 r3 Java 源。原 H/手机构建 UNKNOWN 未重派，所有生产资格标志保持 false。
