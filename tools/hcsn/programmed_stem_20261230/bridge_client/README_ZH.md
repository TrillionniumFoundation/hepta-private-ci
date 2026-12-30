# 两个独立读出和一次真实工作簿回放

[相邻提议器](../table_bridge/README_ZH.md)给出 8 行合成事实和 16 对候选程序。没有把答案发到客户端。主机固定收到的输入后，分别用 C、Java 和 Calc 公式从表内容计算答案。复现实验全程 CPU。客户端不拥有授权。单值结果仅用于研究。

## 结果

- Python、Linux C、桌面 JVM 与 Android ART 对 16 个状态和值逐项一致。后三者标准输出字节相同，摘要见 [ART.json](ART.json)。11 个成功、2 个缺失、1 个程序不一致、1 个无可用行、1 个并列。ART 在隔离的 x86-64 API 37 测试运行时执行了两次正常输入和十次应拒绝输入，未安装应用，已删临时文件。它只运行读出，未在 Android 上运行上游语言模型或操作真实手机应用。
- C 每次向内扫描下一个未计入的极值，Java 复制键向量排序。两者都检验全部候选的合法性才开始计算。C 的暂存为长度 16 的栈，Java 的暂存按 1 至 9999 的编号寻址。对每个成功项都尝试用不同值重复占位，然后在逆序清空后再次求值。每份正常样例总共做 22 次拒绝重复和 22 次撤回。这些是进程内验证，跨进程持久化、防重放授权和外部交易补偿都未实现。
- [check.py](check.py) 在另一个本地环境恢复参考帧，另加 384 个新生成有效帧及 168 个无效帧，逐帧复核 Python、C 与 JVM。有效帧共 6,160 项，合法零值 157 项，五种状态均出现。C 开启未定义行为检查。测试摘要见 [CHECK.json](CHECK.json)。Android 只覆盖上段的小面板。
- [calc.py](calc.py) 复用 [office.py](../sheet_organ/office.py) 的隔离启动与工作簿生命周期。在 LibreOffice Calc 新建空白表。缺候选和冲突共 3 项保持空白，对其余 13 项生成 405 个内部公式单元格，分行计算筛选、累计位置、不同键的首次出现、名次、邻行和绝对差。公式中只有程序选项、白名单比较与数字，不包含提问文本或任意表达式。标签只用于事后核验。
- [CALC.json](CALC.json) 记录原表、重排并更改事实、分数全部为零、还原四个快照。每次保存再打开，共读回八次，检查 3,240 个公式单元格的类型及错误码，并检查每题状态和值。输入变化时，首题由 108 变成并列拒答，差值题由 22 变成可接受的 0。恢复输入后，16 个结果全部恢复。没打开个人文件。私有临时配置与四份工作簿已清理。恢复保证只覆盖数值和读出，未声明 ODS 序列化字节相同。

## 复验

在本目录运行。主验证需要 Python 3.12、可用的 C11 编译器及 UBSan、libcrypto 开发文件、支持 Java 8 目标的 JDK。它只比对存档的 Android 收据，独立编译运行 C 和 JVM。

~~~sh
python3 -B check.py | cmp - CHECK.json
~~~

在具有系统 Python UNO、NumPy、LibreOffice Calc 及同一上游依赖的隔离 Linux 测试环境可额外运行以下命令。脚本仅使用自行创建的临时目录、独立配置和本地匿名管道。

~~~sh
python3 -B calc.py | cmp - CALC.json
~~~

[build.py](build.py) 使用系统 javac、D8 和固定时间戳生成只含 classes.dex 的归档。构建身份见 [BUILD.json](BUILD.json)，更换工具版本时字节可能变化。仅在同一款已授权、独占连接的 Android 实验运行时可复验下列步骤。android.py 只允许该型号和准确的归档与输入摘要，结束时删除其创建的目录。上述主验证不需要 ADB。

~~~sh
python3 -B build.py
python3 -B - <<'PY' | python3 -B android.py | cmp - ART.json
import base64,json
from pathlib import Path
print(json.dumps(dict(jar=base64.b64encode(Path('.build/HeptaRows.jar').read_bytes()).decode(),
                      body=Path('../table_bridge/PAYLOAD.base64').read_text())))
PY
~~~

## 使用边界

通用 C 和 Java 读出检查固定模型摘要与内部长度及校验值，允许同一语法的不同事实。只有测试驱动、Calc 和 ART 入口额外固定整帧身份。文件摘要只能复核已知内容。所有客户端都依赖相同的问句翻译，无法据此排除共同误解。上游错误副本可以一致答错 6 题。此处的 16 道题是开发样例，不能估计陌生任务完成率。
