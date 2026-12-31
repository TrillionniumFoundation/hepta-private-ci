# HIA R2 原始执行源

equilibrated_native.py 220行、diagnose_prefix.py 29行、diagnose_feature_relation.py 21行，原件共270行，另附原METHOD_R2_ZH.md。
R2继承R1同一选中normal/RHS、lambda与顺序，二次幂Jacobi采用DAD/DB并保留lambda D²；不是重新拟合目标。
prepare --r1 R1_DIR固定协议；reference --sha256 PROTOCOL_SHA执行一次原整数参考；仅成功才生成NATIVE_READY，允许run --sha256 READY_SHA。
实际R2在pivot index22返回5，未生成native授权，也没有native、copy或forward。
两个diagnose脚本是拒绝后的精确前缀与源码特征关系诊断，不参与输入选择或重试；证据明确区别事后诊断与预声明方案。
源目录下文件由这些原件生成；用全新目录重现。完整原数据及R1冻结工件来自授权证据包，依赖复用r1目录CSV；DEPS_SOURCE.csv补充本阶段精确源SHA。
旧packed资格模块的固定COMPILER路径限制同R1，修改需要新的身份与验证。
