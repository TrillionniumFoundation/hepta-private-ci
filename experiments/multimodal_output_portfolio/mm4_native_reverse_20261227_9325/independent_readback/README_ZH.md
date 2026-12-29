# MM4 保存向量证据的独立只读复核

**实际 archive 只读复核通过，authoritative exit code 0。** 它没有重新运行科学 forward/reverse、encoder、codec、目标或原生 worker，也没有恢复 live class。

固定 archive 为 937,107,177 字节，SHA-256 `3988697144eecfe04e159adf1ddf9bd277267ff77d19a2060cd555e66d7b97d7`。远端路径为 `/home/qian-qi/work/ndu-mm4-live-vector-93254713-20261227-v1/actual_v1.original.zip`。独立结果 RESULT.json 为 1,138 字节，SHA-256 `b6809a3ff5bf26109b52ff4724b1536063a83eaf660def1e5bf96fee612ec675`，按原字节转回本地并核对。

## 独立验证覆盖

- 71,725 个 archive members 的长度、SHA 与 ZIP CRC；archive 全文件在前后再次核 SHA。
- 54,437 个内容寻址 blobs，17,265 条 logical records 的字节身份。
- 612 张选定 typed graphs 的完整结构验证；没有把所有 records 都宣称为语义逐节点重算。
- 146 个 native requests 与 146 个 returns 的序号、命令、request digest 和完整返回边界配对，分布为 HELLO 1、LINEARIZE 136、VJP 8、QUIT 1。worker 正常退出，136 个 contexts，无遗留 stdout/stderr。
- 从保存的真实 pullback 参数/embedding bars 和保存方向重新点乘得到四个 analytic 方向导数。
- 将十七个 typed scalar forward 逐项绑定到 ledger、独立 point.json、两 row identity 与 terminal identity，从这些 typed scalar 重新计算八个 FD。不是仅重读最终摘要。

| 方向 | 从保存 bars 重新计算的导数 |
|---|---:|
| generator | 0.0053021149846529305 |
| physical | -0.00007766038489061546 |
| critic | -0.0021795681232634483 |
| embedding | 0.0000009450578977994274 |

八个两步长 FD 全部通过；最大绝对误差 `1.2785745118898406e-11`。这仍是四组方向、平滑新 terminal 的资格，不是全部 845542 个参数坐标或原硬质量梯度的证明。embedding 输入方向不等于 foundation encoder 参数 VJP。

## 保留的失败与配置修复

最初只读 job `1a2b88cd75e-49c7-4ac` 在 NumPy/OpenBLAS 导入时触及 1 GiB 限制，exit 1、stdout 0、stderr 76 字节；未进入 archive 科学证据处理。错误和 authoritative 状态完整保留。

源码、archive、CPU/内存限额不变；显式设置 OPENBLAS_NUM_THREADS、OMP_NUM_THREADS、MKL_NUM_THREADS、NUMEXPR_NUM_THREADS 为 1 后，用新的 idempotency key 和新输出名执行只读 job `1a2b88e25f6-49c7-4cb`。该次约 13.689 秒，exit 0、stderr 0、output complete/durable。两次都是只读验证任务，原科学实验没有重跑；没有自动重试或调节 FD 容差。

reader 先经独立源码审查发现 typed scalar 未与 ledger 绑定的缺口，修正后固定 SHA 为 `534299194e943c8f04dc11ee0850e2c77e7bf4ee0386c2c54d9f73edb2a24422`。本次运行的是修正版；部署前后源 SHA 一致。工具原始返回、两次状态/日志、转移结果及文件指纹均保留。
