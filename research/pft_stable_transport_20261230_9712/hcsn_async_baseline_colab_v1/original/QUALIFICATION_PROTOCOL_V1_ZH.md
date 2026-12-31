# HCSN 异步核的有限 stub 资格协议 V1

状态：源码准备。本文件不启动资格，主线程必须先全文审阅再批准一次入口。当前本包新资格、真实图导入/点调用、Hessian、旧求解器和云任务均为 0。此前其他研究资格保留原记录，不重跑或计入本次。

## 1. 唯一入口

```text
python -I -B qualify_hcsn_stub.py --freeze <same-dir>/SOURCE_FREEZE_V1.json --freeze-sha256 <frozen-sha256> --out <new-qualification-directory>
```

封装只启动一次 python -I -B test_stub_qualification.py，执行下列 8 组。子进程不产生后代，不导入 mpmath/NumPy 或原金融图，不读 TRUTHS/NPZ。来源预后检查会读取清单内六个原件和证明文件的字节；这是真实 I/O，不是图数值计算。

固定单 CPU affinity、512 MiB 地址空间、CPU 30/31 秒、wall60秒、单文件8 MiB；finally 最多5秒有界回收。收集工件和 receipt 总共24 MiB，失败读取与 cap+1 探测也消耗读取预算。原 cleanup SHA 为 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2；不改它，也不重跑旧 cleanup 资格。未知终态的完整 CPU/RSS 为 null，已收取的 wait4 观察另保留。

## 2. 恰好八组

| 序号 | 固定名称 | 有限内容 |
|---|---|---|
| 1 | exact_binary_and_decimal_codecs | 4个手算有限二进制端点；非有限/非规范 tuple、反序区间、非有限小数、非终止小数拒绝；精确十进制往返；2^-48 网格最外内点及相邻外点 |
| 2 | nearest_even_and_signed_interval_oracle | 4个正负 tie；带正负系数的7D线性区间与独立128角点比较；8193位 Fraction 拒绝 |
| 3 | query_and_complete_seven_observations | 一个合法 query，context/owner/过龄/缺项/历史值错配；两次中心 callback 分别仅6项或反序区间，必须0提交 |
| 4 | one_positive_7D_affine_trajectory | 唯一 f(z)=0.7z、A=I 的7D合成轨迹；显式根 (10/7)y 仅作该合成例 oracle；核调度、任意完整7事件窗口、每13事件包络和后验误差 |
| 5 | overwide_interval_no_commit | 中心通过、首事件给 [-1,1]^7；2次完整观察、1事件尝试、0提交 |
| 6 | observed_asset_prefix_and_class_restore | 一个正常、一个第二资产 first_hit 抛错的控制流 double；检查正常4方法对、失败已知前缀、class恢复、未知完整块数 |
| 7 | journal_start_zero_oracle | observation_started 日志抛错；0 oracle，失败观察仍有耗时与状态 |
| 8 | primary_oracle_secondary_journal | oracle 抛自定义 BaseException、finally 日志也抛错；主异常保持、第二异常另记 |

总共6次 core.run 尝试：1条正例，5条预期失败路径。stub callback 总数至多146：正例≤141，两次坏向量各1，宽区间2，开始日志失败0，主 oracle 异常1。第6组另有2次简单控制流 double，不调用原 ClosedHX/CDF。直接角点枚举128次属于纯有理数合成工作。端点控制覆盖代表例，不是全部bitpattern穷举证明。

## 3. 通过和保留

必须恰好8/8，固定 case 名称、同一 source freeze、6次 core.run、≤146 callback、未导入 mpmath、真实图/Hessian/旧solver/actual/cloud 全0。预期拒绝不能算真实实际完成。

结果为 STUB_CONTROLS.json；封装保留 STUB_OPERATOR_RECEIPT.json 与两个 child 日志，分别记录完整子进程和父进程费用。没有重试。失败目录保留，未来如修订需新版本和独立明确授权。

硬终止可能使主 JSON 来不及写完；那时只能报告真实留下的前缀、日志、终态和未知部分，不能按计划中的8组或141次推断已执行。

