# 独立 v2：补齐已存在的 80 条原生标量返回记录

原完整 v1 包 `26dca85ee979a8faaf8ad0ce0f3450f1fd7fca28c8f6cca044b461b851de8d52` 保留。它只有本机 71 AST/compile，科学、LP、codec、模型与资格实际运行均为 0。远端仅已成功镜像其完整源 ZIP 和静态准备程序；静态请求文件写入遇到 MCP timeout，写入状态 UNKNOWN，未调用任何 v1 process_start。旧准备程序不会启动。

独立 peer 在只读源码时发现：`NativeClient` 本身的启动两条、HELLO/40 LINEARIZE/QUIT 各两条及终止一条，共 87 条；`NativeWeightedAdapter.forward` 每个 40 标量还通过同一个 `client.retain` 发出 `native_c0_scalar` 请求与完整返回各一条，另有 80 条。实际成功所需原生回调应为 167。原 v1 读回器的 87 会在科学返回和记录 close 后造成错误拒绝，不能用它首次跑科学。

本 v2 仅把 `runner/mth_artifacts.py` 的两个 87 改为 167，以及外层成功门、协议的捕获数量和身份/目录/key。1063 个包装算子、两次 LP、46 bundle/184 payload、40 LINEARIZE、40 cubic、0 VJP/FD/encoder/QVI/compile、全部数学、费用、求解器配置、阈值和资源不变。两个纯 DP 的回调为 10；训练 DP 回调数为 `n0+n1+6`；其他 major 为 19、reference 为 1。因此完整 capture 数为 `2*1063+19+10+1+167+(n0+n1+6)=2329+n0+n1<=2455`，另两个最终事件，frame 数最多 2457。

所有 167 条均由原适配器/worker 实际回调保留，不合并、不滤掉 80 条、不补造返回。原 NativeClient 和 NativeWeightedAdapter 字节完全不变。这里只修既定完整保全的准入计数；不增加科学调用或资格矩阵。数学 schema 仍为 v1，来源修订显式为 2，以新的 create-only 根目录及正常 key 区分。实际首跑仍须根完整源码审阅、发布和单次授权。
