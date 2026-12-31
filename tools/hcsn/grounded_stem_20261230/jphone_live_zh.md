# 同一批桌面摘要在宿主与 Android 上的两次重放

[试验入口](jphone_zh.md)固定在 24cc64e7。完整输入包 57807 字节，SHA256 为 b9f1f6fe70bce67b8b53b9f660d6a5f062b539acb006306f3ecc7a4ef362a04f。先在已连接的 Linux 宿主用 Python 3.14.4 独立临时目录做离线回放。独立 V8 参考逐项通过后，复核该宿主唯一现有 Android 目标的 SDK 37 与 x86_64，另在新建的目标私有临时目录执行 Android 路径。目标 SQLite 为 3.50.6。按现有 SDK、ABI 和工具约束选择测试通道，没有判定其物理形态。

| 实际回放 | [离线宿主](jphone_offline.json) | [Android](jphone_android.json) |
|---|---:|---:|
| 独立重开 | 9 | 8 |
| 见证进程 | 13 | 12 |
| 旧请求被 SQL 拒绝 | 2 | 2 |
| 等合计错行被拒 | 是 | 是 |
| 两份库存记录同时回到旧值后重复受理 | 否 | 否 |
| 连见证一并回退后重复受理 | 是 | 未做 |
| 清理 | 是 | 是 |

两次结果均由 jphone_check.cjs 的 verify 函数与 jphone_ref.json 核验通过。初代有 23 城，保存时由端内 K 数据重建 26 城，终态回到 23 城。库存先为每区 100，保存时依次为 150、150、200、110、120、130，再恢复初值。三份工作簿身份和逐行语义摘要与[桌面实测](japp_cpu_zh.md)一致。库回退后只恢复终态，附表记录为 0、2，未虚构中间记录。未从事后历史回放推出并发跨机器事务保证。

仅处理合成库存，未操作用户文件、业务账户或已安装的 App。Android 路径实际调用应用数为零。该实验证明测试目录里的 SQLite 可以消费这些数字和操作，未验证独立业务消费者、手机界面操作或抗全部状态回退。

```sh
sha256sum -c jphone_live.sha256
node jphone_check.cjs jphone_offline.json < "$OFFLINE_JSON"
node jphone_check.cjs jphone_android.json < "$OFFLINE_JSON"
```

上述复核仅读取原封包与实际回执。若要重做实机路径，按原说明单独指定已授权测试目标。
