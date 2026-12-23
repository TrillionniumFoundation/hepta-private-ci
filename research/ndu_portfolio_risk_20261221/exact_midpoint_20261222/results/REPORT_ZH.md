# 精确整数中点采样器：有限资格实际通过

固定五源、正式freeze及审阅文件在 ed75cd93383e4166dda82ee4bd4a4f80cb3d79fd 发布，11件逐字回读和真实远端ref核对后执行一次。H 1a2a24595ae-d253-11e34 实际succeeded/0，stdout50B/stderr0B双EOF，complete/durable/terminal confirmed。

## 实际覆盖

17个固定binary64向量×7档Q=119 profiles；全部329类别节点、4879小Q中点、128大Q边界请求、17指定编译拒绝和4指定cell拒绝保留。6337命名检查全部通过，没有浮点容差、概率floor、删掉正支持或按结果换输入。

独立参照使用Fraction直接严格不等式；大Q以二分求每个精确CDF的cell计数，未使用被测ceil公式。实际136次compile、5011次selector、47次二分共2450步、10001次逐类比较。所有原始actual/expected、期望拒绝堆栈和节点有理误差完整保存，gzip只压缩原始字节。

## 得到的具体结论

在预声明输入范围内，整数权重精确解码原binary64，计数总和Q、零p无cell、边界相等时下一类、count/Q可精确F64表示均通过。tiny/subnormal以及其顺序反转正常进入编译；正P*而q*=0被显式记录，不把该物理支持删掉。完整最大Q摘要见SAVED_PROFILE_SUMMARY.json。

全部固定profiles的CDF误差≤1/(2Q)、TV≤(K−1)/(2Q)，用Fraction比较。一般界的代数推导见source/THEORY_ZH.md；有限实验不是对所有可能binary64输入的穷举。

## 时间、身份与未自动继承的结论

入口到RESULT前wall 0.086204932秒、CPU 0.077522549秒，包含文件哈希、独立参照、日志和组件；不含解释器启动及最后RESULT/MANIFEST，不能当生产推理加速。
五源、正式freeze及14个选定runtime文件前后身份相同。随机draw0、模型调用0、未import Torch；选定runtime不是整个系统闭包。

新profile定义P*=精确binary64有理归一化，不能替代旧浮点cumsum/q52的原始结果；99候选及旧c_accept=0未动。真实selected-only批形状、共享随机坐标、成本和跨节点核仍需连接验证。小TV不保证普通重要性采样的支持或梯度无偏；硬完成约束仍按P*全部正支持核验。

公共目录完整保留START/RESULT/原manifest/实际退出及五份gzip原记录。gzip mtime=0，解压字节身份与ORIGINAL_MANIFEST一致；公共manifest排除自身，未压缩原件保留在ROG执行目录。
