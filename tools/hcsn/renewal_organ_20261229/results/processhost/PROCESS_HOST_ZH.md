# 从自然语言段落到双门选择的 PC 和 Android 离线实验

## 结论与适用范围

在桌面 OpenJDK 21 与独立 Droidloom x86_64 API 37 测试环境中，宿主从头接收同一份 138 组英文合成输入，完成分词、槽名与代词解析、两个事件寄存器的时序读出、12 位地址选择、版本持久化和回退。338 个句子，含初态共 476 个时间点，命中 12 种地址。两端的整批输出摘要和逐时间点轨迹摘要均与原 HIA 事件核及 Python 参考程序一致。全程不使用 ProPara 原始语料、答案、盲投影或密钥。

这里检验的是端侧移植一致性和版本生命周期。合成输入中混有相同句式的组合，不能称为 138 份独立的自然文本语义验收。137 次可见输出变化并不等同于 137 次改对。未访问桌面 GUI、用户账户、真实手机、屏幕、其他应用内容或网络服务。Android 只在专用测试系统运行无权限、禁备份、随机独名、仅供测试的自有仪器包，安装前核对未占用，安装后核对 APK 摘要，最终核对卸载和包名不可见。执行时仅传合成段落，报告不含逐例输入或输出、安装包、签名私钥、设备地址或序号。

## 从上游数值读出到端侧整数参数

原工具中的 process_guarded、process_online、process_readout 等程序和五份身份固定的权重文件进入 gate_export.py。桌面导出先验证词地址码表的 4,096 项，再由原短句等价约束重建提议，验证原门、提议和选择门在 24、30、38 层下的全部地址上浮点数值舍入与目标整数一致。每个固定门的检查结果保留在 gate_export.json。整数版使用同一组 12 维系数和偏置，首先判断选择门大于零时是否选提议，再判断被选门的分数是否大于零，选择记忆或短状态的输出。选择门的偏置为 −5。每次加载时从 5,184 字节 process_gates.bin 提取 3 套权重、词角色、转移项和 2 套事件寄存器开关。文件 SHA256 为 `82ba67c68c56dc0272f6cd3618d8e059e7dbb6b41a2bad57d41ce4b2d9c85c7c`。

所有 4,096 种地址中，单门提议产生 283 处符号变化，选择门在 48 处允许用提议，最终可见决定只改 2093、2156、2158。其余地址的符号保持。检查覆盖了不可达的位组合，不能当作自然文本的命中率。实际输入的可见输出分别改变 13、86、38 次。启动时 Java 对整个地址表重新验证变化数和二进制决定摘要。Java 原生执行的数值是有界地址空间上的整数化读出和受限因果事件状态，省去了通用事件存储器中未被这些读出使用的历史字段。完整浮点反应、选择门求解与 HIA ELF 对照在桌面导出端执行。Android 本身没有加载 ELF，没有运行完整的 0.1B 参数前向，更没有执行端侧训练。

## 输入、收据与故障边界

- Java 接口为 `new ProcessField(weights).evaluate(noun, sentences, installed)`，返回按时间排列的 Row，包含可见状态、地址和诊断串。一次跟踪一个给定实体。英文 ASCII 段落须已切句，槽名可用分号分隔别名。每句至多 2,048 个字符及 240 个词元，每段 1 至 229 句。不同段落之间重置。这个实验没有做自由段落自动切句或实体发现。
- 宿主封包每行是 `noun|sentence1|sentence2` 形式，竖线和换行是保留分隔符，每行以 LF 结尾，整体小于 65,536 字节。无答案字段。两端共享 GateHost.run。JVM 从文件读取参数和原始段落，Android 从唯一 APK 资产读取参数，原文通过启动参数用 gzip 和 URL 安全 Base64 传入。APK 不携带题目、参考轨迹或答案。Python 观察端只核对整批收据。
- init 在新私有目录写入第 0 代，select 从 0 切到 1，retain 重新读取第 1 代，undo 从 1 切回原始参数并记为第 2 代，reopen 要求第 2 代。重复选择、修改输入后沿用相同收据、回滚后的旧代请求和损坏收据都应拒绝。核对输入摘要、参数摘要、世代和收据自校验，采用互斥文件锁和私有临时文件写入，调用文件同步后同目录替换。只持久化代号和摘要，不保存段落或输出。选择是重放同一输入时的版本切换，未提供跨任意输入的服务式会话。
- 15 次独立 JVM 启动中通过 5 个正例与 10 个负例，单次墙钟 112.6 至 267.0 毫秒，含进程开销。另用 17 个 JVM 做竞争及反例。初始化、选择、回退各由三进程竞争，每次只有一个成功，保留和重新读取各三方均成功。回滚之后直接重放选择被拒绝。人工把完整的旧收据恢复到这个独立实验目录后，再次选择却成功。仅凭可替换本地文件无法阻止这种整体回退。收据是自校验记录，不提供外部身份认证和单调硬件世代。没有模拟掉电，也没有验证父目录的掉电持久性。
- Android 的 11 次独立仪器调用经对照有 5 次正常读取和 6 次明确拒绝，成功选入与保留的摘要相同，回退和再次读取的可见输出与第 0 代一致。单次启动与往返计时 158.3 至 244.1 毫秒，安装至卸载复核合计 6.004 秒，未把它当作纯计算时间。没有对 Android 进行并发、整机掉电或旧文件恢复测试。初次 DEX 编译在总预算 100 秒时超时，限制编译线程并增加独立构建预算后完成。首次临时传输遇到配额错误，未安装，复核本实验目录的空文件后按同一哈希重试成功。

## 复算

先运行 `python3 gate_verify.py` 复核已交接的聚合文件与源文件摘要。复算合成语料和 HIA 对照须将本文的源码及参数放入独立新目录，另备原过程工具源码及 story_admitted.json、lexical_head.json、eventfield.b64、selector.json、process_readout.json。不要在新运行目录预置有计时的旧结果文件。CPU 端依赖 Python 3.10 以上、NumPy 和 JDK。本次用 NumPy 1.26.4 及 Java 21。

```sh
python3 gate_export.py
python3 gate_test.py
python3 gate_race.py
```

也可独立检验未配答案的用户自建离线合成输入，按每行一个槽和至少一个句子的格式建立 packet.txt，将其置于独立实验目录。以下命令只操作其中新建的状态目录。

```sh
mkdir -m 700 state
javac --release 8 -d classes ProcessField.java GateHost.java
java -cp classes org.hepta.gate.GateHost process_gates.bin packet.txt state init
java -cp classes org.hepta.gate.GateHost process_gates.bin packet.txt state select
java -cp classes org.hepta.gate.GateHost process_gates.bin packet.txt state retain
java -cp classes org.hepta.gate.GateHost process_gates.bin packet.txt state undo
java -cp classes org.hepta.gate.GateHost process_gates.bin packet.txt state reopen
```

只有在明确授权的专用隔离 Droidloom 测试宿主才能执行移动端例程。PC 构建使用 Android SDK 35、build-tools 35.0.1。gate_build.build 按每次构建创建不同的随机包名和临时测试签名，构建摘要随之变化。将此次构建的 APK、同次私有构建收据、gate_probe.py、合成 paragraphs.txt 和 gate_reference.json 放入该专用宿主的全新私有目录，经五份文件摘要核对后，才运行 gate_probe.py。测试例程只允许指定合成输入，核对唯一就绪实例及机型、架构、系统版本和本实验包身份，无法满足时应终止。已交接的 gate_build_public.json 省去随机包名，不能用于重新安装。