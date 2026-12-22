冻结前静态自查：metadata脚本与实际launcher的 __main__ 身份不同。仅从外部库清单排除 __main__，两个入口原文件仍受完整bundle size/SHA验证；不放宽任何stdlib/native映射，不执行数学计算。原准备归档保留。
