# 低/高分支独立保存证书复核器：静态审查

审查状态：未见阻断；只读完整源码与冻结协议。没有执行本复核器，没有解压或重算矩阵，没有 LP、模型、PMF、策略或训练调用。实际通过仍需本次唯一授权运行及可信终态。

## 冻结身份

- VERIFY.py：20330 B，SHA256 1bacf12b495f1a681870738ce4a53adef94b08ef856663e4e8bd01976a517caa。
- PROTOCOL.json：20048 B，SHA256 6d339383739e484ee66303351f44e6906ceec529bc2d5517a3030ff2f15fcf3e。
- 协议列 66 个输入角色，包含 14 个低分支原输入、两组原源码/协议及结果/输入与源码 after 回执。读取工具返回完整文件和上述身份。

## 已审查的实质

1. 独立 canonical binary Fraction 解码：符号、最短无前导零整数、正分母、既约、零符号、位宽、边界、gzip 解压身份和无尾部字节均核验。JSON 有理数以十六进制重构，独立计算有理数字节 hash 和 Q64 floor/ceil；未通过 JS 数字转换。
2. 401 等式、43 不等式和 1469 列的实际系数按行解码、独立转置。每组 before/after 各完整重算 1469 列与 RHS，三组共 8814 列及 6 个保存向量；不导入原 builder/core/solver。
3. 两低分支组合 y 自由、w 非负、gain 权重为零、free tau=0；高分支 gain 权重和为1、free tau=1。只有质量行可增加 r=max(0,-min C_x)，要求每个非负列增加同一 r、RHS 增加8r，原质量行确为所有1468非负列系数1且 RHS=8。低数值臂必须严格负 RHS；解析臂正 RHS 保留。高上界必须严格负。
4. 高分支 normalized/repaired 的字段分别是 equality_duals/normalized_inequality_duals 与 equality_duals/inequality_duals，mass_row/mass_weight_added/RHS_before/RHS_added 与真实保存 schema 相符；低两臂 y/w/repair 亦一致。所有标量和压缩/原向量身份经各证书与 ARTIFACTS 交叉绑定。
5. 原 low/high/center/global 的拼接明确继承旧192点支撑覆盖、primary全eta筛选、center对偶、world到matrix构造和baseline可行性。所得上界仍是正的 U11，不由这次审查宣称最优值精确为零。
6. 所有66输入前后重新读取，原protocol/source当前字节前后核验；失败清空conclusion，保留已完成arms/counters和traceback，独占输出并fsync，无自动重试。实际CPU/AS/FSIZE设置与读回、H请求与enforcement声明分开。

## 范围

这是静态实现/数学方向审查。它不是 8814 列的独立计算回执，不替代原world/probability构造、center证书或真实H终态。主程序只用stdlib，网络及子进程调用被审计钩子拒绝；未发现本次固定输入范围内的阻断。执行配额原样保持。
