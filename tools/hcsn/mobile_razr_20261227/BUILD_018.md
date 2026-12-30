# 018 公开重建与 HOST 资格

本配方只写入调用者指定的新输出目录，不签名、不安装、不访问手机。生产冻结、公开源码、公开增量 JAR 和 ARM64 JNI 的 SHA256 分开记录。

- 冻结 018：`2a4e2df60b8205a6cbb22a117a8588eb2f34454326a27d29d131c7fdb61d1889`。
- 最终 JAR：8122781 B，`3ecdd3bcb73614e482ab0879d7ccc2556cc3ba56a0c7f544563b74480f18bcdf`。
- 017 父 JAR：8060403 B，`c0eaf9e87833c9d796aa6a18723d4694fd2a1dcb1b86b4fa2752a53e096d120f`。
- 双模式 JNI：85352 B，`05cec491f47f9ea0b40090825d9560ce8dd1ac8ecb1d8176593d54356955a922`。
- 自有 checkpoint：16432 B，`cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced`。

完整摘要及统计在 [ARTIFACTS_018.json](ARTIFACTS_018.json)。构建机器的绝对路径不是公共接口；以下变量应指向调用者已经合法取得并满足摘要的原输入。

## 依赖

使用 [BUILD_INPUTS_018.json](BUILD_INPUTS_018.json) 固定的 Java / javac、Android API JAR 和编译依赖。本轮验证使用 canonical 013 工具链，未依赖已清理的 012 重复副本。Android JSON HOST fixture 必须为：

```text
1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b
```

NPU 原生编译需要原 NDK r26c LLVM prebuilt、两份 shared CRT object 及 QNN 2.37 headers；HOST C 测试还需原 JNI header。每份外部 header / 工具的摘要在 [NATIVE_INPUTS_018.json](NATIVE_INPUTS_018.json)。这些 SDK 文件不随本目录分发，也没有通过该配方自动下载。

整个 App 的 64 个已列明缺源 class 仍来自固定父 JAR，因此这里是**受约束的增量重建**。生成资源、DEX、最终 APK、私有 SDK payload 和签名还需要原构建环境；本公开入口不声称仅靠此目录即可构建或发布完整 APK。原完整 APK 构建器与输入清单的摘要作为 lineage 留在 ARTIFACTS_018 中。

## 核对源码

从仓库根目录运行：

```bash
python3 -B tools/hcsn/mobile_razr_20261227/tools/018/verify_sources.py
```

该检查核对所有公开文件、65 份自有 Java、三个已声明 EOF 规范化，以及缺源限制。它不会把 manifest 当成缺失 Java 的替代品。

## 重建整个 JAR

```bash
python3 -B tools/hcsn/mobile_razr_20261227/tools/018/rebuild_jar.py \
  --base-jar "$HEPTA_PARENT017_JAR" \
  --java-home "$HEPTA_JAVA_HOME" \
  --deps-dir "$HEPTA_COMPILER_DEPS" \
  --out "$HEPTA_OUTPUT/018-jar"
```

输出目录必须尚不存在。配方按五个实际来源分别编译：Flight、JD、Notes/UI、显式 NPU 模式、原 permission RESULT 接合。Flight 使用原始 `-source 8 -target 8 -g`；其他组件沿用原 `--release 8`、禁止隐式源码编译的命令。终态 helper 编译前先生成固定桥接 class。

两处 ASM 工具核对原像与目标摘要。所有生成 class 都按明确白名单和预期摘要选入，未选入的编译输出不得覆盖父类。最终检查包括：

- 2739 个 class，36 个新增 / 变更条目，2703 个父条目字节相同；
- 64 个已列明缺源 class 字节相同；
- 原非 private 成员签名和 flags 保持，零 ABI 豁免；
- 113 个旧 synthetic accessor 的 owner、名称、descriptor、flags、指令与异常表保持，引用闭合；
- 578 个旧 lambda 的名称、flags、代码及实际调用 / bootstrap 引用保持，零改号；
- 最终 JAR 的大小及完整 SHA256 必须与上述冻结产物相同。

