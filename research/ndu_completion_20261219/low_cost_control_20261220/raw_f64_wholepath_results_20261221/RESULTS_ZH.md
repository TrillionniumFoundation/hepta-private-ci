# 固定量化策略的完整单路径计时结果

融合 HIA 在同一量化策略下，比 guarded NumPy 的正式路径窗口总用时减少 **10.1231%**，CPU 时间减少 **10.1833%**。同时，HIA 比旧 F64 softmax 控制慢 **10.4364%**，比 direct F64 logits 慢 **16.5656%**，比 static T 慢 **44.9784%**。这些正、负比较全部保留。

实验使用同一 ROG 主机、三组已冻结 pre-confidence 权重、已经使用过的 3,823 条输入、5 轮固定 Latin 顺序及 75 个 fresh worker。实际完成 286,725 条正式路径、2,400 条暖机路径，总计 289,125 条、578,250 行 attempt/return 记录。没有训练、读标签、评分、调参、筛选轮次或重新测量。

## 五种配置

每配置均有 57,345 条正式路径。墙钟和 CPU 为逐路径窗口之和。

| 配置 | 墙钟合计 s | CPU 合计 s | 平均墙钟 µs | 正式 Linear MAC |
|---|---:|---:|---:|---:|
| static T | 5.520545799 | 5.494940326 | 96.269000 | 515,646,240 |
| legacy F64 softmax | 7.247244293 | 7.215534121 | 126.379707 | 425,903,840 |
| direct F64 logits | 6.866176285 | 6.836082603 | 119.734524 | 425,903,840 |
| guarded NumPy | 8.905065809 | 8.874159921 | 155.289316 | 425,903,840 |
| guarded fused HIA | 8.003598150 | 7.970474770 | 139.569241 | 425,903,840 |

主比较 NumPy/HIA 墙钟比为 **1.112632799**、CPU 比为 **1.113379087**。15 个 seed×round 组全部保留，各组 HIA 墙钟减少 **6.3122%–12.3029%**；这是观察范围，不是置信区间。动态配置比 static T 少 **17.40387% MAC**，但在本次完整记录窗口内都更慢，不能把 MAC 目标直接解释为延迟目标。

全部 20 个有方向的配置比较、15 组所有五配置的 wall/CPU/MAC/RSS/cgroup 值见 [RESULTS.json](projection/RESULTS.json) 与 [GROUPS_15.json](projection/GROUPS_15.json)。75 个 worker 的首请求、分位数、阶段时间及负载完整保留于 [WORKERS_75.json](projection/WORKERS_75.json) 和 [CSV](projection/WORKERS_75.csv)。

## 行为与覆盖

实际通过 **57,345 个正式主配对、480 个暖机主配对、231,780 个重复请求比较**。主比较只移除递归的 implementation 观测字段，其余载荷、分数、费用、菜单、特征、抽样、RNG 与生成器账本均比较。

原 F64 softmax/direct F64 与 HIA 在冻结比较器明确定义的 behavior 字段内未观察到差异：token、route、image 位串、MAC、forced_stop、draws、前后 RNG，以及 decision 的 features/used/spent/legal/action/费用。此结果不证明所有输入上的旧 softmax 等价或概率律等价。

四种动态配置的正式路线均为 STOP **35,340**、T **21,905**、TI **100**；I/IT 均为零。HIA 正式窗口共 **79,350 次原生调用**，全部为严格整数动作，**没有自然 fallback**。有限资格的强制路线、拒绝和回退用例不能计作自然覆盖。

## 时间与资源口径

路径窗口包含输入提升、RNG、实际生成分支、状态构造、转换、FFI、动作判据、完整 feature/image/probability hex、字典记录及检查。因此它是**带完整记录的路径延迟**，不是无记录生产部署延迟。磁盘导出和评分不在逐路径窗口内；包含 I/O 的循环时钟另存。

backend/fallback 小计已包含在路径窗口中，不能再次相加。正式 HIA backend 为 **0.942474743 s**，NumPy backend 为 **2.036628673 s**。旧 F64 的 backend 字段为零，是因为该分段没有为旧 F64 点积单独计时，不能解释为点积没有费用。

| 配置 | 15 worker 最小峰值 RSS KiB | 最大峰值 RSS KiB |
|---|---:|---:|
| static T | 56,680 | 57,980 |
| legacy F64 softmax | 58,448 | 60,200 |
| direct F64 logits | 57,976 | 60,368 |
| guarded NumPy | 57,000 | 58,992 |
| guarded fused HIA | 57,024 | 59,264 |

RSS 是进程高水位，含导入、设置和全部路径，不是单路径增量。实际环境为 Python 3.14.4、NumPy 2.3.5、AMD RYZEN AI MAX+ 395、x86_64 小端，FE_TONEAREST=0，实际 OpenBLAS getter=1。所有 worker 共同 cgroup 为 cpu.max=200000 100000、memory.max=2147483648，affinity 0–31。

WORKERS_75 的 stage_driver_load_before/after 是父 driver 在 worker 前后的观察；共同 cgroup 限额来自每个 worker 两次环境核验的一致合同。没有声称主机不存在其他无关任务。

## 终态、原件与边界

唯一正式 H 作业、外层和 driver 均退出 0。外层实际 WNOWAIT→Popen.wait=0，最终 ECHILD/observed=[]，journal 完整闭合。外层总用时 **113.793218471 s**、driver 总用时 **112.988021192 s**，包含设置、worker 与比较，不能与路径窗口之和混淆。

完整正式原件 **878 文件、431,958,234 B**，唯一主副本留在 ROG；全部轮次、负比较与静态策略差异都保留。一次旧 SSH 目录监控失败另存，没有取消、重试或重启科学作业。原 manifest 字节复制见 [RAW_MANIFEST](projection/RAW_MANIFEST.original.json)、[DRIVER_MANIFEST](projection/DRIVER_MANIFEST.original.json)。

本投影只从保存 JSON 派生，没有重新执行模型、原生核、抽样或评分；不是再次独立遍历全部原 trace 的审核。根代理独立只读检查了 51 项元数据、878/871 层级绑定、四套 509 身份、75 worker/15 组计数和聚合重加，未重解原 raw trace。投影身份见 [PROVENANCE](projection/PROVENANCE.json)。

本轮限于三组旧控制器、B=18,000 和既有文字/图像微型实验。生成器仍用 NumPy F64；不能称全模型原生化、全模态验证或一般部署加速。已经使用的输入和五轮请求不是新独立样本；没有新的质量结论、bootstrap 或置信区间。后继剩余开销与原生化方案须另立数值、费用和资格合同，不能重跑或挑子集改善当前数字。

固定来源：[7034e6a 的协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7034e6aed60215b5518f4124dc3a64d41805dce5/research/ndu_completion_20261219/low_cost_control_20261220/raw_f64_wholepath_20261221/PROTOCOL_ZH.md)。source freeze 为 239a7e65e4eedc3b510ade7977278b1cdfbfc0bde02ab4e722528b29bc4794c5；原 outer manifest 为 63991ac41fe09603f23cd1f4c6f4c356b2fa7f1f6a295cc18a5ca0883e3d03f0；原 driver RESULT 为 8b0af57df9156b9d10e2b174b5607afc4fa8dd6428ce5ec253bdd3d4c79aa770。
