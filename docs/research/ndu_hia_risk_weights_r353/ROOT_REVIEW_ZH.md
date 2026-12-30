# 同次前向风险边际 HIA 后继

本目录冻结原完整源码包和七通道 HIA 实现。Root 已读取完整数学/数值合同、396 行 HIA、三件 caller 和 build helper，并核验全部 111 个成员身份。

实现按每通道五次 binary64 RNE 运算产生 p·(1−beta·(Y−mean)/scale)，保持同一已接受前向 tape、完整联合 law 和原括号。补丁新增同一工作账户中的批次预费，保留原 residual-first 顺序。

当前为 SOURCE_ONLY；新内核尚未编译或执行。两阶段 build→实际 ELF 绑定→65 次固定资格调用的 owner 与整数 oracle 正在单独冻结。旧五个镜像的资格不会转移给新镜像。P160、真实媒体训练、物理费用和全模型原生化仍有各自验证工作。
