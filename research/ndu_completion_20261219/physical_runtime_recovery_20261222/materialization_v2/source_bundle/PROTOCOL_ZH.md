# 隔离离线物化 C：新 epoch，原运行库不改
## 前置事实和执行范围
旧完整venv缺失、旧word ENOENT/127和归档B timeout/1均保留。C只消费segmented_acquisition_review_v2的complete实际H0、完整持久双EOF、RESULT/MF及十二个原SHA archive；源MF固定1786 B/1039e39b…。本稿没有未来complete结果，AUTH实际字段均null/false。
C分两个直接H：venv用固定系统Python创建新目录；install用新venv的Python从固定pip25.1.1 wheel直接runpy原pip CLI安装原十一包，无子进程监督器。新工具身份明确，不声称残留pip25.3 dist-info证明旧安装命令。
EnvBuilder固定clear=false/copies/无system-site/无pip/无upgrade/无SCM忽略文件，仅不生成激活脚本。实际保存全部解释器/pyvenv.cfg/自然stat及lib64→lib；不修改旧venv/gate或伪造旧nlink。
## 原包和完整依据
install先核C1实际H/RESULT/MF/VENV_FILES、同源MF、同archive H、空site和完整base SHA/stat。sys.executable及prefix/exec_prefix必须是新venv，不能替换成系统路径后仍声称同一运行时。
十二archive安装前后全SHA；安装Torch2.14.0+cpu、NumPy2.3.5和原九依赖，pip不安装入site。CLI固定--isolated --no-index --no-deps --require-hashes --only-binary=:all: --no-cache-dir --no-compile --disable-pip-version-check --no-input --prefix，无源码build/resolver。
PIP_*继承项只保存键名并移除，不公开值；PIP_CONFIG_FILE=/dev/null，TMPDIR及tempfile缓存为新root/tmp。audit hook拒绝网络connect/bind/name lookup及子进程启动，并限定Python可见的文件修改在新venv/该阶段输出/tmp；这不是任意Native代码的系统sandbox。被安装器降级处理的可选探测拒绝会实际保存；被抑制的文件修改拒绝使阶段失败。
独立完整已安装文件SHA与installed RECORD逐项核对；RECORD自项外均须SHA256+真实长度。原wheel RECORD须覆盖所有非目录ZIP成员，所有源payload必须存在且匹配原记录；.data purelib/platlib/data固定映射，scripts仅允许原pip的#!python/#!pythonw首行改写，未知scheme拒绝。
每个安装文件归属唯一distribution RECORD；完整venv必须恰为原base与这些记录并集，base不变，正好十一dist-info且无pip。源METADATA名字/版本和pip报告的本地URL/原archive SHA/十一安装项也核。版本文字、dist-info或部分.so不能替代整套检查。
完整venv自然元数据在扫描前后、RECORD核后及最终保存前相同。所有校验读取的close错误独列、首错保留；普通need/IO错误同样进入first_error。Bootstrap源码未过时仅有真实H失败，不伪造业务RESULT。
## 固定预算与终态
venv H60/work30/final50；install H540/work510/final530，合计H600/work540/final580保持原C总额。每阶段1GiB RAM/CPU100%。4GiB/65536项针对完整recovery root，包含旧partial、九段和汇总；预先要求2×声明ZIP展开量+当前root字节+128MiB≤4GiB。
自有校验读取每阶段预预约4GiB/131072次read/65536次open，bootstrap另2次/98306 B。这不是pip内部全部I/O的逐次计数；pip由同一实际进程H/时间/RAM、固定archive展开量与前后完整库存界定。每阶段元数据64MiB/16项、单文档32MiB；原输入和源码首末相同，不编译bytecode/建依赖缓存。
RESULT之后的manifest读账另报stdout；最终库存/截止及stdout后截止通过才返回0。收尾失败保留FINALIZATION_FAILED并返回非零；旧RESULT不能独立当终态。Root必须读真实H0/complete/durable/terminal/bothEOF。失败/UNKNOWN停链，不重放、不删部分venv换成功。
## 后继独立资格和端点
C不运行NumPy/Torch，没有合格科学runtime。D沿原QUALIFICATION_PLAN核四NumPy/七Torch关键文件与原Python/libpython字节、逐个映射703个原extra来源SHA；记录新自然stat/nlink，不继承旧libc10恢复H/nlink3/10。
D实际导入路径/版本、threads1/1、RNE/grad/inference、八个预定字值往返和一个2×2合成linear另计。不是研究模型forward。新703/profile/source和真实H只能由D产生，当前未知，旧缺失库不能用dist-info冒充。
端点另以真实stdlib word66原件/57API/alpha0替换旧actual分支；旧word12资格保留其原source/schema，拆开manifest表。模型/96字/r/eta/epsilon/八步首过五门/robust定义不变；新epoch另做固定十状态与prelaunch才可由Root派物理端点。
## 当前状态
本包只create-only源码/计划与全文回读；所有C/D actual仍null，没有H/安装/模型/AD/LP或新资格。Root唯一dispatcher/publisher。source_publication_receipt由Root核正常ref，程序不做在线Git验证。
