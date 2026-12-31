# 固定线性约束的精确不可行性核验

## 接口与适用范围

`verify_linear_infeasibility(A, b, multipliers)`只核验固定问题A v≥b，其中v为实数向量。A、b必须是非空、有限的binary64浮点数组，形状分别为(m,n)、(m,)；Python浮点列表也可，整数、F32、复数和object数组会拒绝，以免发生未声明的精度转换。

乘子必须明确给定为Fraction、整数或整数(分子,分母)对。浮点猜测值不自动转换为有理乘子。函数不解LP、不搜索乘子、不调用模型、不把近零残差舍入为零。

## 数学根据

对输入每个F64值x，使用Fraction.from_float(float(x))取得其准确二进制有理值。若提供的λ满足λ≥0、Aᵀλ=0、λᵀb>0，那么任何假设的可行v都会给出

0=λᵀA v≥λᵀb>0，

矛盾。因此verified=true证明该固定实数线性不等式组不可行。λ无须归一化。verified=false仅表示本次给出的乘子未通过，不能反推出问题可行，更不能说明任意网络或不同特征合同的能力。

所有检验都用整数/Fraction算术。比如分别解释存储的0.1、0.2、0.3，再做有理和，0.1+0.2−0.3等于1/2^55，必须拒绝把它当作零。次正规数和比F64结果范围更小的正有理右端也不会消失。

## 通用例子

```python
import numpy as np
from tools.parameter_field.linear_feasibility import verify_linear_infeasibility

A = np.array([[1., 0.], [0., 1.], [-1., -1.]], dtype=np.float64)
b = np.array([1., 1., -1.], dtype=np.float64)
result = verify_linear_infeasibility(A, b, [1, 1, 1])
assert result["verified"]
```

这三条约束要求v1≥1、v2≥1、v1+v2≤1。非负加权和的左端精确为0，右端为1。

## 返回值与身份

返回JSON兼容字典，含三个独立条件、失败原因、精确annihilator/weighted_rhs/multiplier_sum。所有有理数以十进制整数分子和正分母字符串报告，不以float残差替代。

矩阵、右端、规范化有理乘子各有SHA256；problem身份绑定A、b及不等式方向，argument身份再绑定乘子。数组先复制为little-endian C-order F64并绑定shape/dtype/role，所以不同布局或端序不改变规范身份；+0与−0原始位模式仍区分，虽然其有理值相等。等价有理乘子的规范身份一致。身份只标识所核验的数据，不证明数据来源真实、未暴露或来自某个网络。

输入不被修改，返回值不引用输入数组。检查需要约O(mn)次有理乘加；大分子/分母会增加整数运算成本，本模块没有把它宣传为大规模LP求解器。

## 测试

15项单元检查覆盖二维矛盾、边界可行例、负乘子、1 ulp与最小次正规非零残差、F64十进制外观区别、低于F64范围的正加权右端、巨大整数乘子的精确消去、输入契约与只读输入不变、身份规范化和signed zero。全部测试使用公开通用小例子，不含私有模型、样本、标签或研究身份。
