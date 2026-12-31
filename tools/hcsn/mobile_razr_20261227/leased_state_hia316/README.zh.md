# HIA316 原生数值闸门与 R2 状态拥有者接入

本目录闭合了“316 维新状态拥有者尚未接入可编译原生 HIA 数值闸门”的组件缺口。交付包含真实 HIA Core、固定编译器清单、Android JNI、强制使用闸门的 Java 状态拥有者，以及源文件绑定的构建与回归证据。

**当前状态：原生组件已构建；没有接管手机任务或启用运行配置。** 手机操作次数为 0，Android 端执行仍未验证。真实工作流的 Authority、任务消费者和生命周期接线仍待完成。本组件不提供 app 操作策略，也不证明 foundation model 泛化或新 stem 的 NPU 可用性。

## 生产变更

source/org/trillionnium/hepta/local/GeneralAppLeasedStemState.java 从冻结 R2 出发，仅加入必需的数值闸门：

- 生产 attach 必须取得确切 LeasedStemHiaGate 对象，并验证已加载代码身份和原工作线程。通用 TensorFence 仅存在于私有测试接缝。
- 候选输入与父状态在模型计算前经过闸门；新状态、71 维特征、原始读出和独立手机读出在计算后经过闸门。
- 已独立验收的回执输入及父状态在回执计算前经过闸门；返回结果全部合格后才进入原有提交锁。
- 原 Authority 接口、派发与回执证据字段、任务身份、精确事件推进、去重与退休记录保持不变。
- 只有“被选候选 + 同一实际派发的独立验收回执”一起原子提交。选择、派发返回、数值计算成功都不单独提交状态。

冻结 R2 源 SHA-256 为 239fe0ff1eb8d3d9fae2a54b24749afc0aff90b3cf0a94b0834e0027cc7d2a9e。新源 SHA-256 为 d1a50ddb790946f0719ee16c61f01f69cdbdcb488c44c699633bfec17b6bfb1c。精确差异见 qualification/STATE-OWNER.patch。

此前未编译的 staging 版本另外改动了 DispatchEvidence 的时间语义。本次保留冻结 R2 的 invokedAt 契约，没有带入该独立变更。

## 数值 ABI

所有值按 IEEE 754 binary64、小端顺序传入，最大缓冲区 2,528 字节。HIA 程序先验证种类与确切长度，再进行有界字节读取。它通过整数位运算检查 F64 表示，不执行模型 dense 运算，不签发工具权限。

| kind | 张量 | 必须满足的规则 |
| --- | --- | --- |
| 0 | 32 维中性候选输入 | 全部有限且在 [0,1]；第 0 项必须是位精确 +0；第 31 项必须是 1 |
| 1 | 316 维状态 | 全部有限且在 [-1e-12, 1+1e-12]，与冻结 R2 相同 |
| 2 | 28 维原始读出 | 全部有限 |
| 3 | 28 维独立手机读出 | 全部有限 |
| 4 | 71 维特征 | 全部有限 |
| 5 | 32 维已验证回执输入 | 第 0 项必须为 +1 或 -1；其余项必须是位精确 +0 |

状态 coreId、cursor、physicalTime、receipt、receiptCursor 及精确推进关系仍由原 Java 状态拥有者验证。HIA 数值成功不替代这些检查。

LeasedStemHiaGate 加载前验证库文件 SHA-256，每次调用验证实际已加载 HIA 程序字节。JNI 负责有界数组搬运和状态码传递；数值判断位于真实 HIA 编译产物中。

## 实际验证结果

报告保留原始 ai395 路径、输入哈希、实际命令和退出码。

| 验证 | 结果与边界 |
| --- | --- |
| HIA Core 验证及 AArch64 直接生成 | 通过；固定 Hepta 632c7a928a762b2de842fed56f4d658ad07ff675 |
| 固定编译器闭包 | 119 个文件逐一验证；清单在 native/compiler-sources.json |
| 从已发布 Core 独立重建 | 通过；AArch64 对象与合格字节完全相同 |
| Android API 31 JNI 链接 | 通过；库 SHA 与固定 Java 加载器一致 |
| Java 8 与 Android bootclasspath 编译 | 均通过 |
| D8 Android DEX 编译 | 通过；27,632 字节；测试端口不进入组件 |
| 实际 x86 原生 HIA 边界检查 | 1,655 项通过 |
| 实际状态拥有者 + 原生 HIA host 契约检查 | 149 项通过，46 个负控；冻结 R2 原始 82 项逐项保留 |
| Android 实际加载与手机任务 | 尚未执行 |

