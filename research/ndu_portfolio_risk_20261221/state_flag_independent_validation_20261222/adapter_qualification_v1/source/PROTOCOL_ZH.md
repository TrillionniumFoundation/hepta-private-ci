# 固定 MNIST 适配器的独立有限资格（SOURCE ONLY）
本稿仅预声明；未导入适配器/NumPy、未生成用例、未运行资格、未下载 MNIST。运行须在根代理读审、实际运行时身份绑定与发布完成后另行启动。
固定被测源：7780 B，SHA256 `d7a976707cbd91ec660844786106c9ac33e02f29cebaf37ec2a64ed2296b2091`。原源码及官方 PINS 不改；不调用其 prepare()，不读真实官方图片、标签或任何模型。
## 1. 精确有限计划
| 组 | cases | 命名 checks | 被测调用 |
|---|---:|---:|---|
| format | 13 | 15 | read_pinned 13 |
| geometry | 3 | 5 | area_targets 3 |
| corruption | 3 | 11 | fixed_corruptions 4 |
| 合计 | 19 | 31 | 20 |
共 4 个成功 case、15 个预声明拒绝 case；corruption 的成功 case 包含两次完整调用。运行门、文件身份、日志完整性不计入 31 个科学 checks。未执行前以上均为计划，实际数字只从运行记录填入。
format 两个成功 case 是完整 10000 行 image/label IDX，分别核全部值与 layout（4 checks）。11 个拒绝是：image magic、14×56 同 payload 字节数的错误 shape、extra、short；label magic、count、extra、short、label=10；压缩 SHA、压缩 length 不符。
每份 gzip 均由合成完整 payload 产生并保存，mtime=0；临时只替换对应 PINS 的压缩 size/hash，原 filename/header 不动。每次调用后 finally 恢复，最外层 finally 再恢复全部 PINS。坏 label count 的 payload 仍是完整 10000 行，从而直接触发 header 门。
拒绝必须为精确 ValueError 与预声明消息；错误类型、错误规则或意外成功均立即失败。原始异常与当前 case 保存，不继续后继科学 case。
## 2. 独立面积参考
单个 images 数组为 uint8[10000,28,28]：row0=0，row1=255；row2…9 的唯一 255 位于 (0,0),(0,27),(27,0),(27,27),(3,3),(7,7),(14,13),(20,21)。
row10 为 (i+j) mod2 的 255 棋盘，row11 为 (28i+j) mod256，其余行全零。labels[i]=i mod10。
参考不调用适配器权重或面积 helper：Fraction 求 [i,i+1] 与 [7a/2,7(a+1)/2] 的交长，两轴相乘并对像素值加权，除以 (49/4)×255。
参考在 area_targets 调用前算完；先转换 binary64 再转换 binary32。前 12 行存全部精确 Fraction 分子/分母，其余原像素全零故参考为零；比较全部 640000 个 binary32 字，另核 layout 与 returned weights=2×Fraction overlap（3 checks）。
保存 geometry_first.npz 的 images、target、reference_target、weights、reference_weights。两次错误 shape/dtype 调用各检查一次拒绝，共 3 cases/5 checks。此有限集合不等于任意图片的完整数学证明。
## 3. 两次完整污染调用
对 target 和其独立 copy 各调用一次，合计 20000 行；完整比较 x、id、sigma 的 shape/dtype/C layout/payload SHA256（3 checks）。
其余 6 checks 为：ids=2000000…2009999、二值 mask、隐藏像素为零、x 有限且在 [0,1]、sigma 属于 F32(.05,.2,.4)、两份 target 均未改。每项核两次返回，或核其完整相同身份。
第一次保存 corruption_first.npz 的实际 x、id、sigma；第二次保存三数组完整身份及 target 前后身份，不保存第二份数组副本。另两次错误 shape/dtype 拒绝，共 3 cases/11 checks。
原适配器真实 prepare() 产物只记录 sigma_identity，并没有写 sigma 数组；本资格额外保存的 sigma 不外推为真实转换已有产物。
固定代码的两次已完成调用对应：20000 个 SeedSequence/PCG64/Generator、20000 个 integers 输出、1280000 个 normal 输出和 1280000 个 uniform 输出。它们是源循环按已完成调用推得的输出数，不是底层 PRNG word 数、线程活动或 NumPy 初始化的 RNG 测量。失败调用的部分行数保持 unknown。
## 4. 源与运行时入口
源码闭包恰为两 Python、本文、RUNTIME_DRAFT.json，加 CANDIDATE_MANIFEST.json；执行前给该 manifest 的确切 SHA。独立 helper 以确切文件路径导入，不把源码目录放入 sys.path。
RUNTIME_DRAFT.json 的空 files 和未填路径是未测量草案，不能执行通过。根代理另生成位于 source 目录外的实际 runtime JSON：version=[3,14,4]、resolved executable、绝对 numpy_site、files={absolute:{bytes,sha256}}。NumPy 导入后另核实际版本为 2.3.5。
实际 runtime.files 应含解释器、选定 CPython/标准库文件、NumPy 全部实际 Python/扩展文件及相关选定库，特别含 PCG64/SeedSequence；以实际探测固定，不用版本字符串代替字节。此门限定所选文件，不宣称证明全部 OS、内核、BLAS ABI 或所有动态链接映射。
启动形式：固定解释器 -I -S -B -X pycache_prefix=全新绝对目录 qualify_adapter.py --adapter 固定源 --runtime 实际runtime.json --runtime-sha256 实际SHA --source-manifest-sha256 实际SHA --output 全新目录 --pycache 同一全新目录。
源码、适配器及选定 runtime 在 NumPy/被测源/helper 导入前逐项核验；NumPy 导入后和案例后，全部已加载 NumPy 模块文件必须在固定 runtime 表内。finally 对已成功建立的完整身份表再次核验，包括失败路径；原始首错不被后续核验失败覆盖。
-I/-S/-B 与新空 pycache 门避免本任务读取旧前缀缓存及写新缓存；入口既有 stdlib 启动先于脚本内门，外部固定解释器/命令/源码身份仍由运行收据约束。资格前后空 cache 检查不能泛称未发生任何系统级缓存。
## 5. 资源、失败与真实终态
H 直接运行一个固定 Python 进程，120 s supervisor /512 MiB MemoryMax；不套内部子进程、不下载、不安装、不启动模型。脚本从 main 起设 110 s 协作返回门，不能抢占 NumPy 或文件系统阻塞，外部 120 s 实际 OS 终态仍必需。
内存/耗时在 SOURCE ONLY 阶段未实测；保存的 gzip/NPZ/JSON 直接写新 owned output，不复制真实数据。任何超时、OOM、I/O 或身份错误原样保留，不能换 key 自动重跑。
每个 case 写完整 checks/detail 到 records.jsonl 并 flush/fsync；日志异常永久失败。第一例几何与污染 NPZ 单独保存，所有合成 gzip 保留。只保存现已执行的 records；首失败后不编造剩余结果。
RESULT.json 保存实际 groups/calls/completed_calls、首错/最后尝试、cleanup failures、源身份前后与派生循环数；MANIFEST.json 排除自身，覆盖所有已保存普通文件。最终 JSON/manifest/print 失败可能没有完整内部结果，必须保留原 H stdout/stderr 和非零 OS 退出。
通过须同时满足：19/31、13/3/4 调用、全部 checks、PINS 恢复、身份首末相等、空 cache、日志无错、完整 manifest，以及同一 H job 的真实 exit0/双 EOF/完整 durable terminal。仅 RESULT.passed 或计划退出不能替代实际退出。
## 6. 交付与限制
本批只交 SOURCE ONLY 原文、AST/字节记录、候选清单；没有真实数据转换或模型质量结论。后继精确 request/runtime 由根代理绑定后发布；这里未预造 H job 或运行成功值。
建议分两次小提交：qualification_cases.py+本文；qualify_adapter.py+RUNTIME_DRAFT.json+候选清单。完整原适配器字节仍保留。
