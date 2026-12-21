# top8：既有失败证据与新假设的边界

## 已实际闭合的事实

上一项 video-null-tail v2 的 producer job 为 1a299e2fb33-d253-51d9。完整 RESULT 为 82baafe429881b86d78cba68a3432b10167b56be，完整基底报告为 32c6f0d3abb35248e1dc4734f03107a695f39503（1,187,745 B；SHA256 294ef82866bc0c393b1c638da3a79d0455df8e0b9d973ce7bf6093b400ddedb9）。该轮已完成全部 48 个 F64 VJP、2304 收缩、一次 LP 和原三个完整端点；没有端点通过原 quarter 参考下的 H/S 接受规则，thetaF 仍为 null。

这次负结果不能再泛称为路由跳变：完整 full invariance 原件 3cf2e773ccca91960255a9844ee8d6da49e09f8f 的全部条件检查为真；ROOT 的完整 cold-v3 接收也核得三候选的 checkpoint、24 个 archive、全部 endpoint、assessment、invariance 和 decision 原字相同。实际变化只涉及一个所选视频行的 17 个参数词。full 的最大原缺口从 proposal 的 12949/409101926400 降到 11431/409101926400；仍高于已保留 quarter 的 H。half 和 quarter 的 H 未优于 proposal。这里 proposal 与被保留点是两个不同对象，不能交换角色。

正常 cold RESULT：73fb4dc5dfbcf3c4a3d5e4f39987aabbe61d412f，20267 B，SHA256 7e055ddba009f6d083c358813331a39ae0b28c1f30adf0af92ff0474228d4496。ROOT 接收：be30f6a938153a0776efc098102c6dda0fb11b5c，1915 B，SHA256 b6fa7d4d232ff12050c669601a103c07f15c6d8c3820c192a7fff0dc179e5c8f。作者本轮正常完整 Git 读取了这些原件，没有执行或重算 cold。

## 新假设来自哪里

旧 L1 限制下保存的精确 represented-model 上下界是相同的正数 71597391795354402233/3684862566583184160246988800；这说明该次保存 A、d、48 列与 L1 帽组成的弹性模型仍需要正 t。它没有证明原非线性、F32、codec 问题不可行。旧 LP 的 proxy pass 是 t_required 不大于原 t0，不是 t_required 为零。

48 个旧列的支持互不相交，每列只占一个视频行的 17 个词。L1 帽为所有列共享一个幅度和，可能过早偏向一列。新的唯一假设是把该帽换成 sum_largest_8(abs(c))≤1。它保留整个旧 L1 可行集，同时利用互不相交支持的几何事实，在相同剩余半径下允许分散系数。它没有换行评分、挑新的像素、改目标、改 κ，亦不引入第二次 LP 或另一组步长。

METHOD_ZH.md f1215c5b1dee2038eb5eb6ecf9241b45f0ac7f37 是预先冻结的证明正文。其写作时 cold 状态按当时证据记录；本附录增加后来收到的实际 cold 事实而不覆盖旧稿。METHOD_ERRATUM_ZH.md e935cf9a9f9dc81522002a826a6dd2bcf6a0662c 纠正唯一措辞：ceil(sqrt(48)) 是 7；8 是预先选定的 dyadic 上界。所有使用 8 的数值、证明和新菜单均不变。

## 三个身份与真正的验收

- 原 θ0 总范数中心：677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。
- 冻结 proposal/VJP/b=κ−Q 来源：被拒绝的 full93，acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6。
- 当前 ROOT 保留的 partial filter reference：quarter，129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38。

新的半径没有重置。ρ 从 full93 相对于原 θ0 的精确距离上界重新按同一规则计算。已有原件对应 ρ=120/1024=15/128；本次程序仍执行原准入与计算，不能仅引用该既有值。最终各候选 F32 实际字节相对原 θ0 的精确总范数、盒、四保护块和其余未更新词原字复制仍必须检查。

新的 LP/compose 源采用精确 top8 与系数平方和检查，L1 只作诊断。原三 λ=1,1/2,1/4 都完成真实媒体、三 law、96 κ 和 H/S 排名。条件 invariance 报告仍保全，它没有成为替代原质量门的新接受条件。完整 cold 和 ROOT 验收以前没有新采用；只有真正全 96 通过的共同点才可能成为 θF。

## 结果解释已预先固定

1. 若新 represented-model t 仍为正，只说明扩充后的保存线性模型存在剩余缺口。新的合法弱 dual 使用 top8 支撑函数，不得沿用旧 L1 的 infinity norm。
2. 若模型 t 接近或达到零但真实质量仍不过，记录三点完整 actual-versus-model 余项及 codec 变化；不把 solver optimal、代理约束或 null residual 当硬质量。
3. 若实际条件 invariance 变假，完整原图仍按真实媒体和概率评估，不假造固定路由质量；该事实单独报告。
4. 若任一点通过全部原质量门、总范数与 domain/text 检查，仍须完整三点 cold 及 ROOT 接收，再按原规则决定共同可行标签；不提前称全局 NDU 已优化。
5. 资源门、非有限值、准入、输出或 solver 失败保留原完整前缀；没有自动重试或追加菜单。

本附录是已有证据与固定新实验之间的推理，不是新实验结果。作者本轮 H、模型、VJP、LP、codec、源码 import/AST/compile 与 ref 写入均为 0。