Host 契约测试运行真实状态拥有者和真实编译的 HIA。Dense 运算、工作流 Authority 与受控时间来自明确隔离的测试端口。因此这 149 项不代表 GPU/NPU 性能、手机生命周期或真实 app 效果验证。

新增负控在候选输入、返回状态、特征、两组读出、回执输入与回执返回结果处注入受控非有限值，由实际 HIA 拒绝。测试检查原状态精确摘要、cursor 和 commitCount 未改变；回执边界失败按原契约退休。另验证位精确正零、状态容差外一个 ULP 的拒绝，以及缺少确切生产闸门的拒绝。

| 产物 | SHA-256 |
| --- | --- |
| HIA Core | 8c4440202770c65f3bfa38f2eeb2054a5eefd6a40cbdb4bf3cb4cccdcae21b6e |
| AArch64 对象 | bdcbc66b88028b0714769b045b980a60564c0172e0646e2a280fe9971ccaa19b |
| Android JNI 库 | 3bd6d71f607ff5fa3a66b1332ef7c2675a9ba6fcec299062ab1a8e959ac9fa96 |
| 已链接 HIA 代码预期值 | cb5c756fca80149844093de0ffaa65fb1c8e706c2d15bcb9ecedb3e65db884ad |
| 状态拥有者与闸门 JAR | 7115ee95647a12a4f49aeaf1f201babdb5cd035f93e92fa99dd2c9d05ace0850 |
| Android DEX | 148f720176a2e7ef759cf62028bb529754414b0b66119653edecc091a4270ec1 |

## 复现

独立生成原生 HIA 对象：

~~~sh
python3 native/build_from_core.py \
  --compiler /path/to/pinned/Hepta \
  --out /tmp/hia316-native-new \
  --host-reference
~~~

输出目录必须不存在。脚本在导入编译器前验证 119 个确切依赖，再验证 Core 规范字节。默认生成 AArch64 对象；host-reference 另生成 x86 host 参考库，需对应 host 工具链和 ld。对象哈希必须与已验证字节一致。

Android JNI 源和链接脚本位于 native/hia316_jni.c 与 native/hia_text.ld。确切编译参数及输入记录在 qualification/RESULT.json 与 qualification/HANDOFF.json。Android JNI 构建和 host JNI 测试按各自目标平台分别记录。

完整接入构建及 149 项回归的原始脚本保留在 qualification/build_native_integration.py。它使用 ai395 上固定 SHA 的 R2 源、backend JAR、原始 app JAR、模型负载、手机读出、JDK、Android API 和 HIA 编译器闭包。复现命令：

~~~sh
python3 qualification/build_native_integration.py --out /tmp/hia316-integration-new
~~~

tests/ 中的 host JNI 与测试工厂端口仅用于 qualification，不能打入生产 JAR/APK。生产组件仅含 GeneralAppLeasedStemState、LeasedStemHiaGate 及其内部类。

DEX 最终验证脚本和报告保留成功运行的具体目录。最早尝试引用的 candidate010 工具链已不存在；成功验证使用仍可用的 candidate013 D8，未改变组件源或放宽验证条件。

## 接入边界与剩余工作

本次没有修改 current022、部署库或 APK、改变手机配置或发送手机输入。

后续原工作流需要实现真实 Authority：当前任务、观察、候选角色、选择、实际派发对象、实际回读和未执行证明必须来自同一活跃工作流。原始 Notes 工作流应消费独立的 316-F64 状态拥有者，绑定确切 GLES shared-lease 生命周期；原有 64-F32 LocalInference 消费者不能直接承接新状态。

随后需在签名 APK 中加入确切 JNI 库与新组件，完成实际 Android 加载代码校验，再由原任务控制者在后台虚拟屏幕验证真实 app 效果、取消、截止时间与资源释放。上述步骤完成前，live_authority_implemented、runtime_profile_adopted 和 android_executed 均保持 false。
