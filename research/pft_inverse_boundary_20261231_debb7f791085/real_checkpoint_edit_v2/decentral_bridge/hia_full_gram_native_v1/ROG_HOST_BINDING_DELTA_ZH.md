# ROG 宿主绑定与持久化差异

本 profile 保留原 local draft 五个不可变 Git blobs：driver bdf44dbdd2e4902e86d68c7dcf0393020e5c5ed7，observer 5b5de1e52a1aed688d23309a53eb9b0b466f92e6，fixture recipe f018242d69c286e5db33dfdd7b6d6c53dc021ea6，freezer ed89c16ddd832b7c641a9eee5e672b56d1eeec60，中文协议2659b07d81d8a92000a58f5ef3ffa5d8824f6422。它们未执行。下面是新的、尚待执行的 ROG 版本，不能补写为原 local 运行。

正常 HeptaRuntime 只读 job 1a2cd03883f-13a23-5166 已 exit0，terminal publication、output complete/durable 均确认。0 HIA verifier/build/native、0 模型。应用内部 CPU0.007980517秒，wall0.010785272秒；这是宿主元数据探测成本，不是完整 process 所有后代成本。

| 宿主材料 | 字节 | SHA-256 |
|---|---:|---|
| /usr/bin/python3.14 | 7,477,160 | 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41 |
| /usr/bin/x86_64-linux-gnu-ld.bfd | 1,890,472 | 0dcc0b9181fe2263dc83173d516728c3894eab796e32c498539dcb778ecfe6ad |
| /usr/lib/x86_64-linux-gnu/libc.so | 287 | 649e1aa91af2551216685f45effca270fcc09ef39e28acd4b22745f0ae77e7f2 |
| /usr/lib/x86_64-linux-gnu/libc.so.6 | 2,190,608 | 74e5624e4c170ab0583b76f7dd2ccbb84a97abdfbb3aeccd8b20780d2fcbfbfa |
| /usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 | 254,864 | 762c680e5d2f5c391602b431e5b6c5ee79ee360bf98b86fdc72863da6e98e0dc |

Python实际3.14.4，Linux x86-64 little endian。只读时 MemAvailable10,432,401,408 B，home可用19,336,019,968 B；这些是观测，不是资源预约。未发现HEPTA_HIA_*或LD_PRELOAD/LD_AUDIT环境key。新的私有根为 /home/qian-qi/.local/state/hepta-scoped-deployments/pft-hia-fullgram-v1-debb7f791085-20261231，其scope必须create-only、owner当前用户、mode0700，不进入q224目录。

相对旧draft只做：

1. build代码显式要求prepare成功及匹配协议/result/终态。
2. 在原11个逐源码相同的lifecycle函数外新增durable_json/sync_closed_file，关键fixture/workspace/result/terminal/COST与目录fsync。原历史函数和回执原样保留。
3. 新host_audit.rog.private.json与新schema/root/admission范围绑定ROG。原host_audit.private.json仅作为历史原件保留，不作为新运行宿主。新Python行为需由本次正式资格验证，旧144不能替代。
4. 文档区分本地q224暂停与独立云q224正常推进；正常H进程回执不等同Colab/Kaggle准入。

固定Core SHA586c302a…、55源748849B、111267B实际payload SHA7850c384…、20+28合成与4实际call、数学门及四阶段预算均未改。未扩大48例成全面proof。source freeze/语法检查不导入HIA；0新算术、0native。每个科学阶段需另有正常h.process_start回执及原控制器终态，协议本身不代表已执行。
