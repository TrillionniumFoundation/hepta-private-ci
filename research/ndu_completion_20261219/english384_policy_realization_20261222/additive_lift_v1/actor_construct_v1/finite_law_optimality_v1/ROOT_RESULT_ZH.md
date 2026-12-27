# Root：有限 law 最优性结论验收

原独立包 0fefdeba6e3f20284f29490483593b3becc2e95b（4775840 B，SHA256 c110555b9cf77cf8c32e8863c3c8be7b1701c3f61f1b9a3ba560811ffa8c34d7）的 26 个成员全字节已核。Root 全文审读证明、八个数值/图/实际路径/原件接合模块，并确认所引原 flow 与已接受 actual owner 来源逐字一致，frame decoder 也同字。

独立 verifier 重算原全图 3368 节点、11 个预承诺程序及实际 owner 的 400 节点。Root 另外执行 25788 项交叉检查：所有保存标量节点值和风险、原服务支持分割、240 套完整合法动作的严格间隔、实际 owner 的 72 个选择、全部 400 个 operational state/事件/支持与转移、64 个 world 的零错误质量，以及两层 prefix 后的原全局值。

结论是原注册有限类中的真实 regret=0。所选动作 lower 严格超过所有其他合法动作 upper；以相同 terminal payoff、正质量 child 和严格保序 flow 倒向归纳，实际 baseline 达到 nodewise 上界。不是用两份区间相同替代真实值相同的证明。

原值包围宽度 43/2^98 约 1.35684e-28，表示数值包围误差。最小严格动作间隔为 826340174603834822619533 / 19807040628566084398385987584，约 4.17195e-5。十个其余固定预承诺程序的上界都低于 baseline 下界；不包括依 I0 免费切换程序的新控制类。

Root 未重新运行 H、encoder、Reader、参数构造或整套 flow。原 verifier 的四个尝试、前三个未完成原因、源码继任和真实工作量完整保留在原包 history。Root 的新验证只做上述原件及严格比较的独立接合，其源码和结果随附。

本结论限定于已接受 FIT64 law、固定 task/encoder 返回/P、合法菜单、服务成功 law、完整费用和公共时钟。它可以说明同一执行策略下 guarded 权重步为什么保持原 NDU；不能推导自然四模态生成的总体最优性。改变 terminal model、转移概率、资源费用、时钟或表示会形成新的优化问题，后继应直接计算这些参数对全局 NDU 的影响。

ORIGINAL_AUDIT_ENVELOPE.json 保留不可变原包的完整 original_utf8；其 payloads 包含全部原结果、源、参照、冻结请求及失败历史。README.md 中的源码装配和原件身份仍适用。ROOT_RESULT_REVIEW.js 是附加的纯缓存核对入口，输入为原结果与已验证的原 graph/teacher/policy/actual lifecycle/NDU 对象。
