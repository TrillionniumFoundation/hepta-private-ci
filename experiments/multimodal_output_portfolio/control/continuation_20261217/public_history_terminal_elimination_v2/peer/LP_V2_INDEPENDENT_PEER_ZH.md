# LP V2 终端消元：独立源码、数学与运行接线审阅
结论：PASS_STATIC_WITH_ACTUAL_RUN_AND_READBACK_REQUIRED。未发现本范围需改源的静态阻断。0 候选执行、AST/import、H 动作或 Git ref 修改。
绑定 Stage1 ac5506c32b7d9dd8ca2608659ae0ed3699c17244 与 Stage2 88bf5eb9bd3b7ecd501d4765718b71724be0dcf2。V1 实际成功不能充当 V2 验收。
## 完整阅读范围
flow 16c7b4be3b6ce5ce4edab73f8128d1e7e85cd7c6（365行/19584B）、driver cbacd3f5f38189f372326c676eabfb6f144200f6（142/8551）、结构 tests ed684b47d6260cef1c701ceb818da174967e1e5d（193/9567）、checks 3bdc16dfa656465d3d3a9e424f9fcfc534b7e7a2（380/19691）均全文读。
Colab wrapper 2a93f46c497a32429cc3854ac8b052d77c03d0ef（245物理行/179664B，SHA f1286d8f50c8f90c226b487f504e5724ec7e39c9d4f603d4b29ef27db2fdc602）非嵌入控制流全文读，八嵌入源码完整原字逐件核身份。
desktop a4de1de1d017e88c445b1a9c192912a131f9c7fa 为四环境字面量差。证明、两合同、精确delta、容量投影、manifest、两CREATE及五正常请求均读/核。
原 interval/core/simplex/oldflow 沿已封 V1 peer 7f654a32fb95f5c10a79af511f7572b7ac7a2fc2，完整身份不变；不冒领这次重新执行旧算法。
## 数学与原坐标门
1. 仅非根terminal的x及incoming行消去；根terminal固定x、decision x、动作u、公开历史、latent/failure叶保留。K=d(child)/d(parent)>0，原incoming唯一给x_t=K*u，故投影与代入互逆。
2. terminal七矩的K倍逐项折入父u，同父项相加；根terminal因子1。完整公开history相同意味着此前policy因子相同，chance后验没有被另行选择。纯terminal总体仍有非零partition和原floor。
3. reduced primal先核稀疏矩阵，再重建全部原x；根/incoming/动作正下限/conservation逐项核。从原latent roots与分支重新递归每个history质量，逐项与full x相等，最后核七矩、terminal mass=1与原目标/floor。
4. lift的equal顺序与build一致：retained root/incoming在对应conservation之前；greater动作行与u_index插入顺序一致，末四行为quality。长度和cursor另核，未按猜测排序。
5. 被删terminal行补v_t=c_t−Σλ_m Q_m(t)，Farkas用c_t=0。原terminal x列恰等于cost；父u列的−K*v_t展开恢复折入的cost/quality。被删行RHS为0，目标值不变。
6. lift逐个重核全部原x/u列与root/floor RHS，原verify_dual核λ非负，Farkas再要求RHS>0。这不是仅相信reduced状态或最后目标。
7. full_dual完整返回后才提高lower；full_farkas完整返回并与可行witness不冲突后才设infeasible。lift中耗尽仍top-level unknown；嵌套lp即便已有候选证书也不足以宣称不可行。
8. empty row且rhs>0的单λ证书仍核reduced/full两层，phase_i_value明确null。旧Phase-I符号、零人工变量清除、原矩阵验证源码未改。
9. 本证明是固定完整forest、同公开history共用policy的连续放松，不证明共享NN可达、生产trace来源、自然总体或部署最优。
## 解析例与资源
10. 原九例/期望及独立51/100完整输入不变，独立枚举2101+15=2116 count表；非唯一例只比值界/quality/合法策略，不强制偶然同count。
11. 新六个旧可行law比较原/新完整latent reach与moments；宽图手primal/常reward dual；坏reduced cost须被原列拒绝；全支撑零text Farkas；两纯terminal根总体；driver需full Farkas，合十结构记录。
12. 手核H2：82=9+73节点，45动作，原127变量→54；18+49=67行，67*(54+49+2*67+1)=15946格。原96/160/32768上限不变，完整原列核不另建127列tableau。
13. 51/100手dual用两保留equal的c_text与quality λ=c_stop−c_text，值49/100*c_text+51/100*c_stop；full lift再核原五列。8/16 Hamilton不满足floor，7/16预声明witness才给整数upper。
14. 所有core/check/Taylor/结构回归共用min(原deadline,START+45)与2M work。60外层/55alarm/CPU55,56/58出版/256MiB/FSIZE1MiB不增。retained Fraction2048bit不等于临时整数永不更宽；预算不足unknown。
15. 16路径：10case+generic/unknown/rejections/report/failure/manifest。14*65536+2*16384=950272<1MiB；final reserve32768、attempt前计费、create-only/fsync、不覆写partial保持。
16. generic成功长度投影含LF=34379+8192+1024=43595，余21941；不是实测或失败路径保证。实际save始终独立核件数/单件/总量。manifest排除自身，写时SHA不是独立收件。
17. 出版异常/硬终止可只留前缀，仍需正常terminal与原字验收；不能据无末记录推零成本。固定setrlimit不是对任意更低继承soft限额的通用只收紧证明，环境权限前提由ROOT正常执行核；nice再加5。两环境互斥，不自动fallback。
## 独立纯文本与数据核
269项全过：22件完整身份；11+8与5+9+4正反逐字；6旧helper、8嵌入、3输入；CREATE四字段与base64；16artifact和同request；预算与full-lift控制次序。
reviewer初次容量比较漏末LF，失败历史保留；纯checker加LF后通过，候选未改/未执行。固定投影43595数字不变。
本peer不认证当前allocation、实际检查数/CPU/wall/RSS/完整产物或生产输入。ROOT正常执行与收件前均未知。
