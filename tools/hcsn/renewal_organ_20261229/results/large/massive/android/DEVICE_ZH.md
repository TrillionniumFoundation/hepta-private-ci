# HIA 意图权重在 Android 上的事务复测

本次在用户授权的 Pocket4 宿主上只访问一台 Droidloom 模拟器，x86-64，SDK 37。草稿存在全新测试包的独立 SQLite 数据库中，卸载后消失。没有请求系统权限、没有发送邮件、没有向外部日历写入，没有操作其他应用。没有实体手机、ARM 或真实用户任务的结论。

## 哪些部分在端侧执行

1. [已锁定的三个读出](../INTENT_NATIVE_ZH.md) 来自 1B 子体的 60 类离散头。在 CPU 上从同一份 [HIA](../intent.hepta) 导出 ELF64 ET_REL，机器文本 105,192 字节与 Linux 版相同。目标只有 abort 外部符号，用 [JNI](bridge.c) 和 Android NDK 链入 Bionic。测试机只声明 libc 和 libdl。部署的是预先展开的分类头，未在手机上加载十亿参数主干。
2. [Android 读出](Route.java) 在每个阶段分别读取 MASSIVE 1.0 的 5,948 条中英输入对应的四字特征。首次部署前已冻结标签与类别预测。每次三个入口的分类摘要都与原始封存结果一致，五阶段共 89,220 次正式输入分类。这里重放的是现成激活，未在设备上重算全部数据的分词。数据来自 Amazon 的 [MASSIVE 1.0](https://github.com/alexa/massive)，遵循 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅使用两个语言的公开分区，输入投影和排序见[原计划](../MASS_PLAN_ZH.md)。没有提交记录级数据或打包后的 APK。
3. [另写的 16 个小例子](requests.tsv) 在 Android 上从文本开始。词项、合取及别名见 [生成程序](intent_inputs.py) 和 [固定表](terms.txt)。端侧对三种权重的 48 个类别和最高分与从 NPZ 的 CPU 直接计算相符。该前端仅在这些例子上对照过，Java 的小写转换不保证等同于一般 Unicode casefold。
4. [事务端口](DraftStore.java) 读取独立列中的许可类别、日期或名单名或测试地址、正文。模型看到的输入只有请求短语。若分类与许可不符则拒绝，不能用许可纠正模型。例子刻意覆盖了被修改的邮件别名，属于诊断。地址限 example.invalid，日期检查真实日历，列表名限两类。7 项无效输入核验包括错权限、非测试地址、控制字符、错误日期、错误路径、缺正文和删除。

## 实际发生的事

| 阶段 | 提交版 | 草稿 | 复查 |
|---|---:|---:|---|
| 原始读出 | 1 | 12 | 4 条日程、4 条清单和 4 条邮件 |
| 中断 | 1 | 12 | 事务写到第 11 条时退出，所有试写回退 |
| 五项编辑版 | 2 | 16 | 另 4 条邮件由查询变为起草，重复提交被拒 |
| 撤回 | 3 | 12 | 先拒绝错误父头，再恢复原始输出和整表摘要 |
| 重新打开 | 3 | 12 | 旧版本改写被拒，先后读回一致 |

每个阶段独立启动 Instrumentation，核对进入及退出时的版本、分类头和按 ID 排序的表摘要。重开数据库与系统突然断电的恢复能力需要分别测试。本实验是有意中断 SQL 事务，无断电试验。全改 24 项版也能处理 16 项，但没有被选作提交版本。选中的 5 项依据原英文开发集规则。本版支持在已载入的版本之间切换，尚未在端侧自行求解任意新权重。

第一次运行在原始读出后被宿主拒绝。构造预期摘要时将字节拼成字符串传给数值数组函数，240 个值被当作零。三份正式摘要和数据库状态均已匹配。修正后以原始 NPZ 的整数矩阵、Python struct.pack 的无符号类别和小端有符号四字节分数独立复算。未改应用、权重、请求或阈值。原 APK 第二次通过五阶段。两次均核实包已移除。[收据](intent_device.json) 留存原失败、两个程序摘要和成功测试的汇总。设备标识、部署证书、原始终端记录和逐条输出均不分发。

## 重建与校验

离线运行 python3 -B intent_check.py，不接触设备。已核对 [驱动](intent_driver.py) 中期望字段的规范序列化与实际五阶段记录摘要相同，同时拒绝 20 个删除、重复或篡改测试。离线检查只能验证这些存档之间的一致性。

按 [1B 原生实验](../INTENT_NATIVE_ZH.md) 及其路径准备 Python 依赖、只在本地保存的预测目录 stage、HIA 编译器目录 hia 和实际 1B 文件。以下 d 是本目录的一份工作副本，开跑前应不含 terms.txt、intent.o 和 lanes.bin，把已分发的 terms.txt 另存以便对照。父目录放对应 Python 模块和模型，路径均为 pathlib.Path。

~~~python
from intent_inputs import run as inputs
from intent_object import run as obj
inputs(d,d.parent/'intent_1B.npz')
obj(d,hia,d.parent/'intent.hepta',stage)
~~~

构建需要 Android SDK 35、build-tools 35.0.1、NDK 28.2.13676358、JDK。进入 d 后运行下列命令。build.json 用于本次新构建，包名和签名会改变。只有在已有授权且设备属性匹配时才执行最后一行。驱动拒绝未知 APK、对象摘要、来源变更、包冲突、多设备及卸载前身份变化。宿主的完整收据与构建中间件留在私有工作目录。

~~~sh
python3 -B intent_build.py intent.o lanes.bin lab.apk > build.json
python3 -B intent_driver.py --pocket4 lab.apk build.json "$(sha256sum build.json | cut -d' ' -f1)"
~~~

移动端真实执行只为本地任务提供证据。句中的目标、时间、邮件地址或正文仍由外部结构化输入给出。数据库允许类别不会替模型构造内容，不能据此宣称能从任意对话自行抽槽、发送、完成真实任务。
