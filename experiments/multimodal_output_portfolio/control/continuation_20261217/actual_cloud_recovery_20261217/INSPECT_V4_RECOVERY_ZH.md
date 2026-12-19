# 原请求正常 inspect v4 的恢复记录

原 inspect-v3 的正式 retire RPC 超时；随后的 process_status 读到当前 fence-only 投影：future_original_launch_fenced=true、state=retired_unobserved、status_authoritative=true，历史仍 unknown、output_complete=false，读取投影自身不宣称 retirement publication confirmed。

在旧 collector 已有正式 confirmed fence 的前提下，root 以原 hepta-compute CLI、原科学 request ID 和原资源界启动正常 inspect-v4。原 H 回执明确 launched，job=1a287475ae0-774e-42b3，digest=ff1654a14d3a27acb19a0c5a7a22828b66ffd0e0838be55a0dbf49acd2702dfa。后续首次 process_read 因 ROG 路由不可达返回 SSH255：USB4/wifi banner timeout、固定 tailscale 源地址 errno49。未修改 route、接口绑定、profile 或账号，也未启动新的科学任务/collect。

本组只记录截至本次的实际观察；没有取得 fresh provider outputs record，不宣称产物恢复。原文本逐字保留，u64 fingerprint 未通过 JS 数字重序列化。正常 inspect-v4 只继续读取同一原 job，后续成功或失败需另存实际回执。
