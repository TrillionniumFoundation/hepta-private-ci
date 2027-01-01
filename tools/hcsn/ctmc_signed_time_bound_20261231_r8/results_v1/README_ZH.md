# R8 唯一原执行：六个有号全时间上界均未过门

本目录保留原请求 `hcsn-ctmc-signed-time-r8-20261231-v1` 的完整结果，未重跑、未改门。科学源固定 d728e466bc771a35de8da0e86398b5d7458e696b，runner 固定 769660241db8c4fc19fcfb671104bb91f375f299，派发材料固定 d532d363df85d02505830fe5dc215fbbf6f97ca9。

科学 UUID：726c6f67-5ffc-472a-bd9b-a667a6d8548b；wrapper UUID：bf66fbae-7e8b-4474-aa01-f788638f3936；H job：1a2cd3b1dd7-13a23-5380。正式终态 exit 2、非超时，科学状态 `signed_bound_rejected`。384 个时间格及 768 个通道中心全部完成，三个漂移下 fresh/mixed 六门均为 false；没有操作失败或异常。不能把这个充分上界失败解释成真实误差已经超过 0.02。

科学时间 30.794854045991087 秒；worker 30.931296385009773 秒；wrapper 至最终文件写入前 31.138458645000355 秒。完整成本、实际 Python/Decimal 版本、计数、资源读回在原件中。0 新变换 jet、0 新 Gaussian 参考、0 ODE、0 金融调用、0 轨迹模拟。原 R7r2 的 1252 个已完成节点完整准入，未裁剪、未更换输入。

父包装 soft AS 256 MiB / hard AS 640 MiB，科学 child hard AS 384 MiB，同 CPU 0；soft 之和 640 MiB、hard 之和 1 GiB。H 外层 1 GiB 限制单独记录，外部服务不包含在父子 AS 求和中。实际 parent/child peak RSS 分别 29323264 / 55939072 字节。PDEATHSIG=9、唯一子进程已回收，源及输入最终哈希均一致。

## 原件

- `raw/science/RESULTS.json`：1,365,978 字节，SHA256 9bb02045eacf761508aa5c3f5320ea2946c7ec52009fc18a2e158408170a2d4f。
- `R8_SIGNED_TIME_V1.zip`：1,740,958 字节，SHA256 01e70f58fdb945b0b05a6928dbc92514ae89c7cdcc2009f3ef1c9f0199f00ade。含完整 7,788,518 字节原输入、冻结源码、完整结果及中间记录。
- `raw/WRAPPER_STATUS.json` 是归档后最终回执，独立保留，避免 ZIP 自引用。
- `SIX_CHANNEL_DECOMPOSITION.json` 仅以精确有理数比较保存值，选出每通道最坏格、最大中心及所有分项；不是新的科学运行。

## 首次分解结论

没有单个保存分项达到 0.02。负漂移 fresh 通道的最坏格在 t=9/128，中心上界约 0.01754536、频率余项约 0.00528063，去掉整个时间覆盖费用仍不足过门。其余 mixed 通道的时间覆盖费用分别约 0.01797997、0.01575599、0.01386975，明显不能忽略。需要先分析频率 Taylor 余项和有号时间导数的改进；本目录不改原科学源，不补考。

输入完整 v3 原件固定于 5df01418ec300c819508660f809b6e205d111093 的 replication_v3/results/raw/science/RESULTS.json，SHA256 4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612。旧 v1 大轨迹遗失与 v2 历史 UNKNOWN/future fence 继续保留，R8 不覆盖它们。
