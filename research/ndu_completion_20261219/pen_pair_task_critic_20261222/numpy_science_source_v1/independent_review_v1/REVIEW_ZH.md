# PEN NumPy-only 后继独立窄审

## 结论

对最终索引 `3861f91b90e56acfbf389b4cbae24ef272b6fc5e` 所固定的后继，在本报告限定源码范围内，**未见新的确定正常路径阻断**，无需为本审修改冻结源。该结论是源码审阅，不是 probe、科学资格、模型、NumPy 或 H 的执行结果。

本次只做 Git 全文读取、字符串/整数静态接合及不可变 review blobs 保存；没有宿主访问、H、Python/NumPy/Rust/candidate 执行、模型调用或 ref mutation。

## 1. 身份、差分与覆盖

- 交付索引：21206 B，SHA256 `ffba455611abb4109d1157f07df3864ebc2fc0dff65bf037cab210632d883137`。
- 新 native freeze：`384175a775647310bb6fe5a9538efa5dcdffdc4c`，3375 B，SHA256 `b4f02b0a14b4f713d2644601a4d805cc6d400fa4c0ae086b077aa99d797c21cf`。
- 旧 Rust build freeze：`f464cadfebe78bfd5c5da766a7fa2510a08deaa9`，4511 B，SHA256 `31b1d074cdf975938dffb994583d8ca6351a19fb811384a14a92f318b64a912c`。
- 42 个独立对象、447759 B，首末完整字符串、UTF-8 长度及 SHA256 均相等。包含37 payload、交付索引、manifest和三个差分父件；详细表见 READS.json。
- 三文件差分共15 hunks，+252/−217；对每个原父正向、对每个后继反向均重构完整原字节，无模糊、规范化或候选执行。
- 24 个部署文件共251380 B；逐项核了清单、freeze、plan、source_core、map、目标路径与索引的 pin 接合。
- 16 个复用模块逐项等于旧 BUILD_SOURCE_FREEZE 的完整 pin。没有替换原 Owner、Reader、四科学核、八例或认证 exp 核。

| 本轮语义范围 | 准确范围 |
|---|---|
| run_numpy_probe.py，e460c528da700056e0b1064fd77fa9be3fc79871 | 全256行；导入前身份、发现、查询、输出、失败和收尾 |
| pen_numpy_epoch.py，91b69353ec952126ec774d15a4e12f77abd2a224 | 全419行；profile、ReaderBook、maps/modules、settings、前后预算 |
| run_pen_pair.py，7398a96e846cbde722fdc100db5200960b588258 | 全241行；旧 build/data 与新 runtime/source 的准入和收尾 |
| pen_pair_transport.py，db53f19ca017f4541b0c113fcaf3de06430b8c57 | 全170行；唯一语义差分是 science 输出根；输入、shard及原 Owner 连接 |
| 原 pen_pair_science.py / test_pen_pair_core.py | 调用与收尾及原八例源码全文；没有重跑科学或资格 |
| 原 recovered_runtime / byte_inputs | 实际复用的 metadata、links、Reader、read/write、cleanup 函数；未重新审其不用的旧环境入口 |
| 其余复用模块 | 全字节身份核对和本次导入/常量连接；没有将库存核对称为全部数学/Owner实现再次独审 |
| 元数据 | AUTH、request、plan、freeze、map、budget、interface及闭包说明的相关字段全部接合 |

## 2. 七个导入前 pin 与当前数值环境

run_numpy_probe.py 的134–162行先拒绝已经导入 NumPy/Torch，随后绑定 Root 固定 discovery 原件。六份完整 file_info 的 version 字符串由 Python 整数解析；device/inode/bytes/mtime/ctime及mode/uid/gid/nlink同实际原metadata比较。version.py的293B完整原文先核Root SHA，再取得本H的当前metadata。七个文件合计17020948 B，由原 Reader 完整读取后才导入 NumPy。

Root固定路径、NumPy2.3.5、Python3.14、little-endian和五个线程环境变量保留。此版本条件不表示旧 venv 与新系统环境数值相同。probe允许先观察未知动态库，后完整双快照；新science不继承旧14件epoch，要求接受profile中的当前普通native映射完整预检。

profile包含所有普通native映射的全pin、metadata和显式link信息；额外Python模块在本H加载之后通过完整模块集合和两遍SHA验证。它不声称所有动态初始化在导入前已经认证，也不声称导入的物理费用为0。

## 3. 实际线程查询、模块与映射

pen_numpy_epoch.py的204–267行明确用 `argtypes=[]`、`restype=ctypes.c_int` 调用已加载库的 `int(void)` 查询，并记录每次attempt/return/actual。每个声明查询必须实际返回1；RNE必须实际返回0。没有由环境变量、CPU quota或缺失符号推断线程数为1。