公开配方开发中，首轮错误地统一了 Flight 编译参数，第二轮误用了 017 的“四处 lambda 改号”校验。这两次拒绝均保留在发布工作记录；随后只修正公开配方及其版本化校验，未修改生产源码、目标 class 摘要或冻结产物。最终 r3 通过。

## 重建 ARM64 双入口 JNI

```bash
python3 -B tools/hcsn/mobile_razr_20261227/native/qnn/build_arm64.py \
  --toolchain "$HEPTA_NDK_LLVM_PREBUILT" \
  --crt-dir "$HEPTA_SHARED_CRT" \
  --qnn-include "$HEPTA_QNN_HEADERS" \
  --out "$HEPTA_OUTPUT/018-arm64"
```

该命令按原生产参数编译，核对整个输出 SHA256、ARM64 shared ELF、无 interpreter、四个 16 KiB LOAD 对齐和精确 8 个导出入口。结果必须与冻结的唯一双模式 JNI 库逐字节相同。它不会加载输出库或运行 QNN。

自有 HIA 程序与生成器在 `native/hia/` 保持既有来源。本次公开发布未重新运行 HIA 外部编译器；未将其历史资格累加到新的 018 结果。

## 运行公开 Java HOST 子集

```bash
python3 -B tools/hcsn/mobile_razr_20261227/qualification/018/run.py \
  --jar "$HEPTA_FINAL018_JAR" \
  --base-jar "$HEPTA_PARENT017_JAR" \
  --java-home "$HEPTA_JAVA_HOME" \
  --deps-dir "$HEPTA_COMPILER_DEPS" \
  --aosp-json-jar "$HEPTA_AOSP_JSON_FIXTURE" \
  --qnn-include "$HEPTA_QNN_HEADERS" \
  --jni-header "$HEPTA_JNI_HEADER" \
  --out "$HEPTA_OUTPUT/018-public-java"
```

默认运行 626 项当前检查及 59 项旧 Flight 对照。各组独立编译自己的 HOST Android 端口；生产 class 不被测试 class 遮蔽。正常 runtime 组记录 class load 来源并要求来自实际最终 JAR。Flight 的 60 项方法边界检查通过固定工具显式接入 Binder、guard 和 effect 端口，其 28 项计时测试直接加载最终 JAR。

JNI transport 是公开的 HOST 测试库，QNN callback 与 artifact snapshot 为合成夹具；两个 C 生成的格式样本来自实际 C 格式函数，但没有执行 QNN。HIA 的真实原生 tensor gate 也没有由这些 Java 测试执行。结果不能用于宣称 Android App 的后台业务已完成。

Notes 原测试使用 `checks` 数组；公共聚合器逐行检查 pass 并计数，不修改测试函数。所有编译命令使用本输出目录内的独立 TMPDIR，避免依赖系统 `/tmp` 的剩余配额。

如具有授权的**原始私有** NPU 严格失败与 selector 文件，可另外传入：

```text
--strict-open-fixture <original-open-failure.json>
--strict-selector-fixture <original-selector.json>
```

这两个输入必须同时提供，并分别符合源码固定的 SHA256，才增加 74 项模式边界检查。默认公开运行不需要它们。本次公开默认子集没有把私有输入检查算作自己已运行的项目；完整 018 HOST 冻结记录另有该组在实际最终 JAR 上的资格。

## 运行公开 native HOST 测试

```bash
python3 -B tools/hcsn/mobile_razr_20261227/native/qnn/tests/run_host018.py \
  --qnn-include "$HEPTA_QNN_HEADERS" \
  --jni-header "$HEPTA_JNI_HEADER" \
  --out "$HEPTA_OUTPUT/018-native-host"
```

同一份实际 C 源分别用于原严格控制、JNI 生命周期和 retire-and-drain 条件变量测试。原 101 / 24 项断言保持，新路径执行 399 项断言；合计 524 项。线程屏障检验取消在途、真实返回后清理、禁止迟到提交、错误线程关闭、失败清理保留和永久退休。它们使用合成 QNN callback，不是 Hexagon 的真实性能或 signal 成功测试。

