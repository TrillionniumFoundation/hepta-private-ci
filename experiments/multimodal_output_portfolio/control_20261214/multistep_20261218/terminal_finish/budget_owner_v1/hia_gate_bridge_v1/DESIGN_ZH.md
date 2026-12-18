# 已验证 HIA native gate 接真实共享 owner

本切片复用既有6785项验证的native字节，在已实际闭合的noise→k1→k7→paid FINISH路径前执行3次决策。当前只有事前源码/协议和只读ELF检查；没有加载此library、调用native或运行新模型。原schema成功切片为源94a5bdc0、证据8b915fe7、16实际调用及12组独立audit。

## 复用字节与兼容性

原native源19b08df6d48487ed2329d9c6eab7b0596932af30，上游Hepta e38e998b0a7c3cccc546a2867706134036081ccd。既有ORIGINAL_ARTIFACTS.zip的SHA256为ded6a9544f885738c96d767054c7d0caca0e0c6e7e62d7307044cfab1a575595，其中muni_gate.so为13728字节，SHA256 784f46fa14700d775369fe57cde39b8413f1007bcfc8cfe706ffe5046c0fc2a4，Git blob44e30028f9dd1ddcf5b9aa829cd92d31379f74a6。本目录仅复制该原件，无重编译、链接或二进制修改。

实际只读解析显示ELF64 little-endian、ET_DYN、EM_X86_64；导出select_muni_action，libc.so.6依赖及abort@GLIBC_2.2.5，GNU_STACK为RW而非可执行，无INIT/FINI动态条目。既有desktop运行回执为Linux x86_64/glibc2.39，静态ABI前提一致。新环境中的实际dlopen和调用仍待冻结执行；不会因失败而调整权限、native策略或替代binary。

固定SysV ABI为u32 select_muni_action(i32 k,i32 B,u32 H,i32 s0,i32 s1,i32 s2,i32 s3)。第7参数仍按既有native验证的stack ABI。先验证Python exact int与范围，再传ctypes，拒绝bool/截断；library使用RTLD_LOCAL|RTLD_NOW。共享对象实际加载发生在schema准入之后、Torch/model加载之前，并单独记录HIA_ADMISSION。

## 唯一路径与真实预算

| 当前k | owner剩余B | owner导出H | 四个固定score | native ID | 实际动作/新NFE |
|---:|---:|---:|---|---:|---|
| 0 | 16 | 3 | 0,2,1,-1 | 1 | advance到1，2 |
| 1 | 14 | 2 | 0,-1,2,-1 | 2 | advance到7，12 |
| 7 | 2 | 1 | 1,-1,-1,-1 | 0 | FINISH，2 |

score在观察前固定，只用于本次接线验收，不是学习到的NDU Q值。native返回的ID映射成实际advance目标，不能丢弃返回值再无条件执行旧目标。与登记ID不一致或返回unsupported/INVALID则在本动作模型调用前失败。

B来自同一live owner的remaining_unentered_calls，H=3−已完成事务数量。H不是每次重新传入的常数，不是内部u或墙钟。gate先用真实cursor的state/binding SHA和Checkpoint经restore_checkpoint校验当前revision；owner必须inherited0、cap16、reserve2。该桥只承认k0/k1/k7这条已登记路径，不把原gate支持的action3或k25称为已接通。

在每个continue前，gate的c+2≤B与owner.begin的同一整数储备检查相符；FINISH c=2≤B。实际begin再次核验同一个token，故选择与开始之间若revision变化，原owner会在decoder入口前拒绝。native函数仅选动作，不授予预算、不计入decoder NFE、不恢复failed owner。选择前后owner及独立meter均须完全不变，执行后才推进owner和H。

## 验收与费用

新一次真实运行仍从原noise重新付16 batch NFE、128 sample NFE、8,782,872,576 Linear MAC；原owner/adapter/continuation/schema准入/权重/张量后端不变。3次真实FFI调用另记entered/completed、完整7参数、ID和实际时间，不冒充decoder或GPU工作。保持SCIENCE240秒、AUDIT30秒、外层300秒、4GiB、单线程、100% CPU和nice5。

原六项零调用拒绝、原12组独立audit原样复用。只增加两个决策接口检查：旧revision与closed owner必须在FFI及模型调用之前拒绝。新独立读者不导入gate/owner/model，只读旧12组输出及3组新增证据：精确binary/ABI准入，3次native结果与真实事务的同owner/费用/目标耦合，两次零native/模型调用拒绝。原终端事务schema的checkpoint/required_new_calls/owner已从本次真实结果核对，不套用continue的owner_before字段。

HIA_ADMISSION、HIA_CHOICES、HIA_AUDIT与旧所有原件一起保留，包含失败/部分ledger和native/decoder分开计量。科学成功、源码未漂移后才一次独立audit；不重复6785门槛，不自动改源/容差/score或重跑。若native trap终止进程，保留外层及所有已落盘原件，不声称跨进程或任意异步取消恢复。

旧schema失败2次与已成功16次始终保留，不能由新运行抵扣。更早unknown继续另列。这是既有HIA整数决策边界与真实owner的串联，不证明native张量计算、学习策略质量、Merton同时组合最优、跨进程journal或完整全模态训练。
