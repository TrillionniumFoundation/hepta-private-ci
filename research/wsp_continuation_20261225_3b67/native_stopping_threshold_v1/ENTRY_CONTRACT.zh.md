# 停止阈值原生入口：已冻结来源的两阶段资格准备

本文件只定义准备和资格出口；当前没有编译、菜单构造、oracle、Core、native、模型或策略执行。

## 1. 原件与修订

原目录 FREEZE.json 的 25 个成员保持原字。入口准备时只读发现 CASES.py 的 b_below_negative_scale 拒绝行只有四个 wire words，无法进入既定五字接口。这不是数值结果失败：此前没有调用 grouped_cases。prepared_rog_v1 保留 preparation_original/CASES.py 和原 FREEZE，独立 CASES.py 只追加缺失的 exponent=0；SOURCE_MENU_REVISION 和逐字差分保存发现与变更。40 个原手算阈值、20 个拒绝项的名称/状态、算法、参考、HIA 与预算都不改。元数据准备必须用 AST 检查每个显式 guard 的五字结构及完整 60 名称；不得通过运行构造器来完成冻结。

四个 RN64 helper 的 HIA 原字保持不变。新公开入口 first_stopping_threshold_rn64 是有界整数二分，不是常数次直接逆解。直接逆解作为独立参考，40 个成功例各调用一次；其他 20 例不调用逆解。参考内部核对相邻舍入格点，预期计数采用已知精确阈值的整数决策树深度，不另运行数值二分。

## 2. 固定接口与观测

readbuf40B 为 u、b、T 三个 F64 字及 strict、e 两个 u64。mutbuf16B 返回 first_t_word、actual_predicate_query_count。有效域保持 |u|,|b|≤2^e，0≤T≤1，e≤1020，strict∈{0,1}；数值比较把 ±0 视为相等。检查顺序 extent3、nonfinite1、domain4；内部不变量失败2。任何失败不写输出，输入只读，没有 workspace。

资格必须比对完整两个 buffer 的 extent 与 SHA、完整状态，以及成功输出的两个 u64。不能只验证阈值而忽略计数。菜单含 input_long41B，因此 workload 的 max_buffer_bytes 为41；若写成40，执行器会在原生入口之前拒绝这个本应检验 extent 的用例。

固定数量：60 个顶层参考请求；40 个直接逆解成功；状态0/1/3/4分别40/6/4/10。实际 evaluate 同一实现的两角色产生120 Core与120native，零 warmup。此举为字节一致组件资格，不冒充两个独立实现的证明。每个成功入口的 RN64 add 调用为2倍真实 predicate count；全部成功后的数量可由完整输出字节一致性推得，另标注并非独立 runtime primitive 探针。中途异常仅记录已保存的 oracle prefix；未完成 expected 调用内部的转换/舍入计数未知，不能写成零。

## 3. 固定环境、源门与阶段顺序

复用已资格 ROG /usr/bin/python3 的原解释器身份、Hepta311源码、204 support、121 active dependencies、原 linker 与 installation 三身份。完整映射保存在 reference/NORM_ENVIRONMENT_MANIFEST.json 及两个协议中。每次入口先核原证据、源码、依赖、原件版本；结束重新核验。此准备不探测云、不安装包，也不把 ROG 环境视作已迁移至 Colab。

阶段顺序为 source-only stage → 独立 compile approval → compile-only →可信原任务终态→完整目录 gate→根据真实 BUILD_RECEIPT/ELF 填充新的 qualification protocol→独立 qualification approval→数值资格→可信终态→第二次完整目录 gate。pending qualification 中 kernel 身份为 null；不得推测 Core 或 native SHA。任何自动生成的 approval/request 模板都不授执行权限。

source-only stage 只复制本次新目录并对既存环境作字节前后核验，不 import Hepta，不构造 service，不修改旧环境。stage 结果中的 installation 只是继承预期身份；实际实例身份在 compile 与资格入口验证。

## 4. 资源与静态上界

每例 Core 上限保持默认10,000,000；源静态保守界116,927，120次上界合计14,031,240。该和是 instruction 上界，不是墙钟完成保证。最大调用深度5，端点查询1加最多63次中点查询。0个新数据、模型、优化步、策略/PMF或业务阈值选择。

source stage：1 CPU、512MiB请求，内部 CPU30/35秒、AS256MiB、alarm60、外75秒。compile：同1 CPU/512MiB，CPU45/65、AS1GiB、alarm60、外75秒。qualification：CPU60/65、AS1GiB、alarm90、外105秒。原子进程的 CPU limit 不声明为整棵进程树合计 CPU 上限；保留 coordinator 和 finished-child 分别计时。原 reference 子进程最多60秒CPU/60秒wall、native最多10秒CPU/10秒wall，均与父 hard65兼容。

每一输出文件最多8MiB。父入口的 pre-RESULT 累计只作早期检查，不能作为最终32MiB声明；可信生产者终止后，独立 gate 对整个输出目录（含RESULT、数据库与日志）做两次完整一致的只读扫描。只有完整闭目录不超过32MiB才接受。gate 只读，不删除工件来凑上限。gate 收据在计量目录外且自身≤8MiB。

## 5. 失败与范围

未知任务只查询原 job/key；明确失败保留原件、已执行 prefix、实际终态及 cleanup。不得改菜单、重试新 key、换解释器、扩大预算或容差匹配。所有采纳字段为 null/false。通过也只说明这60个合成菜单与源条件下该组件的状态/完整字节一致性；不等于真实 E6 参数、全策略收益、状态表示修复、完整 λ 控制器或生产发布完成。
