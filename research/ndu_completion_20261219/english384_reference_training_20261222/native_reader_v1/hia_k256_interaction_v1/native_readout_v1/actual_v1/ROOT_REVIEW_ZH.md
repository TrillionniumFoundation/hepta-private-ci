# K256 原生共享 ELF：实际调用与完整验收

原 H x230/1a2b903e092-49c7-d7b 成功退出，durable 与 terminal publication 完整，stdout 312 B、stderr 0 B，双 EOF。Root 按冻结请求仅派发一次，没有重派或新增 target 执行。

本次确实通过 SysV AMD64 ABI 调用了原13712 B共享 ELF，入口 k256_j。145个合法调用全部正常返回，六个越界调用全部触发原预期 SIGABRT。七个新子进程均完成 wait、ECHILD 与进程组消失检查。

## 数值结果

| 固定类别 | 实际数量 | 结果 |
|---|---:|---|
| 保存的88个两侧投影 | 88 | 原生J与原保存参考相同 |
| 合法域五点网格 | 25 | 独立BigInt参考相同 |
| 正负、交换、tie及邻点 | 32 | 独立BigInt参考相同 |
| 越界输入 | 6 | 原始receipt均为returncode −6，无return marker |

计算的是
\[
J=-\operatorname{RNE}\{7(\mathrm{left}-\mathrm{CUT})(\mathrm{right}-\mathrm{CUT})/2^{17}\},
\qquad \mathrm{CUT}=8\cdot2^{24}-8192.
\]
结果按u64二补码返回，最大实测绝对值962190118400。

## 完整来源

37个run输出共556770 B，材料化原回执6094 B，全部保全。Root核对了60个归档成员的完整长度与SHA、41项原H响应/字节/启动身份接合，并在审阅完整代码后运行1280项artifact-only检查，全部通过。

实际载入的runtime记录包含95个文件、78个module origins及66个文件映射。七个child、valid child首末与parent最终文件读核一致；入口地址绑定同一ELF的RX段和符号偏移。新source/freeze及原parent输入首末相同。完整归档与Root原始process_start回执均随本目录保存。

原审阅器有一项对象字段同形假设过强：三个proof输入只预先固定path/bytes/SHA。修正后的审阅逐一检查所有冻结字段，并保留实际新增metadata首末相同；原失败说明单独留存。候选和实际输出没有改动。

本次闭合的是这个已证明K256算子的真实有限原生执行环节。原181项SMT记录仍独立保留；本次没有新SMT、F32转换、encoder、拟合或完整actor/Cell运行。elapsed_before_final_outputs约2.107秒是本次过程记录，不作性能基准。

E64私有原始ZIP仍未在已检查位置取得；其定向lookup原记录单独保留。真实E64输入测试继续保持未执行。
