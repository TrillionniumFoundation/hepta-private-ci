# 原 tanh 完整冷状态已经存在：只读恢复与计划纠正

原始 twelve-context cold 包确实包含 tanh；后来的八 context structural/event
入口是子集。先前计划把“子集未提供 tanh”扩大为“需要重新从初态建立 tanh”，
这一假设错误，现撤回。没有因此执行任何 prefix forward 或额外模型实验。

## 原身份与唯一读取

- 原包：ROG `v2/cold_dynamics_complete_v1.tar.gz`，2,718,841 B，SHA256
  `9ba674a71afddc185bb6e75305aff025e6d58f57d31e6b562c0d1a8c655ec715`，完整单 FD 核验一致。
- 原 capsule manifest SHA：`2c1e88cb1bb7128b4341988871c1250df13518858de6d4af365ade3619944c10`。
- 原 CONTRACT SHA：`e3ca992e16a2ee78dfd4465c67a47fa623883286cbbc8ca1fde7af400cf8804a`。
- 原 arrays.npz 的 manifest 记录：`0d47bd223db9939e63cabd47a655bbf6b3769a6e7ec6ab4343b6cbf08b02e706`。
- 原 EVENTS fixture SHA：`0b1d58cccbfe873bee41676f03a7e1ee26b63c85417bece87902317d87ebee7e`。
- 只读 source/request 提交 `ee73471dc8e63feb3c379de7b6de38601fbc9995`；原任务
  `1a256ff3ad6-e37d-1d95e`，key `ca1a-native-kinetics-original-cold-inspection-v1-20261208`，
  request digest `a6a79217306489c4088b26b5d3d1cf2a528c4e5d93fd0c3ac8f97f282841316e`。
  reused=false，succeeded/exit 0，stdout/stderr durable+complete，未重新派发。

原包 89 个成员中，6 个 JSON 全字节抽取，92,685 B；不执行任何成员。
checkpoint 为 t=1.0 秒，三后端共 12 context、408 个完整数组描述：
H4×32、tanh4×36、linear4×34。四个 tanh 如下。

| 原 id | tick | state size | tracks |
| --- | ---: | ---: | --- |
| 860201__tanh__0.025 | 40 | 28 | real, matched |
| 860201__tanh__0.0125 | 80 | 28 | real, matched |
| 860203__tanh__0.025 | 40 | 28 | real, matched |
| 860203__tanh__0.0125 | 80 | 28 | real, matched |

各 context 元数据包括全部 parameters、geometry/clock、fast、两轴 eligibility、
slow 完整累计量和 marker/age、memory/head、归一化/metric 等 dtype/shape/raw SHA。
本次**未解码 NPZ，也未重新计算数组 SHA 或运行原 continuation**；原完整 tar
真实性与其中的 manifest/descriptor 已验证，实际加载时仍必须核完整数组字节。

原 runtime 是 Python 3.14.4、NumPy 2.3.5，完整 binary/build/SIMD/thread 记录已保留。
另以原 source_sha256 对本地 Git edcc499 的 78 个文件逐字节比较，全部精确相同，
读 461,918 B；未 import 任意模型源码。原 source/target/qualification 状态保持。

## 持久原件、资源与成本

只读任务先记录真实 MemAvailable/load，满足预设 512 MiB 可用内存门；
CPUQuota25%、MemoryMax256 MiB、nice15、timeout60s，与 root 的一次只读云对账并行。
原包不改；在独立 create-only 输出目录保存 source、容量观测、原 JSON 和 member index。

ROG metadata 包为 `v2/native_kinetics_original_cold_inspection_v1/METADATA.tar.xz`，
20,004 B，SHA256 `284323a4c528d3b374471efcb46964d53f418e3186629808b6897dbd70e2441b`。
一次 bounded read 到 EOF；版本 `66306:34787220:20004:1796755901318553714:1796755901318553714`。
本地 10 个成员共 152,988 B 均回读并核全 SHA，六个原 JSON 逐项匹配原 index。
全部 raw START/STATUS/READ、完整 stdout、空 stderr 和 chunk 原返回都在 `cold_inspection_v1/`。

读取任务 wall 0.18296266795368865 s、CPU 0.028314398 s；本地包恢复 wall
0.009476868995989207 s、CPU 0.009464646999999993 s。78 文件源核对 wall
0.2083769380042213 s，Git 子进程 CPU 未单独计时；不能把父进程 CPU 当全 CPU。
源码/request AST 准备成本及实际 H 往返也在原记录中；模型 forward、kernel、拟合、
teacher、future、prefix 重演、NPZ 解码均为 0。先前 872 fits、云 UNKNOWN 和所有
负结果的成本不因这次只读恢复而变化。

本结果关闭的是“新 κ 三后端实验缺旧 tanh 完整起点”的恢复缺口。
新 κ capsule 的真实 carry、三轴导数、cold continuation 和 native owner admission
仍需分别实现/验证；本次恢复不授 CURRENT，不建立泛化或采用资格。
