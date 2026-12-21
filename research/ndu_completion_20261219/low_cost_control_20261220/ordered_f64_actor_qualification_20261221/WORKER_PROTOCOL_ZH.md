# 固定 532 调用 worker（仅源码候选）

worker_checks.py 与 worker.py 尚未导入或运行。它们只消费前序真实关闭的 build artifact、三份固定 profile 和旧已保存输入；不执行模型、生成器、优化器、旧 NumPy、RNG 或任何验证/测试输入。

## 前置门与固定顺序

worker 启动前，build 外层必须拥有真实 Popen.wait=0、相符的 kernel return、完整 journal、ECHILD/observed=[]、源前后不变及完整清单；同一清单还要精确绑定内部 build result、HIA ELF 和 C ELF。只有内部 passed 不能放行。外层阶段 schema/字段在后继 collector 组实现；本组不把它假设为已完成。

先完整验证和读取 B 组旧记录，将三份参数各保存为唯一 2,328 B wire；这只是读取旧 raw 参数，不是再训练。A 组 cases() 仅在正式授权执行时调用一次以创建 58 个合成微例。依 ENVIRONMENTS 的声明顺序，每个环境依次执行全部 58 例，随后按照原保存记录顺序执行 300 个 retained 例（nearest_clear）。共 232+300=532，所有微例名称唯一，固定旧条目一个也不按结果选择。

worker 在实际加载两个库后读取本进程 /proc/self/maps，要求实际 libc/libm/loader 的解析路径和字节与冻结身份相同；不枚举其他进程。资源上限为 CPU 120 秒、地址空间 1 GiB、单文件 64 MiB、无 core dump。目标主机及全计划仍须 root 预先冻结、发布、授权。

## 每次调用与失败保存

在调用前构造自己的 mmap，计算独立 ABI/RNE 参照，并检查 A 组显式状态/分数/首项动作。原始 x、parameters、mask、布局、行号、完整 Fraction-RNE 中间结果和全部可读页 before，写入压缩 before_call 行并 flush/fsync 后，才进入 C capture。每次 C capture 只调用 actor 一次。

返回后先保存完整 u64、256 B fenv report 和所有可读页 after 的 returned 行，再做任何相等性判据；失败原返回不能被检查器覆盖。依次验证 C capture/完整 fenv 恢复、完整 u64、RNE 字节、输入/参数/canary 以及输出 32 B 的唯一写入边界。finally 关闭 mappings；关闭异常、未完成的 call、未满足环境条件均失败，不补调用。

完整正常执行预期 1,064 行压缩记录（532 before +532 returned）、532 行闭合记录以及300行新旧比较。gzip 完整 trailer 关闭后另执行 fsync；SHA/完整清单只在实际写入与读回后形成。FIRST_FAILURE 保存当前 pending 和已观察计数；初始化/内存/磁盘异常可能发生在完整记录之前，不能凭此补造成功或称每种失败都有完整 raw 行。

分别记录 capture intents、capture returns、C report 中实际 actor_called、逐条验证数、mmap 创建/关闭数。全部正常时这些调用计数恰为532，并且 mappings 全关闭。reference products/additions 是独立参照算式计数，不伪称执行了硬件指令观测或整路径 MAC 测量。

## 保留新旧语义差异

新 native 对独立顺序 RNE 参照是硬相等门。对60条拥有旧 F64 logits/softmax 的 saved 决策，另逐条保存新旧 logits bits、精确有理差、顺序首 argmax 与旧 logits 首 argmax/旧 rounded-softmax action 的差异。54个强制路线决策使用原 original_action；不把 prescribed action 当旧模型动作。所有旧 fallback 的模式、状态、预算/预留/实际费用都保留。

其余240条旧向量没有旧 F64 logits：只记录旧整数快域状态与新有限 F64 组件状态，明确两者域语义不同，不能以数值状态不同否决/删除，也不补跑旧 BLAS。合法新行为差异照样保留；不要求全部旧动作一致，不把组件成功写成部署等价、质量提升、性能提升或费用降低。

完成后重新验证全部源码/旧原件/三profile/两个库及实际加载运行库身份。通过本 worker 仍需要其父阶段真实退出与 ECHILD，以及最终外部工具 actual exit0/完整终态；尚未得到这些真实证据前不得称资格通过。

