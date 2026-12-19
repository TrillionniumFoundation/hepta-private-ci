# Agentd租约复核：实际工程门状态

正常 run [50544147317](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50544147317)，job155958411826，事件732bccb3dcc3454a19b1910c0f706e9094021339，固定被测源码3605d2eb725526f64bc37e239706df2ba449bcfa。正常jobs全部completed/success；完整正常日志中的工程回执摘要为gate_passed=true、tests_passed=true、fix_exit_zero=true、fmt_exit_zero=true、postprocessed_content_tested=false。

实际顺序为同源CLI build、完整codex-hepta-agentd just test、scoped just fix、just fmt。没有重跑测试或把fix/fmt后的字节标成已测试。测试数量、逐测试JUnit、skip/retry详情及后处理完整diff仍待原artifact独立接收，当前不借用旧691/177数量。

正常artifact17333249650名ndu-agentd-context-lease-v1-50544147317-1，6,760,198B、SHA256 b425292106224859858c9a805522b38c429d4feacfb27ffea623cae7bf252f88；日志记录上传1,658件。正常download工具已取得远端文件句柄，但本地execserver不可用、H写入审计拒派，尚未独立解包核验。临时带签名下载地址不入仓。后继仅接收固定原artifact，不重新执行科学实验或原crate测试。

生产修复维持原语义边界：await返回时复核同key当前有效租约，在registry锁内采样时间；不声称最初发布期限跨await原子不变，不扩大权限。
