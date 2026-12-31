# 三常漂移正向射击：唯一执行结果

## 结论与范围

固定科学提交 `22d8988d0e3186328a0d6f5919c100c4e7e69e35` 的三常场资格实际完成，5 项总检查全部通过。常场为 `g=-1,0,+1`，每场在物理位置 `0,1/2,17/20,16` 比较贴现首达值及状态导数，共 12 对检查；另有 2 次表示别名检查查询和 6 个非法输入拒绝。

这是同一有限域 `[0,16]`、固定 `D=8/25,q=1,epsilon=1/10` 射击器的必要对照。没有消费金融 FIELD，没有执行 reset 商、半轴值、金融参数导数或训练。常场成功不能代替这些下一阶段资格。

## 固定身份

| 项目 | 身份 |
|---|---|
| 请求 | `hcsn-shooting-constants-20261230-v1` |
| 科学内部执行 | `4b976621-112a-4185-9073-f4da2328fef5` |
| 实际提供者 | HeptaRuntime ROG CPU fallback |
| Durable job | `1a2cbdc8a80-13a23-3f92`；succeeded，exit 0，output complete |
| 包装冻结 | `d0f8cecf0ccebeb3aef8804a840e43d0361fab9c` |
| 执行清单 SHA256 | `8d594a8eb3ca08ed486f51576edfdfa6b9a3767dd92eba24c93fa073cb8fdbb0` |
| 原 ZIP SHA256 | `78303e82b8f01e53994016c91d8f6c696df9f18e0d9ffc94eb6a2b682232a50d` |

原 ZIP 为 **3,959,276 bytes**；全部 19 个原始文件保留。大文件 `RESULTS.json`（7,732,541 bytes）、`RUN_PROGRESS.json`（6,698,111 bytes）、`STEPS.jsonl`（6,839,848 bytes）在原 ZIP 内，不以精简汇总冒充原始结果。

## 数值与成本

精确 Fraction 上界见保存的 `SUMMARY.json` 和 `ARCHIVE_INSPECTION.json`。以下十进制仅方便阅读：12 点最大数值值误差上界约 **1.1102230246251565e-16**，最大数值状态导数误差上界约 **2.273874356696942e-16**；各自均严格低于冻结的 `1e-13` 门。90 位区间常场闭式参考误差被这些对应上界包含，逐条比较由保存的有理数重新核对。

| 工作量 | 实际计数 |
|---|---:|
| 固定子步 | 384 |
| 场多项式变换项 | 88,704 |
| 舍入后的 S 系数 | 18,432 |
| 精确积分 R 系数 | 18,816 |
| 递推卷积项 | 306,432 |
| 残差卷积项 | 395,136 |
| 合法查询 | 14 |
| 非法输入尝试 | 6 |
| 闭式参考尝试 / 完成 | 12 / 12 |
| 金融、训练、Monte Carlo 调用 | 0 |

科学计算及检查在最终文件序列化前为 **2.792831525 秒**；子进程含产物写盘为 **2.973309814 秒**；父包装至 ZIP 构建前为 **3.217519115 秒**。这些是真实本次成本，不能作为相对其它算法的速度优势。路由发现、源码运输和归档检查另有记录，没有并入科学时间。

实际进程均绑定逻辑 CPU 0。父进程实际硬/软地址空间上限为 256 MiB，子进程为 512 MiB，合计 **768 MiB**。外层 systemd MemoryMax 为 4.5 GiB，它是预先声明的动态包装准入上限，不能冒充实际使用；本次实际进程上限和观测内存分别保留。子进程产物结束后的 RSS 峰值为 **73,908,224 bytes**，VmPeak 为 **87,609,344 bytes**。原资格在大产物序列化前记录的 RSS 峰值为 42,905,600 bytes，二者覆盖时段不同，均保持原值。

冻结预算是科学共享 180 秒、子进程监督 240 秒、ROG 外层 360 秒。没有超时，没有清理信号；原 worker 已回收。

## 路由与唯一性

先实际查询 Colab/Kaggle。Colab 的可授权账号忙碌或因另一请求 unknown/cancel-pending 而隔离；正式 plan 返回 `NO_READY_ACCOUNT`。Kaggle 三个账号检查返回 HTTP 401。依根节点既有准入，改用唯一 ROG CPU 回退。Colab/Kaggle 科学提交数均为 0，ROG 为 1。没有创建云分配，因而没有声称完成云 collect/release。

旧 Colab payload SHA256 为 `e9702027c5ae9efcd72ee134036b7c730072c648cd76810549163768061adf73`，未科学提交。实际 ROG payload SHA256 为 `c612d51f1fdc4af6d64287fd7d8490d4153204e7dd1fcf4cf614d002e137e271`。唯一字节变化是 provider 文本从 Colab CPU 改为 ROG CPU fallback；内嵌科学源、包装源、哈希和门不变。

## 原件检查与复现

`inspect_constants_archive.py` 仅使用标准库：核对原 ZIP 的固定哈希、受限解压、全部原件清单、科学最终回执，并对保存的 12 个有理数误差作比较。它不导入求解器、金融函数或 mpmath，也不产生新科学调用。本次检查身份为 `292f5fc1-4d14-4c0a-83d1-2712d89e4727`，耗时 0.073109815 秒；结果在 `run_v1/ARCHIVE_INSPECTION.json`。

```bash
python inspect_constants_archive.py --archive run_v1/SHOOTING_CONSTANTS_R5_V1.zip --destination /tmp/shooting_constants_saved_review_new
```

目标解压目录必须尚不存在。源码构建器与独立 worker 包装见冻结的 `build_constants_payload.py`、`run_constants_isolated.py` 和 `CONSTANTS_EXECUTION_ZH.md`。本次归档没有重跑三场资格，也没有修改科学源或旧状态文件。
