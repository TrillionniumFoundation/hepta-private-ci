# Phase-type 概率域修复：一次有限功能门实录

## 结果

固定 c35d156a427628d229815809c625285c86841741 的原始源码确实暴露了已指出的不一致：4 个定向方法全部出现 AssertionError，共 14 条失败子记录，0 error、0 skip。原红组 worker 真实 exit 1，作为预期失败保留，不改写为“4 passed”。

同一冻结修复的绿色组执行原 test_model.py 的全部 13 个方法和新增 6 个方法，**19/19 passed、0 skipped**。包括原有“冷 Python 进程读取实际存储权重/状态”的方法，未改成 mock。外层唯一请求实际 exit 0；原 session 91842，终态 chunk e86db9。

本次只运行小范围功能/数值回归，没有调用旧 task panel 的 simulate 或 qualify.run，没有生成/重放 6000 episode，没有运行新的 HIA 算术。新增 native 对照仅调用未变 adapter 的真实 host pre-entry 拒绝路径，未装载 CDLL 或安装替身算术。

## 实际修复

model.py 仅 3 个生产 hunk：state mass 与 evidence 的上界从 1e-12 收紧到原 native 的 64*eps(binary64)=2^-46；同时加入逐分量 p<=1 检查。native.py 与 HIA 算术源码不修改，没有重归一化或 clamp。

原反例 (1/4+2^-42,1/4,1/4,1/4) 和位于边界外的 ±(2^-46+2^-52) 均在修复后拒绝。质量仍在容差内但单分量超过 1 的 [1+2^-52,0,0,0] 也拒绝。±2^-46 的含端点质量界、四个角点及负零角点继续接受并保持 checkpoint/restore 的实际 binary64 字节。evidence 上界及最小正 subnormal 也通过固定控制。

RUNTIME_ID 本来就是 model.py 文件 hash，故修复产生新 runtime 身份；旧 source/runtime 的状态仍按原身份门拒绝。权重 schema、F32 参数字节和权重身份算法未改。不能据这次 19 方法，把旧 6000/6000 的任务质量资格归给新 runtime，或声称模型已经采用。

## 源码身份与原件

- 原 model.py SHA256：ae7d31f0a71ad8734af39e203930b322a46202cba63d5969a0d4e8aba5e0facd。
- 受测修复 model.py：50a5746c71183e3bdb04aac4aa5039a5df25922e926f42be08a16ba9fb142d70。
- 新测试文件：d435588c4465429e1c9b56eddf10c7722ac0008e2d6fd55ae663aa400eebb554。
- 未变 native.py：3a7493689f7c62b33733de20beb672677a71d8a4b0f83b5963daf10a012c377a。
- 原候选包：069bd2fb2edb7bd5c60b24efbf819f6af465d541。
- 独立执行包：107a91e0aa19572ae099b4f2d9db4809f81dc800。
- 原 plan SHA256：fce60546810da3676d392a477e14f91ebf22f7588b8281f40b79d13e47ced248。
- 实际外层 RESULT：e6fd016ae69842c9ce56c7bfac1ee28d60013ff0f875bef119abc0fa5434575d。

原运行目录共有 22 文件、140197 bytes，含完整红/绿 stdout、stderr、生命周期、来源及所执行源码。 source/environment 的 before/after 相同。外层结果、两个 worker 结果和实际方法列表逐项读取；本次仅一套执行，未在成功后重跑测试。

## 费用与生命周期范围

外层从 main 计时起至最终回执前的 wall 为 **1.936716469 秒**。红、绿各自 owned-stage 生命周期 wall 为 0.403511520 与 1.419785025 秒；unittest 自报方法阶段分别约 0.007 与 0.246 秒，后者不是包含所有导入和启动的完整成本。原始 self/children rusage、每个 leader 的 wait4 rusage 全部保留，不能重复加计子进程 CPU。

实际继承 affinity=[0]。worker CPU soft/hard 为 30/35 秒、地址空间均 768 MiB，parent soft/hard AS 为 256/768 MiB。原子进程已在私有 session 中被持有，WNOWAIT 后先完成 group/leader 信号再 reap；两个生命周期均 complete=true，leader 退出分别 1/0。绿色组确实保留原 cold subprocess 的资源记录。

这些是逐进程限额与一次 CPU affinity，**不是 aggregate cgroup memory 资格**。最大 child rusage RSS 为 50748 KiB，但它也不是所有并发进程 RSS 的聚合峰值。没有据此声称整体 OOM=0、硬杀顶层时任意孙进程必然已回收、或任意第三方执行器被隔离。环境记录只 pin Python 二进制、NumPy/SciPy 顶层源码与安装 METADATA；不是全部动态依赖 closure。

## 尚待的普通发布步骤

原 AGENTS 要求的 just fmt 仍单独开放：本地 just 不在 PATH，正在复用已授权 host 的现成工具。固定 c35 的格式选择器只对 sdk/python、scripts、.github 的 Python 选入 Ruff；本片 tools/hcsn 不在其选择内。因此即使后续 just fmt 报 no-selected-files，也不能写成这两个文件经过 Ruff。当前源未做格式后改动，没有格式后补测，也没有自动合并 main。
