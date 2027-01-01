# Native88 Actions V2：系统入口已通过，依赖声明核验失败

固定提交 a00047986ed6f6848262ddc008c7c70219220288；run 53124661446，job 164507499824。实际结论为 failure，完整原件已回收。未运行模型、原科学子进程、安装或旧任务重放。

## 已解决的运行阻塞

实际 runner 的 /etc/os-release 为相对链接 ../usr/lib/os-release。V2 helper 返回400 B，SHA256 87458b3b1f1ca0e5c693ade771de7007c3783bdc692fa6b39eb6414bf2af2763；entry/target 的前后身份和链接文本一致。Ubuntu24.04/镜像20261129.29.1被实际记录。这个事实属于 V2，未倒填旧 V1 缺少 readlink 的记录。

CPython3.13.18 setup成功。A阶段一次 acquire 正常退出0：52个固定对象、335617260 B，52次 body GET、53次 HTTP open、1次重定向，原3份 GPT-NeoX 类源码核验通过。B阶段从磁盘再次核对全部52个完整对象及3个类源码，然后开始 wheel 元数据检查。

## 本次失败

B在 annotated-types 0.7.0 的 WHEEL_DEPENDENCY_DECLARATION 退出1；前一个 annotated-doc 已通过。原 worker 以压缩空白后的字符串 Counter 比较 Requires-Dist 与 PyPI JSON 中的声明。它没有解析 PEP508，也没有把失败的实际字符串写入原记录。因此目前能够确认具体比较点，不能从原失败记录确定究竟是哪一个字符差异。

Python dependency specifier 允许不同引号和部分空白表达同一要求。后续V3将使用本来就在52对象锁中的 packaging25.0 wheel、经过完整字节核验后加载其 Requirement parser，比较完整依赖多重集合；保留原声明与解析表示，并在安装前执行预先固定的12个正负控制。真正不同的依赖、版本、marker、重复次数继续拒绝。V3尚未在本报告中声称通过。

参考：[Packaging Requirement API](https://packaging.pypa.io/en/stable/requirements.html)；[PyPA dependency specifier语法](https://packaging.python.org/en/latest/specifications/dependency-specifiers/)。此处为从旧源码和规范得到的实现缺陷判断，不冒称已观察旧wheel的未保留字符串。

## 终态与成本

| 阶段 | 实际退出 | wait4 CPU秒 | 最大RSS KiB | 含收尾wall秒 |
| --- | ---: | ---: | ---: | ---: |
| A acquire | 0 | 1.077631 | 31432 | 5.040306494 |
| B verify | 1 | 0.411168 | 29156 | 0.458059617 |

两阶段均取得真实原PID的wait4，owned tree为空，terminal_unknown=false，无自动重试。子进程CPU合计1.488799 s。owner记录前缀CPU0.112747 s、wall5.521119249 s、RSS21272 KiB；它的wall包含上述子阶段，不相加。setup-python/checkout/upload与完整平台成本未测得，不能用owner前缀冒充整个工作流费用。

24份owning source前后完全相同。科学forward、model load、array decode、installation均0。这里闭合系统信息读取和供应对象取得两处具体步骤；12-patch实际模型验收仍未完成。

## 完整原件

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| PFT_Native88_V2_Run_53124661446.zip | 54837 | 62a66a9c149753493fb11139e6f9f244c373d94145241fa80a9f55e2f756ff1f |
| PFT_Native88_V2_Delivery_53124661446.zip | 16490 | 8dc7638913fca708f9fcbaee3dd273e52f2455e2aafd7205994f058bd565f2f3 |
| ORIGINAL_JOB_LOG.txt | 48145 | e1f7ed72330f109d2c5230ac8dc1c95c2a5c0014b80554e282185bc11dcd7ed9 |
| main/RUN_RECEIPT.json | 15105 | f99e5e586f52f2d2539d3bee529a9ba88e53a6db0a82740b15a0ae67d179854d |
| main/logs/A.stdout | 26357 | fb940a7a34fb495bbc6057723191ea1337905cde934a46a4b0006e392d4c1ec7 |
| main/logs/B.stdout | 8860 | b73ad68e9e6b67cdd9cdd15ef6aa70760ffaf64a65b1416d2f7f6d11ffdcb798 |

两ZIP的全部8成员已完整读取、CRC与大小通过；重复RUN_RECEIPT逐字一致。delivery seal的全部6个artifact成员与实际下载字节匹配。大供应对象在一次性runner销毁前仅通过完整hash和来源记录保全，未假称已经回收335MB原件；失败下载prefix为0。下载临时URL不进入发布包。
