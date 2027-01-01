# Native176 bridge：40调用一次控制执行合同

状态：SOURCE_ONLY，尚未执行。原两桥接模块逐字复制且SHA不变。只有Root在全文审阅本包与SOURCE_FREEZE后才能准入一次正常运行；本协议不调用真实runner、Core/VM/ELF或模型。

## 1. 唯一目的与输入

验证固定Native176 geometry能否转为generation=2的6272 B变量索引body，保留66对闭球严格分离见证；验证真实runner返回schema的合成检查不会把ABI高32位错误当Cell索引。没有复跑Variable24/Native176、分词、模型、RNE权重构造或旧query。

| 输入 | 字节 | SHA-256 |
|---|---:|---|
| NATIVE176_GEOMETRY_6528.bin | 6528 | 031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d |
| NATIVE176_CANDIDATE_ROWS_18432.bin | 18432 | b7b9ad7b51183facad448d451d29adc5bbbc4b47ac9f0f72e030af43eded924a |
| PARENT_ROWS_1536.bin | 1536 | c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab |
| QUALIFIED_ROUTER_22224.elf | 22224 | 4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2 |

四数据合48720 B。body与parent从已发表factor输入的base64原字段解码；candidate从保留ROBUST_CONSTRUCTION.json的candidate_base64字段解码；ELF从已保留原文件逐字复制。输入原文身份、字段及物化方式见INPUT_ORIGIN_V1.json。该准备仅字节物化/核SHA，没有量化、数值构造或执行ELF。一次Git二进制fetch的UTF8限制失败也保留在原件来源记录，未被冒称成功。

source/native176_geometry.py仍6864 B/3bd81b50…；source/hia_index_wire.py仍7178 B/e9b68fc1…。所有源码、协议、运行时说明和输入由SOURCE_FREEZE绑定，owner与child均在前后重新读取核对。没有monkeypatch生产常量、降低身份门或伪造真实来源。

## 2. 固定控制：40入口、16返回、24预期拒绝

完整手写预言沿已审ONE_SHOT_CONTROL_PLAN_V1_ZH.md，源码固定为五组：

1. 12个Q16位型literal：符号零、最大次正规、0.5/1.5/2.5 ties及负号、±256、超域、Inf、NaN；9返回/3CENTER_DOMAIN拒绝。
2. 4个pack_geometry：唯一有效原件generation=2；少1字节、首字节xor1、generation=01三个前置拒绝。成功预言1536生产量化、8448生产距离坐标、66对、1536中心写入和6272 B。
3. 3个verify_stored_weights：原件返回；candidate或parent首字节xor1分别按固定错误拒绝。
4. 7个make_call：原generation2；仅测试header改为8589934593，必须拆为lo1/hi2；以及错误ELF、query长度、body长度、generation、bool timeout五拒绝。测试header明确不是生产body。
5. 14个accept_result：miss、最后Cell、query域错误回父三个返回；invalid body/allocation/generation/未声明码、ABI高32位错误真实schema、UNKNOWN、晚终态、post-exit字节不符、重复计数、bool和超u32共11拒绝。

没有源级随机生成、扫描或额外参数选择。12个量化literal expected与14个合成返回schema为手写固定记录。所有合成记录外层标FROZEN_CONTROL_NOT_AN_ACTUAL_NATIVE_RECEIPT；不能把它们当真实HIA终态。

独立oracle只核唯一packing：由F32 significand及e−134移位直接量化，与生产公共2^-149/divmod实现不同；另1536量化、8448距离坐标及66证据比对。未导入旧router/旧资格。任意合成roster会先被生产SHA门拒绝，控制不伪称覆盖了这些roster的内部重叠分支。

## 3. 拥有者、资源和正常终态

run_once.py使用create-only输出目录作为一次尝试排他标记，现存目录即拒绝，绝不清空或重用。它只fork一个直接child，child setsid后exec同一已pin CPython，以-I -B -S运行run_controls.py。child自己核全部资源和来源，再compile/exec两份已验证纯标准库桥接模块。

child CPU soft9/hard10秒，AS128MiB，单可用CPU affinity，core dump为0，每文件FSIZE262144 B。15秒全局正常准入截止从owner入口开始，覆盖前置读取、child等待和正常结果核验；观察到晚终态或晚验收即失败。清理只使用finally内共同的最多5秒绝对截止，不给每次reap重新分配5秒。

owner用wait4取得完整child用户CPU、系统CPU、RSS及退出状态；记录从fork前至wait4返回的child wall。正常完成还要求owned进程组消失。fork attempted却没有已知终态保持UNKNOWN，CPU不能记0；只有已收wait4才记录该child实际费用。异常路径不重启；已知晚终态也不转成功。

这些是普通父进程监督，不能保证owner自身SIGKILL/机器故障后仍能写最后回执。owner最终序列化、fsync和stdout不在其prefix计量内；外部调用者须保留原进程终态并设置独立观察上限，不把prefix wall冒称外部完整wall。

RUNTIME_BINDING固定当前CPython3.12.16完整sys.version与13,363,368 B解释器入口SHA；owner前后各读一次，单读上限16MiB。这不是1MiB输出上限的一部分，也不是完整stdlib/动态库安装封存。没有ML依赖、安装或网络读取。运行时审计hook禁止control内fork/Popen/native动态加载/socket和torch/numpy/transformers/safetensors/hepta导入。

## 4. 原始留存与失败口径

输出总上限1MiB、最多16文件；CONTROL_RESULTS_V1.json<=262144 B，stdout<=262144 B、stderr<=16384 B。child每文件硬上限262144 B，owner监视并在终态再次检查；超过任何门都不是通过。

固定输出包括：

- INTENT_V1.json：唯一child命令与预算。
- child.stdout / child.stderr：原始文件，不按成功截断后重写。
- science/PACKED_BODY_6272.bin：唯一有效原packing返回的完整body。
- science/CALL_GEN2.json、CALL_SYNTHETIC_HIGH.json：两个成功make_call的完整参数记录，未执行。
- science/CONTROL_RESULTS_V1.json：40项输入前后身份、完整合成result/异常code/caller trace、全部66证据与计数、source/input前后、partial失败和过程prefix费用。
- OWNER_RESULT_V1.json、OUTPUT_MANIFEST_V1.json：完整监督终态、wait4费用和逐文件身份；manifest明确不自包含自身。

为了不重复膨胀数据，控制报告里的bytes参数按完整输入文件身份引用；bytes_hex字段按身份引用，两个完整成功wire对象另以原JSON文件保存。变异只有预声明的截断、首字节xor1和generation header替换，其精确规则均在冻结源中，输入前后摘要仍逐case保留。packed原字节不被摘要替代。

每case attempted先记，普通返回、异常和validated分别记。错误预言也须完整比对异常类别与代码；任何意外错误会保留已完成及当前case，然后停止，不继续依赖缺失packing。硬kill可能没有child最终JSON，owner必须报告不完整，不补造40条成功。没有以partial archive宣称全raw的路径；本包不生成ZIP副本。

## 5. 不外推的范围

控制通过只说明这组固定geometry及明确传输边界。没有新runner调用、ELF资格、Provider推理、generation lease/CAS、13种full-head或76参数恢复；这些仍由indexed12组合包独立实现/准入。原Native176 matched通过与historical失败都不变。

本包新增执行计数当前全部为0；AUTHOR_AST_ONLY仅语法读取，不是控制运行。冻结后Root按REQUEST_V1.json唯一命令决定执行，不自动排队、不复用已有输出目录。
