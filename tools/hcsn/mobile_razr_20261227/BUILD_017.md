# 017 增量构建与公开回归

本配方只从已授权的冻结 016 JAR 重建 017 JAR。它不签名、不安装、不连接手机，不把未知原稿的类从反编译文本重编译。源码树中 54 个 Java 文件用于审阅及后续工作；此增量配方只编译 `BUILD_INPUTS_017.json` 中列出的 5 个家族，并保留其余父 JAR 字节。

## 外部输入

| 输入 | 固定身份 |
| --- | --- |
| 最终 016 `compiled-app.jar` | 8,042,004 B；SHA256 `2f86078300443f8eb5ac34943b9ba2676c58eacf5b163ed1b90b13cae62c7219` |
| 预期最终 017 `compiled-app.jar` | 8,060,403 B；SHA256 `c0eaf9e87833c9d796aa6a18723d4694fd2a1dcb1b86b4fa2752a53e096d120f` |
| `java` / `javac` | 二进制 SHA256 见 `BUILD_INPUTS_017.json`，Java 运行库也必须来自同一完整 JDK |
| Android 编译桩、6 个编译依赖 | 文件名和 SHA256 见 `compiler_dependencies`；由授权构建环境提供 |
| HOST Android JSON fixture | SHA256 `1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b`；不使用桌面 `org.json` 替代其语义 |

依赖中历史 ONNX、OCR 和 OpenCV 编译桩的存在不代表恢复旧 LLM 推理；它们满足既有二进制类型闭包。运行时类来源检查要求所有被执行的生产类来自实际 017 JAR。SDK、派生依赖 JAR、旧父 JAR、原 APK 和签名材料都不随这次源码提交分发。

### 重建 JAR

下例路径是用户提供的授权文件位置，输出目录必须尚不存在：

```sh
python3 tools/017/rebuild_jar.py \
  --base-jar /authorized/frozen016/compiled-app.jar \
  --java-home /authorized/toolchain/jdk \
  --deps-dir /authorized/compiler-dependencies \
  --out /tmp/hepta017-public-build
```

执行顺序如下：

1. 核对父 JAR、JDK 可执行文件、Android 桩、所有依赖和声明的源码 SHA256。
2. 以 `javac --release 8 -proc:none -implicit:none` 和空 sourcepath 编译 5 个家族，要求恰好 17 个输出类。
3. 对 `GeneralAppObservation.class`、`ProfileOwnedTask.class` 执行精确 ASM 变换；输入与输出类 digest 均固定。
4. 反向去掉新增指令，比较旧方法、成员、异常表和其余指令。原有 try/finally 的覆盖关系必须保留。
5. 检查旧类不删除、无关类不改变，并按原固定 ZIP 排序、时间和权限生成 JAR。
6. 要求整个 JAR 与已完整资格的 017 **字节一致**，再验证 private synthetic lambda 的声明和调用闭包。

整个 JAR digest 不一致时脚本失败；不同的编译器、运行库或压缩实现不能被默认为等价发布。原构建器 digest 和原 JAR/APK 两次字节复现结果记录在 `ARTIFACTS_017.json`。原 APK 构建还涉及资源、DEX、SDK 与既有 native payload；本公开配方不伪称已经分发这些完整依赖。

### 公开 HOST 回归

```sh
python3 qualification/017/run.py \
  --jar /tmp/hepta017-public-build/compiled-app.jar \
  --java-home /authorized/toolchain/jdk \
  --deps-dir /authorized/compiler-dependencies \
  --aosp-json-jar /authorized/fixtures/aosp-android16-json.jar \
  --out /tmp/hepta017-public-tests
```

默认运行 Session 61、Notes 52、owned-leaf 32、early-cookie 32、严格 NPU receipt 77、selector 34，共 **288 项**。测试用 classpath 不得覆盖生产类，class-load 日志再次验证实际来源。测试会使用显式 Android/时钟桩和反射构造的 HOST 对象；不执行真实 Android RPC、JNI、QNN 或手机输入。

