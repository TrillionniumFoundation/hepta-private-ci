# Unit9 块内 CSE：实际资格通过，完整路径仍较强 Python 慢

## 已得到的结论

这一版只对固定 Unit9 Core 做块内公共子表达式复用：保留首次常量/有检查乘法，后续同类型、同实参、同属性节点改用已有 SSA 值。原有资源操作、控制流、循环、所有输入检查、唯一导出入口及字节 ABI 保持。原 1227 个 IR 操作保留 985 个，复用 220 个常量和 22 个 checked mul。实现与完整节点映射已在源提交 b188da78200efecb4a4c2cd8b67f44b1ed94e0e1 冻结；这份报告记录其后唯一一次实际实验。[冻结协议](candidate/PROTOCOL_ZH.md)、[节点映射](candidate/NODE_MAP.json)、[首次溢出语义](candidate/CHECKED_MUL_FAILURE_SEMANTICS_ZH.md)。

prepare、build、qualify、actual 四阶段均明确正常完成，内部 OS 终态、唯一 reap、没有存活的被拥有子进程，以及外层正常 H 进程的持久终态均通过。24 个有效 native 案例、42 个 native 拒绝案例和 20 个 host 拒绝案例全部符合预期；两份原始 B 前缀的所有实际输出，与两种强 Python 大整数 Gram 基线逐值和规范序列化字节相等。[完整公开结果](RESULTS.json)。

**性能结果仍为负。** 下表使用预声明的包含公共序列化的 wall 时间，每种算法、每个父本 4 个已测样本；预热单列，不混入中位数。

| 真实输入 | native 完整路径中位数 | Python rowwise | Python columnsum | native / 较快 Python |
|---|---:|---:|---:|---:|
| configured_parent，32×32 | 6.4513135 ms | 2.1061355 ms | 2.1883435 ms | 3.0631046768 |
| latest_retained，32×32 | 6.4181870 ms | 2.0620330 ms | 2.2771700 ms | 3.1125529999 |

同源旧 Unit9 对应比值为 3.0708288881 和 3.1238138636。新一轮 native 绝对中位数分别是旧值的 1.5200 和 1.5028 倍，rowwise 则为 1.5239 和 1.5082 倍。双方绝对耗时一起变化，因此不能把新旧比值的小差别归因于 CSE，也没有统计显著性或训练速度结论。本版未重新运行旧 Unit9 或三 Gram R2；旧负结果保留。[逐样本原数](COST_SAMPLES.csv)、[独立存储样本重算](STORED_COST_REVIEW.json)。

## 本次实际工作量和来源

四阶段总计 76 次新 native 调用：66 次资格、2 次真实预热、8 次真实测量。prepare 为 24 个有效合成例计算了大整数 oracle；actual 的两种 Python 基线各执行每父 1 次预热加 4 次测量，共 20 次真实 Gram。合计 44 次大整数 Gram、1 次新 HIA build、0 次模型加载、0 次模型前向、0 次训练。没有隐藏预热或重试。

输入仍是已封存的两个原 B 的前 32 行、前 32 列，经精确 dyadic lift 得到的单位权整数。域限于奇有效尾数至多 53 位、尾数位数加 shift 至多 124 的整数；一般 124 位整数未被纳入。分母指数 248，九个 31 位 limb 的宽输出仍在 host 上绑定规范序列化。该实现不替代 Typed 来源验收，也没有完成全部物理先验 M。[原数学与域](candidate/THEORY_ZH.md)、[桥接实现](candidate/bridge_f64_unit_gram9.py)。

本次仍通过正常已配置 H 进程接口执行；没有声称 Colab 或 Kaggle 准入。每阶段重新核验 23 个冻结输入和原空间门，未修改生产、原未知请求或账户归属。固定编译器为 4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05 的同一 55 文件闭包，未因主分支变化切换工具链。

## 源、编译产物与原始输出绑定

- 原 Core：293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f。
- 新 CSE 原始 JSON：408018 B，2e8d026d9c01e6b6f9a2328ff1d5bd4a1960623b4fbc5498bab310cc4b4ef089。
- 官方规范输入：142902 B，d3c20e5e751dee8ea5ac013221959771114a45c2a980554fc456abb21b30b431。
- 实际共享库：67056 B，2b06d136df5c4313ba97e70c20b3762c7fcb61338e00d98d7b247bc56adc6450。
- 新机器 text：53544 B；原版为 58010 B。

规范输入 hash 与原始排版 JSON 的 hash 不相同。独立绑定只删除字符串外的 JSON 空白，完整保留大整数十进制字符，得到官方 input/core hash，未用会改写大整数的浮点 JSON 再序列化。[绑定回执](SOURCE_TO_BUILD_BINDING.json)。

| 函数 | 原栈帧 B | 新栈帧 B |
|---|---:|---:|
| unit53_shift_term | 3392 | 3104 |
| unit9_accumulate | 6320 | 4880 |
| pft_unit_f64_gram9 | 3600 | 3376 |

