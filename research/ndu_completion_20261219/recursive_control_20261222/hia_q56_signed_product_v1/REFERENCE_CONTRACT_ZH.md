# Q56 精确参考：固定入口与边界

当前 BODY/EXECUTION_CELL 未执行。只在Root逐字源审后允许单次完整入口，先RUN_STARTED再调用，结果/首错/已完成前缀全部保留；已开始键禁止重新执行。没有外部输入或工具调用。

## 固定数据与记录

1. 固定16个u64位图构成16×16=256对，包含0、小值、16/32位边界、符号位附近、全1与近全1。
2. 原域9个seed点×7个point=63对；seed包括±2^48闭端点，point严格在±2^27内部，含bias derivative点2^24。两组共319个乘积记录，不去重或改变顺序。
3. 六组合法seed区间×七点=42个区间接合，复用第二组已完整lo/hi输出，按完整signed128比较并交换端点；不是再假装调用native。
4. 八个canonical u64 wire拒绝、五个原affine域拒绝。
5. 删除任一符号修正或直接合并未分carry的中间和，各必须保留至少一个错误见证。

每对记录5项检查；每区间3项；13拒绝＋3全局变体见证，预期1737个记录检查，319完整乘积行、42完整区间。此数只是source设计，不是实际PASS。
模型端逐步checked u64、32位digit、显式模减，完整trace保留；oracle端独立BigInt signed乘积。对正常失败保留此前所有完整行、当前不完整行已填写字段及first_error；没有形成的中间trace不能补造。

## 限额

固定外层次数如上。raw_operations≤100000，每个已检查科学整数≤256bits，checked primitive每次明确在u64内。所有外部word文本先验≤20位canonical十进制后才BigInt；oracle输入各64bit，因此其乘积≤128bit，不构造无界大整数。
协作wall≤3000ms边界检查，recorded_checks≤2000、products≤319、intervals≤42。不是操作系统硬超时承诺。
输出ASCII≤1MiB：319行各2048B、1737检查各128B、42区间各512B、其他字段/首错预留16384B，合计保守913536B。源码序列化后另检查并留1024B计数字段余量。真实步数/位数峰值/耗时按原结果记录。
Number只用于小计数、索引、时间和字符串长度；乘积、位图、界与比较均用BigInt。没有Fraction、f64数值近似、RNG、exp/sin、原585/201、Core VM、solver、H、emit、模型或native调用。

## 与未来 HIA 实际不同

参考只验证有限输入的独立整数算法与原域接法，不能代称Core admission或机器码资格。未来若采用同319输入对完整跑两个export，须如实记录638个scalar返回；42个interval只是这些返回的host组合，不虚增调用。未来实际工作/来源/代价另冻结，本文不授权执行或改变profile、预算、参数或旧证据。