probe只对实际映射basename包含openblas的最多4个对象检查唯一符号 `openblas_get_num_threads`，采用RTLD_NOLOAD，没有猜别名或setter。unsupported保留原观察。**probe的passed和science_thread_gate_ready是两个字段**：发现可以结束但未形成可接受的线程查询。Root仍须检查完整BLAS/LAPACK/native映射以及ABI/后端来源后批准science。源码没有将一个头文件声明当成当前二进制版本的实测证明。

maps与sys.modules首末比较的是文件集合、设备/inode、权限、内核可执行类别及完整文件pin/metadata；不要求ASLR地址和原maps文本SHA相等。static_field通过vars/MRO读取属性；新profile显式拒绝Torch。原science模块顶层 `_PRELOADED=(np.linalg.solve,...)` 已在snapshot前触发linalg对象加载，不存在本审初步检查时担心的“fit才首次取np.linalg.solve”问题。

原Reader本地1024 opens/8192 calls/2GiB门保留。每512文件分片，最多8个Reader；ReaderBook在每次实际请求的预算更新时检查共享总账。before测得所有大小后，用原 `b+min(2^20,b+1)+1` 与 `ceil(b/2^20)+2` 逐件计算after预算，外加两次maps；没有只按Σbytes估算。每一阶段仍全读、EOF、首末metadata、cleanup闭合。

## 4. 新旧 freeze、成功 build/data 和科学路径

run_pen_pair.py的139–160行保留原compile schema、passed、错误/cleanup、四Owner与八wire、manifest/RESULT和独立artifact副本关系。它检查旧4511B build freeze/source_v3，而新source_numpy_v1使用自己的3375B freeze；二者没有被错误要求相等。

科学只执行保全副本 `compile_run_v3/execution_artifacts/inference`，并核其路径、pin、原metadata和原Cargo全pin接合。原target仅保留来源，不被重新要求作为执行依赖。原data_run_v1的manifest及输入/真实标签receipt按原函数完整读取、首末核同；没有重新解析ZIP或重跑data/build。

AUTH的runtime_H、runtime_publication和runtime_profile完整pin必须由Root在probe全收后填写，模板保持null/false。入口本身不重新解释整份PROBE_RESULT；Root对原H、manifest、science_thread_gate_ready和后端闭包的接受是明确的外层来源义务。新profile路径、两个输出根、pycache_prefix、AUTH路径与request参数逐项同值，未沿用旧缺失解释器。

8固定Python例、teacher/test两个原Owner、5888 sessions、35328 point、5888 paid heads、一次ridge、两次普通fit exp和两次原认证exp保留。每个认证argument仍为(-5,2)、(-5,1)各一次。数学核与顺序F64/Rust逐字门均未放宽；新数值环境可能改变fit值，不能预称旧环境逐位等价。

## 5. 预算复算和失败前缀

probe普通读取正常上界：
- 全源24件加AUTH，首末共50次文件读取；三输出读回共3次，总53文件。
- 普通源/AUTH均不超过1MiB，正常100个read calls；profile2、最多8MiB RESULT9、manifest2，共113。
- 返回字节上界 `2*(251380+262144)+(262144+8388608+65536)=9743336`；正常完整读取含53个EOF请求，9743389请求字节。
- bootstrap三次另账；epoch独立2GiB/16384 calls/4100 opens/2048文件/4096模块。普通byte_inputs限制32MiB/1024 calls，写16MiB；不是把Python隐式import读取计入该显式Reader账。

science原48MiB payload、52MiB连Owner目录、32次写尝试、6MiB RESULT以及600/480/540秒、2GiB、CPU100均保持。这些是上限，不是已证明足够的实际墙钟/RSS。原整体52MiB由受限payload加最多4MiB原Owner文件闭合。

probe在before完整后才有条件尝试after；失败的snapshot/query不重放。source_after、cleanup、WRITES未完成项和原首错保留。science内部在计算错误后仍核输入after和已开始epoch的after；入口继续记source/profile/compile证据after及原Owner八文件。晚期写入失败由H非零和stdout前缀保留，不能从较早RESULT的passed/completed字段宣布全部关闭。

两项计量范围必须保留：
1. 普通byte_inputs的累计read_bytes是返回字节，逐请求检查剩余帽；所列113/9743389是正常完整读取上界，不冒充异常短读的累计请求账。epoch的ReaderBook另有累计实际预约。
2. probe RESULT.byte_IO形成于最后RESULT/MANIFEST写入之前，正常最终计量在stdout.final_byte_IO；science也必须联看最终H和manifest。原继承的epoch returned_calls在文件读取finally累计原Reader的尝试增量，不能把异常前缀中的该字段解释为全部成功返回。

## 6. 本审未给出的结论

没有取得、生成或提前填入新的probe/science实际结果。没有断言当前系统每个库仍与Root先前观测相同；该事实须由本次预检建立。没有重做原Rust资格、科学数学证明、PEN模型训练来源或task质量评价。新的质量负结果必须原样保留，operation receipt、质量改善、完整物理价格和泛化仍为不同结论。

本次无建议修改；若实际profile、查询、预算或前后身份不满足，按原门保存失败，由Root评估明确后继，不自动扩大帽或重放。
