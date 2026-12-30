# 两个新增、独立核查的 V2 精度反例

这两个输入在原19文件冻结之外，以内联 `python3 -B` 各执行一次；没有重跑旧12方法或128例。随后将工具输出归档到本目录。`sqrt_cancellation.json` 保存捕获的 stdout 文本；`large_coefficients.json` 从完整工具 JSON 重新序列化，数值、字符串和字段保持一致，格式不冒充原 stdout 字节身份。原执行时间、450位 mpmath 参考方法、binary64输入身份、V2源码与manifest身份均在JSON中。

大系数案例固定 `b=5e307, dt=1, rho=curvature=b, beta=variance=reward=0, mean=float(-b*math.log(2))`。独立原方程在[-25,-15]上作256次450位二分，并以负侧tail公式交叉核对。V2为-18.714973875118524，参考根为-18.587761158159571492…，根差0.12721271695895246。近似delta和真实delta都为正；没有观测到1e291量级根，也不能把V2的2.42017e291绝对诊断残差说成绝对很小。

sqrt案例固定 `dt=beta=1, rho=curvature=reward=0, mean=2^-54, variance=2^-53`。H为恒等映射；450位原始RHS与独立有理化正表达式一致。V2返回value=rhs=residual=0，原方程根为1.5407439555097885969…e-33。

两次各自核验原19个V2文件哈希未变。V2发布提交为1475073bd1d1262860d016f28a4cbc3aeee1d30d。它们暴露精度缺口，不否认原finite-only接口或历史run1通过记录；V3是新增版本，未替换V2。
