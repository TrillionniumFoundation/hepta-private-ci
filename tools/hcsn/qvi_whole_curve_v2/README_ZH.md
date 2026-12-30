# Whole-curve v2

状态：源码与证明已冻结；四臂科学菜单尚未执行。

目标是降低精确有理数算术成本，并检验符号信息能否改善现有保守界。完整证明、固定实验臂和原始输入身份分别在 METHODOLOGY_ZH.md、MENU_V2.json 和 V2_SOURCE_FREEZE.json 中。

依赖只有 Python 标准库和已冻结的 sibling qvi_whole_curve_v1 模块。CPU600 包装器将 v1 的五个模块逐字复制到与 v2 同一 staging 目录，原 native source 和所有 fixture 逐字沿用。仓库内单独运行时应将 qvi_whole_curve_v1 加入 PYTHONPATH，并提供正常收集得到的 exact-v1 原行及实际 NATIVE_FIELDS.json；默认入口需要显式 --execute-reviewed-bound-menu。

四臂总计 784 条曲线、60160 ticks，每条保留七个聚合界与十个 logit 的 0/1/2 阶界。固定比较要求 round96 大于等于保存的 exact-v1 界，signed96 小于等于同系数 round96 界；任何失败保留。不同物理系数臂之间不预设大小关系。

独立算术核验使用逐位提取的参考程序，与候选基于整数位数的实现比较；精度为 16、96、256，覆盖二进制幂的两侧、零、非法输入和向下舍入反例。这些有限检查服务于实现正确性，不代替整段证明。

原 v1 的实数图与 native 浮点误差差距、完整 encoder 链、联合概率和全局 NDU 改进仍是各自的后继目标。
