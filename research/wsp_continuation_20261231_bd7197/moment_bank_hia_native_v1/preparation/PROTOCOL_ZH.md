# 独立固定域 HIA 矩头/NDU 原生验证协议 v1

状态：SOURCE/BUILD PREPARATION；尚无科学调用。新执行ID为bd719729-moment-bank-q29-native-v1-once。旧V8实验、旧native v3r2、旧Q16域和installed_v9 UNKNOWN均保持原状态。本协议不建立真实Checkpoint收益或训练基线胜负。

## 冻结任务

唯一bank为原实际V8内存返回的69408字节F32LE，SHA c65a91c5422ce5a301a1168fba1c6d5b5468cbf874a24b5dbf59a884302c01b8，形状1446×2×6。原hex、完整12份JSONL、RESULT、外部实际返回、完整独审和原manifest一同绑定；原字节可无损落盘，不重生成策略库、概率law、样本或权重。

四个特征law使用原(p,s,t)的六维输入，分母固定4。FEATURES_I64_DIV4.bin为192字节，SHAc1bfc5fbf6af37884bc163b6562be3eca3fd51dc05f6912ca4ee2bb791c938cc。原生成law和原head代码不会被新worker导入或运行。

HIA内核先从原F32字节逐字decode，再进行两个六项矩点积，输出与原顺序F64点积等价的位模式；再以q29整数矩计算严格NDU区间，扫描完整1446树。没有历史winner常量或热启动。全部符号、溢出和RNE零规则见PROOF_ZH.md。

## 已完成的编译准备

工具链固定f33d8da316de8fdf27b504371f1a5310997ff548，tracked文件无改动。source-only Python loader拒绝未绑定编译源，不读取其pyc。实际源码校验/直接emit/GNU ld链接已完成，build_prepare_r5保留完整命令、源身份和真实外部exit0。

库为59056字节，SHA54cd889b766c76ffc805cd70355ee73adc568010ab7128c0d835e04822e06f6e。编译库从未加载或调用；r5允许标准ctypes初始化的None进程句柄，记录0新ELF加载尝试。先前准备失败及r2成功原样保留，不冒充一次无失败构建。

只有moment_bank_q29被科学调用。借用ABI为(readbuf weights, readbuf feature, mutbuf output)，外部6个SysV pointer/length字；返回u64高32为ABI状态，低32为Core u32。默认生成物另含2个scalar helper export，实验不调用。不是一般F64 ABI，不切换到另一个SSE2编译profile。

## 唯一运行与资源

先完成SOURCE_FREEZE.json与独立source review，再由root唯一派发租约产生新的execution-admission。worker仅接受绑定freeze、review、bank、ELF和ID的admission原字SHA；模板不等于许可。本agent不派科学。

Linux x86-64 little-endian宿主；worker CPU上限25s、地址空间256MiB、body内壁钟30s。调用者必须使用35s外部绝对期限，SIGTERM后最多2s强制终止；外部期限含Python启动/导入，worker的30s计时从main body开始。未运行的宿主必须先做新的环境/源/输入绑定，不继承别处物理运行成功。

actual_once排他目录和INTENT、admission、freeze、review原字先fsync；每个native call还单独fsync intent，再同步调用。一旦作业终态未知，仅观察同一owner，不重放。失败不自动重试，不修改精度、矩门或输入来追求通过。

## 四次实际入口与全部接受门

每law一次入口，总共4次。权重分配保持同一地址，四次共享原始bank；特征/输出分配独立、互不重叠并带16字节前后canary。每次输出69472字节，64字节header加1446×48字节记录。单记录依次为m的F64位、q的F64位、非负M=−mQ、S=qQ、Clo、Chi。

每次返回必须ABI/Core都为0；两个只读输入全部字节和canary不变，输出canary不变。逐条m/q位必须完全等于原保存的actual_binary64_bits_hex前两项；再用整数分数核位与M/S的符号、尺度绑定。独立核整数根不等式、零/一宽度证书及全部1445个对手区间。

V=SQ−M²负即invalid，绝不clamp。m/q域外返回invalid；输入长度不符返回3；根或字域不合法可trap；F区间不严格分离返回ambiguous=2。遇任一失败停止后续law，保存已完成工作，不补作通过记录。

新F是精确dyadic矩的数学NDU，旧保存F曾经经过F64平方/减法/sqrt，因此仅要求每个旧实际F位所表示的有理数位于新区间±1/10^12内。这个固定门是数据验证条件，不是平台Math.sqrt普遍正确舍入假设。全部新选择还必须等于旧已保存选择且属于旧完整law已独审的最优集合；仅在原生完成全库后做该比对。

通过后结果只声明：原始F32被原生消费、两矩readout位等价、此固定四law上新整数NDU区间唯一选择与原真实law最优集合一致。它不证明原生产模型、所有输入、后端通用精化、硬件浮点性能、长时任务或训练比较。

## 计账与证据

4个attempt/return是持久化观测。成功控制流推导：5784双输出head，11568行点积；69408原F32 word decode/277632权重byte load，555264特征byte load；69408次i64乘法及69408次i64点积加法；5784次整数sqrt、185088二分步；277888输出字节。标为控制流推导，不冒硬件指令trace。

宿主逐条做11568原保存位比较、5784整数区间证书比较，不重新调用任何模型、环境reference、DP、dot或sqrt。Python big-int的验证运算另外存在，不把它们说成零计算。新样本、训练、旧Checkpoint/面板读取和生产采用均0。

结果必须结合真实外部终态使用。仅见RESULT completed或stdout成功不能证明outer退出；外部exit非0、未知或超时都不能接受。对失败的部分native内部操作，不以完整成功计数代替；保留实际attempt/return以及未完成范围。

SOURCE_FREEZE绑定源码、原输入、能力原字、准备产物与历史。所有数值只消费固定bank，不编辑原权重文件；孤立内存若被非法写入即失败，并由进程结束释放。此读出实验不冒充新的权重编辑/回滚验证，已有v3r2 stage/restore证据另列。
