# Storage-gap 数组 API 与只读执行冻结约定

## 当前包的边界

storage_gap.py 保持已通过12项作者控制的核心 SHA a48eb074824f36d172168d4c68495e4301fff809410f3c4560650e8f40cd0f5b。bound_storage_gap.py 只绑定调用者已经加载的数组并调用一次核心；它不打开 NPZ、不构造候选、不运行 decoder 或模型前向。真实文件来源由下一层冻结加载器证明。

已通过的8项绑定控制包括：手算绑定、array/parent/public-u 失配、其余字段改变（含 signed zero）、proxy失配后的部分核心计数、核心完成后数组被改、非little-endian宿主/错误核心身份、strided/unaligned视图、畸形schema/hex/trace复用。

## 数组接口

调用 bind_and_audit(groups,binding,trace={})。groups 必须恰好有五组：

| 组 | 必需成员 |
| --- | --- |
| coefficients | a0、a1、v、w |
| analytic | C、D |
| original_fields | base_w1、base_b1、a1、b1、base_w3、base_b3、a3、b3、base_ln_weight、base_ln_bias |
| final_fields | 同样十字段 |
| candidate_aux | u、selected_rows |

coefficients 从已经冻结的系数归档取值，不重新提取系数；candidate_aux.u 是形状(1,)的存储F64数组。scalar u 的位模式应与成功公共结果中的 u_binary64 一致；proxy必须取同一存储u的 binary64_u_exact_proxy_energy，不能取 exact_chosen_u 的目标值。

binding 精确包含 schema、parent_id、groups、u_binary64_bits_hex、proxy_energy。schema固定为 hepta.storage-gap.bound-arrays.v1。每个数组身份只有 shape（普通整数list）、dtype（str(dtype)）、sha256（C序字节）。这与原 global_bindings.array_records 的记录格式一致。parent_id 为原十字段身份表的 sort_keys=True、separators=(',',':')、ASCII JSON 的SHA256。

u_binary64_bits_hex 是存储F64的64位无符号数对应的16位小写hex字符串，不带0x。proxy_energy包含已约分的 numerator_hex/denominator_hex；可携带原公共记录的decimal_lower/decimal_upper显示字段，但数学比较只使用精确分数。

适配器先核验little-endian IEEE binary64宿主和核心源码SHA，再逐项核验28个数组、十字段parent、物理布局和其余八字段逐位不变。核心只调用一次，调用后再核验全部28数组及核心源码。成功记录因此有56次数组身份核验、8次其他字段比较、1次核心调用。array_bytes_hashed只表示交给内存哈希的逻辑字节数，不是磁盘、网络或物理I/O测量。

核心的两块 total 在其余八字段位保持后，可解释为本次十字段参数集合的实际更新平方范数；不将这十字段自动等同于整个LLM的所有参数。

## 文件加载器应冻结的实际来源

实际只读加载必须恰好涉及四个NPZ，各解码一次：

| NPZ角色 | 用途与身份来源 |
| --- | --- |
| 原始input | 提取同一个parent的十字段；完整数组记录来自原input manifest |
| 原始analytic | 取固定C/D；数组记录来自原解析归档manifest |
| 冻结coefficients | 取a0/a1/v/w；完整六成员身份来自新candidate manifest |
| 唯一新candidate | 取十字段、rows和存储u；完整十五成员身份来自新candidate manifest |

不需要读取旧candidate NPZ。读取原parent的映射函数必须来自明确冻结的既有helper，登记实际源码路径别名、完整SHA和函数名；禁止依据猜测重写映射。helper及其转移依赖也必须列入源码冻结清单。

请求还要绑定原input manifest、原解析归档manifest、新candidate manifest、成功公共结果及已得到的strict公共结果的完整文件SHA。各NPZ必须先核完整文件身份、再用allow_pickle=False解码，核完整成员集合和每个数组身份；调用后重新核相同文件身份。不得把文件大小相加冒称实际I/O字节。

外层从新manifest和公共结果构造上述binding，再将各归档的必要成员引用传入数组适配器；不运行系数提取、优化器、候选构造、权重apply或decoder。源归档中的q0/q1、left/right、targets等额外成员应完成其原manifest身份核验，但不作为新的重计算依据。

## 固定执行配置与失败记录

唯一实际只读执行配置为1 CPU、单线程、512 MiB地址空间上限、180秒墙钟/CPU上限；stdout/stderr和输出文件上限必须预先冻结。Python/NumPy版本、字节序、线程环境、实际affinity和resource limits必须在子进程中读取并记录，不能只抄请求值。

operator保持前台单次执行，禁止自动重试。分别记录submission attempted、child started/completed、四个NPZ load attempted/completed/identity-qualified、一次parent映射、一次bound adapter与一次核心调用。每个阶段先挂载trace/ledger再开始工作，异常、超时或输出失败均保留已知部分；进程硬终止后无法获知的子阶段不能推断为成功。

外层总wall/user CPU/system CPU/RSS包括导入、四次归档解码、所有身份核验、精确整数计算和序列化；内部阶段计时是嵌套分解，不能再加到总成本。上述资源配置和4次NPZ是后续实际协议，不是本包已有实际执行记录。

## 冻结与状态

当前核心和数组适配器具有独立的作者合成控制原始日志及前后源码SHA。source冻结应包含核心、适配器、测试、控制记录、证明/API说明、加载器/operator及其控制、既有parent helper依赖，并保留根独立审阅结果。

冻结摘要及原/新输入身份未经完整复核前，不执行真实数组审计。完成时由根节点发起唯一只读实际调用，结果另存独立审计目录并绑定源码freeze与请求SHA；不会把已有候选构造或strict审计重新计为本模块的新实验。

