# Private 原件 reader：binary class 比较修正窄审

## 结论

PASS_STATIC_DELTA_ONLY；两处替换消除确切的层级比较错误，未改变原 CI 结果或候选产品源码。本审没有执行 reader、AST、测试、H 或 Git ref 操作。

## 原件与双向差分

- 原 reader：62f14a58a575db3bcda0317bed2649d6f46a8003，470 行，39318 B；既有全文审阅 b054998f4b2da1e71b9a17bd83a9c403a861cd57 保留。
- 新 reader：3db88243ebbdc8558717b1826c63532b15a7f7ef，477 行，39820 B，SHA256 4fb6b58113e1a102675b3629b7f7fa2e79f33183d0f909692ab9c36bd5c176ec。
- 精确 delta 201c7de49f1ab574232726445c809a892a0d6ca1 的两处原文均唯一命中；正向逐字等新稿，反向逐字恢复原稿。其余源码不变。
- RUN 6114a338500632ab3b5e20e0d8eef770c8501858 全文已读；只授权 private profile，新 V3 输出必须不存在，不授权再次运行 cache。

## 实际比较对象

- 本次解析已完整保存的原 receipt 13141b32e78d8afeb6232c25001bb4879fdf9559（223345 B，SHA256 35944dd1526ba57e2e275e20b09ea5e20a06e1ed6015dba83f7cf6b2078a6298）。
- 其 observed_by_binary 实为 24 个 binary key；按第一个 :: 前缀汇总，Agentd 323、Bellman 68，总和 391。旧两 key 汇总字典不能等于这份完整 binary 表。
- 新代码先比较完整 JUnit binary 表与原 receipt 完整表，再独立核 family 323/68，保原 XML 字节身份、391 总数与 17 个原 required 属性字典相等。
- 原 required_tests 为 17 个扁平属性对象，修订没有将它错误解释为内嵌 attributes，也没有删除其比较。
- 未改变原完整 JUnit 的解析规则、原重试范围、源针、命令日志或 postimage 检查。没有因 receipt 单独匹配而声称本次重新读取了 XML/ZIP。

## 原失败与资源范围

- 旧 V2 reader 比较失败和原 CI 的 fix 超时是两件事；本修订仍保原 gate=false、fmt 未开始及原失败资料，不能据此把 CI 改为成功。
- 30 秒外层/闹钟、CPU 10/12 秒、8 MiB FSIZE、16 MiB archive 上界沿原约束；无地址空间或物理内存硬界主张。
- 仅修改输出文件名为 INDEPENDENT_VERIFICATION_V3.json，旧 V2 输出不覆盖；0 新下载、0 工程或科学重跑。
