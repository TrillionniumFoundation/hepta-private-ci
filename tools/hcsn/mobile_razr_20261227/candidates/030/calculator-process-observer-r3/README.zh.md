# Calculator030 固定无线端点的只读 r3 观察

入口绑定根代理身份作业 `1a2d3f69f22-5600-32de` 与枚举作业 `1a2d3f62c98-5600-32cf`。两项实际 exit 0、日志完整且持久化。端点为 `192.168.0.3:45001`，transport_id 2；硬件 serial 仍为 `ZY22LS7WZT`，phone boot 为 `bb5a93d4-42c9-4b5c-98fa-b56646967ade`，安装仍是 568766030。

只在本次观察进程内修改原驱动 `ADB` 的 `-s` 选择器。原 `SERIAL` 常量不变，每个 shell 必须具有原硬件 serial 与原 boot 完整检查前缀。无线端点不是硬件 serial，不替代任何身份字段。新增 wire 守卫在调用原 wire 之前检查固定端点、硬件 serial、原 boot、完整 shell 前缀及 r2 未执行；原 timeout、allowed exit code 和 deadline 原样传入，不增加权限。

沿用冻结 r2 入口和 r1 观察函数。原 r1 失连证明、原 STATE、task、once、generation、scope、peer PID、实际 030 APK 身份和原 8 秒双 census 保持。r1/r2 文件和 once 标记不改。r2 两个真实标记或 observation 目录一旦出现，r3 拒绝。

本次准备仅运行 HOST 资格和原件前检，不执行 Phone / ADB，不创建真实 r3 once。根代理决定执行时使用唯一入口：

```sh
python3 /home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-process-observer-r3/calculator030_wireless_observer.py observe --state-sha256 e0bb02c1d74a518e558121e13a202f47fc37efac30af2d27f12665373f2e41a6
```

建议唯一外层作业 key：`calculator030-wireless-observe-r3`。不执行 adb connect/pair；使用已经建立的 ADB server 连接。launch 不明时只核对原 job，不能换 key 重试。新域沿用独立持久化 once，失败不重置。

诊断结果不自动构成 cleanup、journal 退休或 owned release 证明。没有 Open、Stop、cleanup、kill、helper 创建或 session 写入。端点离线、设备 reboot、STATE 或安装版本变化会拒绝。
