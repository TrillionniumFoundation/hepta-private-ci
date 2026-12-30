# R353 初始模型对照的执行前核对

完整 80 成员源码包已推送并全文回读；执行入口、三份私有输入、固定菜单及资源上限均已按原始字节冻结。Root 已通读六个新增模块、driver、inputs、owner、protocol、launcher、证明和资源契约；继承的十个数值模块与已审阅父版本逐字一致。

本轮仅新增八份初始参数 NN 和 saved-forward 区间，读取旧 64 份结果形成 64 个 context 与 32 个 split 比较。初始参数取两 seed 各自原始 80 个 binary64 words，以精确实数解释进入 P160 包围。旧 joint/radius=3 的可行控制和五个根中心为固定 anchor，不按结果重选。

初态最优值用完整 20 控制支持函数提供上界，增益下界为旧提案最优值下端减初态最优值上端。所有负、零及未定结果保留。完整全支持 gap 的宽度能否得到正结论须等实际结果，当前不预报成功。

staging 仅在新 ROG 目录写入冻结源文件、私有 manifest 和两份旧归档副本；前后逐字身份检查，不运行科学入口。未来通过正常 hepta-compute plan/execute/collect 使用 Colab 的 private CPU600 profile，不扩大权限、精度或科学预算。当前尚未创建或执行新云 plan。