`qualification/017/private-fixtures/JdDispatchLifetimeRegression.java` 保留原实际边界测试逻辑。它的输入是 6 个已按内容 SHA 固定的原始私有 fixture；公开版只把带随机任务标识的文件名改为描述性名称，变换记录在 manifest。原私有 fixture 不随提交分发，默认 runner 不把缺失材料伪造为通过。其原 34 项检查已在完整 017 HOST 资格中运行；公开子集 288 项不包括它。

## 严格 QNN 原生源码

`native/qnn/source/` 是最终 017 使用的严格实现。主入口为 `hcsn_qnn_jni.c`，包含 graph、control、backend、数值与冻结权重头；没有加入后续实验的 retire-and-drain 入口。

授权环境需要 Android NDK r26c、QNN/QAIRT 2.37 对应头文件及目标设备的运行库。原 ARM64 编译使用如下核心参数：

```text
--target=aarch64-linux-android31 -std=c11 -O2 -Wall -Wextra -Werror
-fPIC -shared -fvisibility=hidden -fno-short-enums -ffp-contract=off
-Wl,-soname,libhepta_qnn_app.so -Wl,-z,max-page-size=16384
-Wl,-z,relro,-z,now -Wl,--no-undefined -ldl -lm
```

还必须提供所用 NDK sysroot、标准 shared CRT 与 QNN include 路径。期望实际库为 83,344 B，SHA256 `4734af3f939635e395476e3fa136944643505bee0605eaca8f90f43b8f18fb10`。C 源码可审阅和另外编译；只有 digest、ABI、原生生命周期测试与真实普通 App 回执都通过后才能讨论设备资格。HOST mock 不能证明 NPU 执行。

`native/qnn/tests/` 中两个 C 测试是原控制/生命周期检查的作者源码。运行它们需要对应 SDK 头文件和 JNI 头文件；这些第三方头文件未复制入仓库。fixture 是显式 mock，不访问手机。

严格 C 控制与 JNI 生命周期 fixture 可在授权 SDK 头文件上单独运行；这与 288 项 Java 检查分别计数：

```sh
python3 native/qnn/tests/run_host.py \
  --qnn-include /authorized/qairt-2.37/include/QNN \
  --jni-header /authorized/android-ndk-r26c/sysroot/usr/include/jni.h \
  --out /tmp/hepta017-native-host-tests
```

`NATIVE_INPUTS_017.json` 固定实际使用的 SDK/JNI 头文件 digest；头文件本身不上传。control fixture 使用原实际资格中的 atomic assertion counter 版本，避免测试计数器本身发生并发数据竞争。

## HIA 张量边界

`native/hia/hcsn_tensor_gate.core.hepta` 是实际 canonical program，SHA256 `c70f2f382bfb773e1e20966c85cfda3415303a6f57f4bf0be1959957f022b9ad`。生成器对应 `TrillionniumFoundation/Hepta` 提交 `632c7a928a762b2de842fed56f4d658ad07ff675` 的 HIA verifier/direct AArch64 backend。`build_hia_gate.py` 的公开化只将外部上游路径改为显式 `HEPTA_HIA_UPSTREAM` 环境变量；程序语义不改。

```sh
HEPTA_HIA_UPSTREAM=/authorized/Hepta-at-632c7a9 \
  python3 native/hia/build_hia_gate.py --out /tmp/hepta017-hia-program
```

上游编译目标仍为 Linux AArch64 LP64 object；Android/Bionic 链接是独立阶段。现有 Android JNI 包装与 `hia_text.ld` 用来绑定实际加载的代码字节。原 017 HIA 库身份为 10,600 B、SHA256 `5b49f47f64354641ab18527358d4c5f82b3f69a345a6253bf8c25b4cc4ad415a`。这不是模型重写或新的训练产物。

## 资格的实际边界

原 017 全量 HOST 结果为 668 项当前检查和 22 项旧版对照，合计 690；公开子集与其重叠。源码发布以后发生的手机运行不会改变这些冻结 digest。最新 017 Notes 手机目标失败，停止原因为 `SocketTimeoutException`，其资源 absence 与会话恢复不能计为业务成功。

仓库格式化仍遵循根 `AGENTS.md`：在独立检出中运行现有 `just fmt`，然后执行 `git diff --check`。本次只更新 mobile 目录，不变更主分支或 HIA 研究分支。
