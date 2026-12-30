# 有限资源、关闭及可收回原件

## 算量上界

原固定输入只含 16 案例、每例 4 个 h，最多 3 bulk+3 jump。两个 β=0 案例不求根；其余 14 案例各有 1 个极限点与 4 个有限点，每点为 τ、值各构一次根，计 140。C06 的 signed 对照增加极限 √2 与四个有限根，共 5 次。因此 producer 完整运行严格要求 145 次根构造，不允许通过删案例达到预算。

极限完整前缀最多 16×4=64，有限前缀最多 64×6=384；每个分别至多 3/6 个坐标条件，粗上界 2496。代码预留的 coordinate cap 为 2688，仅是硬预算，不称实际计数。所有实际计数必须由 reader 根据完整已保存前缀重新累加并等于 producer 原记录。

独立 reader 不构根。正例必须核完整 145 个根对；负例均在第一个有限点或更早的固定谓词拒绝，至多额外 16×4 个有效根对。硬帽 290 包含余量。16 个错误输入为完整非 no-op 对象，不能只改 passed 标签；不一致异常、超时、预算错误不能被当作预期数学拒绝。

## 有理数与文件界

输入整数至多 32bit。实际固定分母可统一取概率 \(D=3\cdot2^{16}<2^{18}\)、价值 \(E=3\cdot2^{13}<2^{15}\)；绝对价值不超过 4。写 \(p_i=N_i/D,v_i=V_i/E,h=1/H_0\)，其中 \(H_0\le2^{10}\)。对子支持令 \(N=\sum N_i,F=\sum N_iV_i,K=N\sum N_iV_i^2-F^2\)，则

\[
P=N/D,\quad m=F/(NE),\quad C=K/(DNE^2),
\]
\[
B=\beta^2N-H_0(D-N),\quad L=DNE^2+H_0K,
\quad T=BD E^2/L,\quad MH=BL/(H_0^2DN^2E^2).
\]

这些是构根前的精确有理恒等式，不是实测位宽。由 \(N\le D,|V_i|\le4E\)，有 \(|F|<2^{35},0\le K<2^{70},L<2^{81}\)；选中支持的 \(0<B\le4N<2^{20}\)。所以 T 的未约分分子/分母分别小于 \(2^{68},2^{81}\)，值根的分别小于 \(2^{101},2^{104}\)。q 的两仿射系数可同用分母 DNE，其分子小于 \(2^{55}\)。η、μ 及质量残差可同用 \(12DNE<2^{55}\) 作分母，分子用 \(2^{72}\) 作宽松界；二次乘积约去 τ² 后可同用 \((12DNE)^2L<2^{191}\)。

Pearson 的完整和额外除至多六个 \(N_i\)，可用其乘积清分母，额外不足 108bit；h、固定 π/λ 和 bulk 质量分母再增加不足 48bit。单坐标概率导数的平方除至多 \(N_i^2\)，反演 T 再增不足 68bit。用这些共同分母清除同一记录中的加法分母，所有固定输入的已保存系数及中间约分有理数均可宽松界于 512bit。Q96 的左移增加 192bit，但只作用于上面至多 104bit 的根有理数；根整数和定向区间也落在该界内。极限生成元只用更小的固定 λ、r、π 分母。16 次已注册变异只增加一个小 dyadic、复制已界字段或删除字段，不扩大这个界。源码另设 4096bit 硬拒绝门，防止错误来源或中间量无界，超过即失败，不截断；512bit 结论仅针对这里固定的16例，不是该硬门内所有输入的总定义性保证。

单个完整案例的有理对数量粗界小于 1400。512bit 十进制对以 compact JSON 编码，每对小于 320B，连同固定键、索引、条件标签和根整数字段，单案例及本注册的单次变异各受 1MiB 完整序列化门。这个门是实际强制条件，不假装已量得实际大小。结果和负例逐案例处理，内存不保存全 16 案例的解析树。

