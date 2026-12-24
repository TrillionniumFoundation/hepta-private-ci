# 同一 actual image 的三叶子局部检查实际完成

实际 H `1a2a8db058d-d253-1e1e9` 退出0；complete、durable、terminal confirmed与双EOF均已取得，无超时/取消。18个固定资格案例全部通过；三个原叶子f4/f6/f11各完成原五义务，合计15次真实Solver.check，3 SAT与12 UNSAT均符合预期。

33件原始输出共128365 B已由Root全文读取并逐件SHA核对。ZIP保存全部33件未改动原字节，包括15份SMT查询、15份实际结果、LOCAL_PROOF、RESULT和原OUTPUT_MANIFEST。ZIP为标准STORE，不改写原件；ZIP时间固定1980-01-01用于可复现封装，不冒充源文件时间。Root逐成员SHA及结构核验后，写入远端再完整回读相同；没有再次运行SMT。

| 叶子 | 解码指令 | 展开Core操作 | 机器路径/步数 | 最大私有栈字节 |
| --- | ---: | ---: | ---: | ---: |
| f4 | 33 | 5 | 2 / 32 | 696 |
| f6 | 132 | 17 | 5 / 130 | 1000 |
| f11 | 524 | 106 | 16 / 699 | 2296 |

f11的106操作和17个processed blocks是路径展开计数；原源结构仍为13 blocks/70 ops。原完整flat image的SHA仍为01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742。1080件原编译依赖每遍35976762 B、六原输入及本检查源码首末身份相同。实际solver4.15.4的两个完整身份见ROOT_REVIEW.json。

局部结论必须连同已冻结LOCAL_CHECKER_CONTRACT_ZH.md解释：代码在执行期间不可变，并与可写result/stack区分离；私有ABI和活内存、非回绕/分离范围、精确offset到达都是模型前提。原LOCAL_PROOF的assumptions没有逐字重述代码不可变/分离两项，因此ROOT_REVIEW明确附上；原输出保持原样。文件SHA不能证明实际映射权限。

caller到offset/参数准备、其余12函数、三缓冲区全链、硬件ISA模型及公开flat服务接入仍未闭合。whole-affine、hardware ISA、production adoption与serialized receipt execution authority全部为false。没有Native、模型或新编译调用。

内部proof wall3.8760746258776635 s、入口stdout前4.469048052094877 s；显式入口读取73201910 B/2305读，预留73204215 B。库内部身份读取未实测计数字节。这些是本次局部验证的记录，不是模型推理或训练加速结论。
