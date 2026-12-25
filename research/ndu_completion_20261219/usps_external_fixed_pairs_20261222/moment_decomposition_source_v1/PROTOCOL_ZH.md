# 固定外部保存数据的 moment reward/law 分解：单次有界入口

SOURCE ONLY。全源码以不可变 Git blob 交付，没有 host 文件写入、H、Python import/AST、模型、AD、LP 或候选执行。
逻辑源根为 /home/qian-qi/.cache/ndu-usps-external-moment-decomposition-source-282018167c22-v1/source_v1。
新结果根为 /home/qian-qi/.cache/ndu-usps-external-moment-decomposition-result-282018167c22-v1/result_v1。
Root 审阅、完整物化、正常 ref 发布并替换请求中的 manifest SHA 后，才可单次派发。
模板不会启动作业；旧结果及旧请求不重用、不覆盖。

## 1. 仅解释固定负结果

固定 (7103,k4),(8207,k6),(9301,k4)，每组原 ID 4000000..4000511；不选新点、不重算模型。
原外部物理试验的 mean/robust quality、pixel 拒绝，CE按原cheap门未评估，Armijo未评估，这些历史事实保留。
已闭合的后验CE是另一份实验；新分解以其完整原件为参照，不把它写回旧DECISION。
新producer输出为对称 reward 项R、law项L、DeltaM，以及每行/均匀根/同μ污染顶点上的区间。
R或L的不利值、重叠和相互抵消均原样保存。未指定哪个分量必须为正或主导。
本分解不能凭两个端点鉴别AD误差、参数曲率、优化因果或跨域失败的唯一机制。
它为新的 root_moment_eta5 方法提供诊断，不是新训练、可行性证明或成功结果。

## 2. 两个真实来源层

完全复用 CE31 的 INPUTS/INPUT_OBSERVATION 和 original admission：
77个物理输入（14元数据、每trial 5元数据/字值、48个ARRAYS）逐SHA读取，
完整父/子/driver/source首末、全部320叶count/reward、原21角色与96保存字的既有父证据保持。
读取48个完整NPZ目录，每卷64成员，选择原18个NPY；不是只从摘要推导概率或reward。
每端570个count、141行计数及470个概率乘积重新验证；q+字和reward字必须绑定原payload SHA。

再消费 CE_INPUTS 固定13件：
MANIFEST、RESULT、两RUNTIME，及三组 NEW_CE_ROWS、NEW_MOMENTS、NEW_CE_SUMMARY。
它们来自 H 1a2abdcf525-d253-23bb0 / digest feef86497eec917e28989c6462e60e531a692ee60c58bf5a101500923ab50f4c；
Root报告实际0、完整/持久/终态、双EOF。原CE SOURCE_BEFORE/AFTER 31件必须完全等于固定表。
原13件selected pin必须与完整19-member MF相接。不是本轮完整读全部20个CE原件的宣称。
作者已从固定Git ref全文读取其中8件；三ROWS与两RUNTIME只据实际MF固定，必须由此入口真实读取。
全部77+13件本次自然metadata首末相等、完整字节首末相等；旧运行的inode不被当作本次恒定起点。
缺件、旧/新epoch不相等或任何join失败均 incomplete，不启动替代读取或重跑旧实验。

## 3. 公式、指数及完整保存

详见 CORE_PROTOCOL_ZH 与四个固定核心；它们原blob不改。
首先每pair用 exact binary64 reward key 合并整数系数，再乘原160位指数区间；
根再按512行相同key合并，污染顶点以同μ系数更新，保持逐key精确恒等式。
原320叶顺序与baseline→candidate fresh cache顺序保持。
本次43,008个认证exp是全新工作，单独计费；每key217个原tick，合计9,332,736。
本次log=CE=model=AD=LP=selection=0；不把已发生的旧6150 log/CE算作本轮新调用。
每pair总key数、各端新增数、每端moment区间须与保存CE原件完全相等；
根moment按原先逐行160格再均值的顺序完全相等。
分解另保留未先逐行投影的原始共同分母区间，不能把它叫做原moment区间的逐字副本。

21个完整输出：
每seed一个 MOMENT_ROWS.jsonl、KEYS.jsonl、VERTICES.jsonl、DECOMPOSITION.json，共12件；
NPZ_MEMBERS、PROGRESS、ORACLES、INPUT_ADMISSION、MOMENT_WORK、两RUNTIME、RESULT、MANIFEST，共9件。
逐行key证据包含完整精确reward key、认证E两端、n0/n1和R/L系数；
不用再次exp即可按整数重放其收缩与恒等式。
每组512个顶点都保存，不只给一个最坏点。
分量各自极值不得相加当成共同μ最坏值；最大DeltaM也不等于最大ratio或worst CE。

## 4. 已声明有限范围

仍用父薄入口的单个 stdlib 进程、固定158文件runtime与相同读写器。
H300秒、工作270秒、收尾290秒，512MiB、CPU100%；没有新长期owner。
入口必须完整使用 -I -S -B -X pycache_prefix=<新结果根>/cache_v1。
解释器仍是原固定 /usr/bin/python3.14，7,477,160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。
原目录或runtime缺失就拒绝；不换解释器、安装库或修改旧门。

普通读640次/512MiB帽不变；保守604次/421,504,288 B，包括全部源/158runtime/90input的首末，
21output的两次完整回读及两次maps保留上界。NPY读帽64MiB保持，864成员的含EOF预约上界55,135,200 B。
所有来源按named path封闭，不遍历/读取工具控制侧件。
输出仍32MiB总帽、16MiB单件；更紧record/JSON帽总和31,326,208 B。
实际完整记录数43008keys、1536rows、1536vertices、48NPZ、49progress，最后完整回读相接。
REGISTERED新标量integer帽20m、checks64m、位帽4096；成功路径保守小于10m scalar。
所有指数/转换/整数尝试与返回、发生后的拒绝位数和每pair预约/释放都单列。
这不是“所有CPython指令数”；哈希、解码、Fraction内部gcd、路径metadata等仍计入真实CPU/wall。
原 exact_cost 导入的一个 SCALE_FLOOR Fraction常量单列；不调用其梯度或成本优化函数。

## 5. 九项手算与失败

同入口先执行9个无exp的合成代数oracle：7返回、2指定结构拒绝。
覆盖相同端点、reward-only、law-only、相反符号混合、共同key相关误差消去、负系数外包、
根共同key消去及同μ顶点；另拒绝前210概率变化与I组总质量变化。
该组只证明有限代数预期，不认证真实外部输入、整个interval库、物理模型或旧新资格互换。
其完整源码与期待值已固定；现在实际执行/结果仍null。

普通need异常、预算、I/O、源/输入/runtime首末、close、晚期deadline都保存第一错误及部分费用；
预期负例只在无checkpoint的窄代数调用处捕获指定ValueError，外层deadline不会被吞成通过。
PROGRESS保留有界活动阶段/账本摘要；完整input pins/natural metadata、oracle部分和费用存入RESULT。
不能完成的row/vertex或未关闭文件不得补成0或通过。负分量本身不是过程错误。
RESULT之后的inventory/flush/deadline失败仍真实H非零，不以先写的complete字段覆盖。
本轮最终完成必须结合真实H整数exit0、完整/持久/终态及双EOF，当前这些新字段全部null。