三个实际帧大小均与源码阶段的推导相同，但静态减小不自动等于运行加速。ELF 仍只导出 pft_unit_f64_gram9，只保留 abort 未解析导入；两个有前置条件的内部 helper 没有外部入口。有限资格不构成通用编译器 refinement 证明。

两份实际宽输出仍分别为 40652 B / 87d51412ee453c002cef5ff4bfdd64ad0d28a0e725226813239c1649d9f717c9 和 40653 B / 02e29570ab6317d250f1723b2ded822a4cf97b9776b41d586f2577be7e52aa31，与旧 Unit9 和之前三 Gram R2 完全相同。资格覆盖包含 address-wrap、partial-overlap、全输入 allocation 不变以及输出宣告工作区之外的全部字节不变；拒绝状态同时核高 32 位 ABI 与低 32 位 Core。内部错误可以已经改写 workspace，不能把所有非零返回混称为无写入拒绝。

## 全部成本和计时范围

| 阶段 | 递归被拥有进程 CPU | 外层观察器 wall | 峰值子进程 RSS |
|---|---:|---:|---:|
| prepare | 0.452438 s | 0.543875 s | 51920896 B |
| build | 1.349506 s | 1.390648 s | 56815616 B |
| qualify | 0.433746 s | 0.918099 s | 52277248 B |
| actual | 0.613871 s | 0.769110 s | 51552256 B |

递归 children CPU 合计 2.849561 s；观察器自身 CPU 合计 0.002960968 s；四个观察器 wall 相加为 3.621732344 s。worker 自身成本已包含在递归成本中，不能再次相加。编译单独记录，没有均摊后隐藏在四轮样本里。正常 H RPC 传输等待不属于这些 worker 时间。[逐阶段限额、终态和成本](RESULTS.json)。

native 完整路径包括精确输入域检查、odd53+shift 编码、两个真实独占 allocation、一次 FFI、全 allocation 边界检查、九 limb 解码和输出范围/对角检查；公共序列化额外单列且计入最终比较。原始数据读取与 hash、已加载 ELF 的首次装载、持久日志和 allocation 文件写入由外层阶段成本覆盖，不在每次调用的小窗口里。没有暗中缓存输入、复用 allocation 或把 native 专属工作移到计时之外。

部分短 serialization_cpu_ns 为 0，CPU 样本还有接近毫秒的跳变，不能据此宣称序列化不耗 CPU。比较主指标是预冻结的 including_serialization_wall_ns。

## 现有计时能支持的下一步判断

本次 FFI window 的中位数为 4.4221475 和 4.396269 ms。它包含 ctypes、实际选择的字节 wrapper 和 Core，不是单独 ABI 开销；已有字段不能进一步测量分开三者。[全部 FFI 窗口](NATIVE_WINDOW_COSTS.json)、[样本重算](STORED_COST_REVIEW.json)。

将现有四轮均值机械分成“FFI window”和“其他 host 工作及序列化”，后者分别为 2.057464 和 2.02855025 ms，已接近 Python 均值 2.106729 和 2.06122875 ms。若假设其他工作完全不变，仅靠缩短 FFI 追平 Python，剩余 FFI 预算只有 49.265 和 32.6785 μs，约需 88.18 和 134.21 倍窗口缩短。这只是对既有样本的反事实预算，不是性能预测、置信区间或新的测量。它说明继续仅删除少量重复 SSA 节点，不能作为闭合完整路径成本的依据。

后续可读源码与机器码，检查固定九 limb 循环、动态索引检查和栈中间值；任何新算法、缓存或批处理都应另行固定协议，给两种强基线相同缓存权利，并保留首次处理、序列化和全部调用成本。本报告没有触发下一版编译或 native 执行。

## 原件、复核和公开范围

完整私有原件归档包含 379 个成员，总解压字节 11638481；ZIP 为 1188432 B，SHA a619bb03617b2bf47e0fde5954fc3c736705a108eeb2f5d5491ad0affb625e2c。打包过程核了 320 个文件的前后身份，逐成员往返读取成功，随后 19 个版本固定传输块与全 ZIP SHA 独立核对。打包 work CPU 0.169321917 s / wall 0.214008372 s，单列于科学阶段成本。

公开内容只含源、聚合结果、既有标量计时、身份 hash 与审阅说明。完整 B 输入、allocation 字节、具体账户/路径回执保留于私有归档。源审 peer 的范围是两个 CSE 模块的全文静态阅读，不冒充重新遍历节点映射或新 native 资格。[独立源审](independent_static_peer/INDEPENDENT_CSE_STATIC_PEER_ZH.md)。本版已有存储样本算术复核；完整新 allocation 原件的独立 byte peer 在本报告第一次发布时仍待 root 完成，后续可追加，不回写原科学记录。
