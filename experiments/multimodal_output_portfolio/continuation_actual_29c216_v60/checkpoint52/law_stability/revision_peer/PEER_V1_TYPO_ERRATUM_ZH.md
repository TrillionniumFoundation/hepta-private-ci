# 原独立 peer §7 的排版勘误

本勘误针对审阅者自己的原报告，不是作者正文的新问题。

原文件为 probability_ndu_law_stability_peer_v1/REVIEW_ZH.md，18,857 B，SHA256 861caae2d826a5278407cc02ca35e8d9091a610e3d85309136afd4635367e295。原报告及其已冻结 ZIP 均保持不动；root v1r1 provenance 中保存的也是同一原字。

§7 首个显示公式在 γ_h‖V−Vhat‖∞ 与 γ_h(h ε_ell+C ε_p) 之间漏了一个加号。正确式为：

\[
\|T_hV-\widehat T_h\widehat V\|_\infty
\le \gamma_h\|V-\widehat V\|_\infty
+\gamma_h(h\epsilon_\ell+C_{B,D}\epsilon_p).
\]

这是原报告排版遗漏，原作者 (19) 本来已有该加号。旧报告此前定义 κ_h、其后误差递推及 LS-B01 三状态反例均按求和界使用，不因该排版错误改变。增量 closure §3–4 的三角不等式与 reference 递推也已明确保留加号。

本文件单独追加保存，不覆盖旧 peer，不改旧 HOLD 决定，不改变作者 v1/v1r1 来源身份。不执行数学程序、项目、H 或 Git。
