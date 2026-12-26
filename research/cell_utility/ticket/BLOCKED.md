# 八列合并在 16 份数据上全部提速，仍慢于数值库

[公开筛选](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/001921d58a44ec9e336dc50bbebee3637dea12a8/qualification/trajectory-useful-learning/hgm_block.md)选出的八列方案把每个包完整扫描次数从 1,715 降到 350。所有 [16 个分片](README.md) 都先生成同一输入帧，偶数分片先跑标量，奇数先跑八列。每种方法单独启动原生进程，共 32 次。逐批读取相同长度的结果，先查相同字节，再对照 NumPy 矩。三者不同则拒绝出数。这里只是同机单次配对。

|16 端累计秒|标量 HIA|八列 HIA|
|---|---:|---:|
|仅原生调用|10.931|5.080|
|含进程通信|12.504|7.265|
|含返回解析|12.535|7.293|
|各自再计共同隐层与装帧|12.947|7.705|

[记录](blocked_cost.json)给出各次调用、传输、帧准备、解析和初次构建的纳秒。各行逐项包含前一行。八列在 16 端的原生时间均较低，合计加速 2.15 倍。含共同准备为 1.68 倍。相同机器同一循环中，独立数值库计算每端隐层与矩并额外求解读出头合计 0.415 秒。该路径不需要构造跨进程帧。两条原生方案均不能据此宣称优于数值库。以上均不含先前表示训练、编译、整套对照回放、远端传输或许可服务。

[27,440 个返回值](blocked.json)在两套原生实现间逐字一致。保留八列输出，在 8–16 端九个时点重求读出，必须匹配冻结摘要并逐步与数值库重建比对，共 427,230 项动作无差异。删除三份后仅以留下的矩重建，摘要也通过。此处分片与初训表示分开，初训端的撤回仍受[原有约束](STREAM.md)。

沿用[原生环境](NATIVE.md)，公开工作树取 001921d58a44ec9e336dc50bbebee3637dea12a8。四个新增公开文件逐一绑定摘要。实现在[blocked.py](blocked.py)。

~~~sh
(cd "$CHAIN" && bash scripts/project-preflight.sh)
python -B -m ticket.blocked "$TMOUT" "$CHAIN/qualification/trajectory-useful-learning" "$CHAIN" "$HEPTA" "$CC_HIA" "$TMOUT/bcost.json" | cmp - ticket/blocked.json
~~~