## JD consumer 与私有夹具

`controller/018/` 保留实际 consumer 和三个同版本依赖。它仍需要原 controller API，不能独立建立手机任务。公开测试将 HOST 路径改为命令行参数，测试函数 AST 保持：

```bash
python3 -B tools/hcsn/mobile_razr_20261227/qualification/018/consumer/qualify_authentication_consumer.py \
  --consumer-dir tools/hcsn/mobile_razr_20261227/controller/018 \
  --original-final-input "$HEPTA_ORIGINAL_CONTROLLER_API" \
  --parent-consumer "$HEPTA_PARENT_JD_CONSUMER" \
  --original-observation "$HEPTA_PRIVATE_AUTH_OBSERVATION" \
  --out "$HEPTA_OUTPUT/018-consumer-auth"

python3 -B tools/hcsn/mobile_razr_20261227/qualification/018/consumer/qualify_node_consumer.py \
  --consumer-dir tools/hcsn/mobile_razr_20261227/controller/018 \
  --fixture-dir "$HEPTA_AUTHORIZED_PRIVATE_FIXTURES" \
  --out "$HEPTA_OUTPUT/018-consumer-nodes"
```

原 API、父 consumer 和每个原私有输入都在执行前核对摘要。该发布工作区已用仓库外授权原件运行 100 + 110 项并通过；仓库只包含测试源码和明确构造的合成 fixture。

`qualification/018/private-fixtures/` 另保留 JD 认证、终态接合及 NPU 模式测试原稿；旧 JD lifetime 在 `qualification/017/private-fixtures/`。它们所需的原 owner、observation、permission RESULT 等数据不随仓库发布，不能用空 JSON 或重新构造的“成功回执”替代。完整 018 冻结资格的摘要用于定位原证据，不等于公共仓库包含这些证据的原始字节。

## 生成显式 NPU 诊断 selector

`tools/018/prepare_retire_drain_optin.py --help` 列出所有必填绑定。它只创建新的 HOST 输出目录，生成 probe / shadow 的 v2 selector 和计划，不创建任务、不复制到手机、不点击 Start。原任务绑定、一次性 nonce、实际 APK 摘要和原时钟 TTL 仍由原运行流程检查。

新模式的取消含义是永久退休并等待原调用返回；不是即时中止保证。两个模式不能互相替换，也没有 business 模式。为避免错误复用，本说明不提供绑定到真实设备任务的示例 selector。

## 格式核对

已按根 AGENTS 要求从独立 checkout 的 codex-rs 运行 just 1.60.0 的 `just fmt`，结果通过。附加 `git diff --check` 只报告冻结 JD consumer 第 331 行的原空白行带有四个空格。公开副本保留该行，以保持 consumer 的原 SHA256 `cf864e61f4f970dd5b8b08af15ee4c3de96cc30d0ce9812ce5de3def76984bb0` 及已验证的 210 项资格身份。PUBLICATION_VALIDATION 明确记录这个唯一告警，不声称该附加 whitespace 检查通过。

## 证据和未完成部分

本公开重建的最终 JAR 与 SO 与私有冻结产物全字节相同。两个完整私有 APK 构建也已同字节，但本公开配方未打包 APK，不发布其 SDK、签名或私有 runtime 材料。

截至本次说明，018 的一次 Notes 原历史任务达到目标并完成资源清理；NPU、JD、Flight 的新版真机业务结果需独立验收。清理后 control 观察中的 live/currentness false 不能被改写成新的当前性通过。详见 [README_ZH.md](README_ZH.md) 的范围限定。

复现 017 应先 checkout `67fb8de3137f1a30db3263fd12be750036d8225f`。旧 `tools/017`、`BUILD_INPUTS_017.json` 和 `NATIVE_INPUTS_017.json` 是历史配方；当前共享 Java/C 源已经是 018。
