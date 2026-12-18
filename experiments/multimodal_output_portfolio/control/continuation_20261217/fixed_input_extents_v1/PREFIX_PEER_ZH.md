# 已有10个前缀的独立静态复核

状态：PASS_STATIC_WITH_ACTUAL_PREFIX_READ_PENDING。
只读源码/冻结JSON/身份与计划算术；本审查没有读取远端大文件、网络请求、模型、候选执行、AST、H或ref操作。

## 1. 精确对象

- verify_prefixes.py：00c38d913aff9cf39e6936eda758a31853380fae，267行/13967B。
  SHA256 484041e65ceb4041520db47c1ad9702ca9a04310ebf58e650042e56fc12a1a3f。
- 全计划：8e79b282d38ca272c06632b23b1fc5e020213cd4，210097B。
  SHA256 652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92。
- 普通请求：f124103233791562a8a3a08947de6c81da997293，234996B；其stdin逐字等于全计划。
- create-only：07fe90c800a84463237bdb7c8d4259d27511e48e；content逐字等于源码。
- 原model失败receipt：7863a1b4d00d39fb1cfee3ef29f1364af3017adf，7696B。
- 原EPIC失败receipt：d29af904bd008db3aaa2511e8a8eac1398720504，24232B。

实际全文读267行，解析完整计划、两请求及两个原receipt；独立文本SHA核source/plan/原receipt与argv。
另外对原API 666e5689 的15个文件和原da04的16个publisher行核路径/版本/大小或MD5/URL，
未下载这些资产，不把metadata当正文身份。

## 2. 计划与原失败事实绑定

独立纯JSON运算逐对象、逐extent、逐phase核出31对象/10前缀/306extent/20phase。
每个对象从0或其唯一prefix末端继续；所有extent连续、无空洞/重叠且被对象和phase各使用恰一次。
每extent≤8388608B；每phase≤16extent、≤134217728B、max_network_threads=2。
总对象3482195403B＝已计划复用1077242946B＋新正文2404952457B。
本次只读10前缀总1077242946B，不执行上述20网络phase。

原model assets[7]仍complete=false，524178767B只是原异常前stream长度/SHA；
源码要求重新完整读盘确认，不把原stream摘要误认作原partial已验证。
原EPIC16逐行绑定candidate_index、URL、全长与publisher MD5；恰9个非空旧文件形成prefix。
三个旧complete与六个partial保留原complete状态；另七个未尝试对象不伪造prefix。
逐项独核新计划的old路径、长度、SHA、MD5与原record相同。

## 3. 实际源码读取、输出与资源

输入按固定绝对路径读取；resolve等于自身、O_NOFOLLOW、单硬链接普通文件、精确长度；
1MiB流式SHA256/MD5，读到预定长度后仍检查EOF，核fd前后和路径stat指纹一致。
所有原payload只O_RDONLY；未追加、改名、删除或改旧receipt。每个已开始prefix先入总报告，
失败也尝试保留实际read_bytes/已读前缀hash/error。两原receipt和source结束后再核原字。
这是各次观察窗口的检查，不是多文件同时快照或未来immutable lease；源码明确不作后者声明。

只在新TASK/verify_01成功mkdir后写本次metadata；已有OUT不覆盖，也不向其写failure。
单metadata≤256KiB、合计≤1MiB；保存source、plan、两原receipt、每prefix报告与总receipt。
正常异常保留已有前缀；OS强杀、磁盘错误或metadata发布失败不能保证最后receipt存在。
stdout/保存失败有明确非零状态，不把失败发布当成功验证。

普通desktop请求使用原Python3.12.3路径，-I -S -B -u，单次源+plan两个SHA参数。
外部900秒、1GiB、100% CPU quota、nice5；代码验证实际cgroup1GiB/1CPU并记录rlimits，
只读检查最终全weight所需FSIZE与未来计划磁盘余量，不提高任何限额，也不预留磁盘。
内部840秒是合作式checkpoint，不保证阻塞I/O或最后出版硬在840秒内；900秒外部门仍由正常H负责。
无HTTP库、子进程、模型import或自动后续phase；no-network目标由当前源码范围支持。

## 4. 可宣布的完成范围

若实际一次运行正常结束、10行全verified且原件/总hash一致，仅得到“这些旧前缀本次读盘与固定原record相同”。
它不证明完整模型、全部16视频、范围续传成功、持续只读能力、encoder准入或训练收益。
新20phase/assembly只是冻结计划，不能由prefix PASS自动触发；旧失败终态不变。
本静审未见阻断；真实大文件读取/时间/磁盘状态仍待ROOT唯一正常执行。
