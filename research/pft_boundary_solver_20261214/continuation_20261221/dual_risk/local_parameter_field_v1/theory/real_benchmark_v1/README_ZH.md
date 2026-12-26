# Newton / 单调对偶：一次同进程对照的准备

当前只准备入口与协议，真实 33-cell 求解未执行。root 发布并授权后，按固定顺序仅调用一次 Newton、一次原 field.solve_boundary(80,80)，共两次系数求解。FIELD 不重新安装或修改，无模型调用或新语料读取。

共享冻结 q/s、fit 保存 alpha 和同一 sqrt(q) 的 b 坐标，复用 SHA 固定的旧 benchmark.assess。每个终点重新计算 loss、energy、stationarity、强凸浮点下界，strict saved-F64 可行与数值 quality 分开保存。Newton 内部诊断与独立评估逐项比对，内部 success 不能覆盖独立失败。

原两个 SLSQP 只作跨运行历史上下文，附软件信息与原文件 SHA；本入口不再次调用 SLSQP 或 AD。配对墙钟/CPU 只对本次两个方法有效。一次固定顺序存在缓存和调度差异，不构成统计加速证明；实际残差、严格可行和精度差异必须与计时同读。

计时分开报告导入/线程、输入准备、各函数调用和返回坐标转换、独立验证及内部总窗口。Newton 内部停止检查属于其成本。窗口不含解释器启动及最终 JSON 落盘；外部 job 时间另留。BLAS 环境在 NumPy/SciPy 导入前设 1；若存在 threadpoolctl，额外约束并检查 pool，否则明确记录仅环境配置。

入口参数：
`python -B run_benchmark.py --family <local_parameter_field_v1> --output <new-empty-directory> --manifest-sha256 <published-SOURCE_MANIFEST-sha>`

输出目录须不存在。执行前后核对冻结文件和只读 q/s/d 数组身份。仅当两次调用完整、独立严格可行/质量门均过、Newton 诊断一致且身份不变时 exit 0；否则保存失败后 exit 2。没有自动重试、预算扩张、候选推广或原验收门修改。
