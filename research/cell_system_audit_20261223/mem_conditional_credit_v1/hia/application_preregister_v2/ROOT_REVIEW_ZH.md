# MEM direct-quarter 资格执行 V2：环境隔离修订与执行前登记

截至 2026-12-24 08:40 UTC。V1 的原 SDK 执行、collect/release、13 份输出、8 个分片和执行前环境失败均在提交 d4eaa069b390483d355e4af09309b1c640ec1d85 留存。V1 在候选解包/qualification launch 前因 PYTHONPATH 检查失败；没有将其记为数值资格通过。

Root 完整审阅 V1→V2 的 10 个 diff hunks（90 增、13 删），独立按原 wrapper 严格应用差分，结果与 30,969 字节、SHA-256 53341593ba7066fc67518d1a657b96344c7fc0c0cd1cc02c75b8dd9180d1f934 的完整 V2 源一致。实际已安装 CPU600 SDK 源表明它用 sys.executable -u -c bootstrap、runpy.run_path 启动用户源码，没有 -I。另一个 owned encoder 分支的隔离行为不能套用于 CPU600。

V2 在显式非内建导入前以同一 PID、进程组、原时钟/期限、原 env 字节执行一次 -I -S -B 的 execve，保存隔离前 BEGIN 和隔离后 flags。它不声称撤销 SDK bootstrap 已发生的行为。资格子进程收到的环境副本只显式移除获准的 PYTHONPATH，记录键名、值摘要和前后身份；原父环境不变。科学 23 源、原输入包、实际 ELF、全部 33 次 native + 6 个 host 拒绝名册、检查器及原 120/30/30/150/300/600 秒边界不变。不重编 B3。

Root 实际 create-only 写入并读回 ROOT_APPLICATION_SCOPE_GO_V2.json（2,063 字节，8013a0592fe129f3ebd116910b382c461964a543bd251418a6e57a587e3515af）及 PRIVATE_INPUT_MANIFEST_V2.json（823 字节，e2510706af8b4984f21473734427ebbe65dce4029272591ea7c51184c54d8a0c）。旧的 REQUIRED_FIELDS 模板仅作历史准备材料，不是执行许可。

正常 hepta-compute plan 已完成：request cell-fcf2-mem-direct-quarter-qualification-v2，计划 digest 9f258f2f7193d3503ed63060341f1ee811f804e94b8eca5bcae7e12f4d0ff8b8；Colab / qiqian / CPU600；创建 08:35:37.619113 UTC，原 lease 至 08:50:37.619132 UTC。两份私有输入 50,368 字节，原包 48,305 字节/30 成员不变；CPU600 协议源 SHA 1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9 与源码一致。原 h plan 终态 exit 0、输出完整。

本提交是执行前登记，不是执行或资格结果。唯一 execute/collect 必须绑定上述 request/plan/source/input；不重试、不延长原 lease、不推断没有 BEGIN 就代表没有调用。资格通过也仅支持此固定内核和名册，不能证明完整 Reader→owner→MEM→credit 原生闭环、任务收益或 RSI。

官方行为依据：[Python 3.13 command line](https://docs.python.org/3.13/using/cmdline.html)；[runpy](https://docs.python.org/3.13/library/runpy.html)。