每角色原始输出非退款预留总额 40MiB；单一般原件 1MiB，完整源 ZIP 可至 2MiB。整档 STORED ZIP 上限 48MiB，最大 128 成员，整档使用流式复制与 SHA/CRC/EOF 复核，不同时 materialize 全档。成功 producer 的精确成员数为 45。根同时保留 producer 全档和 saved 全档；saved 全档不嵌套重复整份 producer 数学 ZIP，但完整逐成员读取并保全其全 pin 清单。

源图至多 127 payload 加 manifest，完整展开 ≤2MiB；安装运输 ZIP ≤512KiB，正式 stdin 和整个 normal 仍要在冻结时做实际字节检查。installer 只做 JSON/CRC/SHA/AST，不能导入候选。

## 两个独立 H 进程

每个科学/保存角色固定同一资源规格：

| 项 | 值 |
|---|---:|
| work wall | 120s |
| close wall | 至多 60s，不能刷新延长 |
| 自入口绝对 wall | 180s |
| CPU soft/hard | 90/120s |
| AS | 256MiB |
| FSIZE | 48MiB |
| NOFILE / CORE | 64 / 0 |
| CPU affinity | 恰好一个当前可用 CPU |
| nice | 至少 15 |
| H timeout / memory | 210s / 512MiB |

work alarm 先以单一完整 `close_state=(True,deadline)` 发布只保全状态，再安装绝对 hard-close，再抛 TimeoutError；初态已为 `(False,entry+180)`，不存在已关闭但 deadline=None 的重入窗口。普通异常在格式化错误和任何错误 I/O 前也进入 close。deadline≤min(entry+180, first_close+60)，后续 finally 或嵌套异常只可保留／缩短；同主线程信号路径的证明见 REVISION_ZH.md。关闭期 SIGALRM 使用 os._exit(124)；CPU soft 触发也终止工作，后续 CPU 信号可能更早结束保全。内存/硬 CPU/平台终止同样不承诺完整终件。

失败前缀、错误原文、已登记完整原件与非退款 reservation 均尽力 fsync 保存；未成功读回的中断文件不伪称完整原件。硬终止只保证之前完成的耐久前缀及 H 平台日志，不能保证一定有最终 archive/report/receipt。实际 H 不成功或日志不完整时，reader 不能接纳它。

## 保存进程的来源准入

必须完整提供 producer 的 normal/start/status/logs、receipt/report、whole ZIP 和 root collection。使用原 `content[].text` 解码，原封套另存；H 数值元数据可为有限浮点，但数学 JSON 严禁浮点、重复字段与非有限值。原始 u64/整数不会经过 JavaScript 数值往返。

正常请求的 host/args/cwd/key/资源/stdin 全字对应归档 REQUEST。同一 job 必须 succeeded、exit 0、无 timeout/cancel/automatic retry；两条日志均须 offset 0、连续 EOF、seen=stored=全长、无截断/同步错误。完整 stdout 必须逐字等于 receipt 文件，stderr 必须空。若原 start 是同 key reconcile 的 reused=true，只如实保存，不把它改称新 launch 或自动重试。

整档必须有完整45成员和 OUTPUT_MANIFEST，全部局部/中央 ZIP 头、物理次序、CRC、SHA、EOF 相符；源 ZIP 必须和当前安装源逐成员相等；source-before/after/current 相同。所有外部原件从开始到关闭均重读并核 token/SHA。root collection 需要在真实 producer 收回后由 root 独立填写，作者没有此权限。仅有内部 RESULT.passed 不能替代这些条件。

v1r1 另外逐字段核 producer 两角色的 INPUT_SNAPSHOTS，连接完整 REQUEST、归档原字、本次当前文件和关闭重读；PROCESS.source_manifest 显式接新MF。新增 producer review 当前读取≤64KiB，并在原 close 中再读≤64KiB；额外读取已入档 source ZIP 成员≤2MiB，与本次已有 source_raw 比较。全部计入原120/60/180与内存／字节帽，详细预算见 REVISION_ZH.md。

成功准入只针对本固定有限算术。它不修改任何旧 HOLD、UNKNOWN 或 failed actual。
