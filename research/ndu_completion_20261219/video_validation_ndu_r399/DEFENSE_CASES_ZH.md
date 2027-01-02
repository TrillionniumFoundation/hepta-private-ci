# 纸面防错例与预期拒绝

以下不是已运行资格，也不是实际ABC求解前自动追加的新菜单；仅供root源审及后继saved-only检查。全部34等权、beta=1/4,d=1。

## 几何与决策

1. 全34项(1,0,0)：q=w²，F=-1/4-w²；COPY唯一最优，左导数0也正确停止。
2. 全34项(1,-1,1/4)：q=(w-1/2)²；唯一最优1/2，F=-1/4，较两端改善1/4；中点导数精确0。
3. 全34项(1/4,-1/2,1/4)：q=(1-w)²/4；唯一最优1，右导数0。
4. 全34项(0,0,1/4)：常数曲线，COPY最优但unique=false；singleton bracket不表示整个argmax集合。
5. 17项(0,0,0)、17项(0,0,1)：variance非零但曲线恒定；根带有宽度也不影响COPY最优证明。
6. 各17项(1/4,1/4,1/16)与(1/16,-1/4,1/4)：MSE最优0，但NDU F'(0)>0。
7. 各17项(4225/16384,-65/256,1/16)与(1/16,1/4,1/4)：MSE可下降，NDU却COPY唯一最优，平方差-133241/2^32。
8. 各17项(16641/65536,129/512,1/16)与(1/16,-1/4,1/4)：h=-1/1024、k=-771/131072、s=1033/1024，平方差-577913/2^34，F'(0)>0。这检查h、k均负时必须乘sign(h)。

6或8的有限默认包围若尚未分离选择点与COPY，只能INCONCLUSIVE；未实际运行，不声称默认精度已通过。

## 拒绝与前缀

- 非tuple34或数量33：exact 34 coefficient tuples required。
- 某行不是tuple3：exact A B c tuple required；此前完整行保留。
- 浮点A=0.5：TypeError exact Fraction coefficient required，不隐式转有理。
- 负A、|B|>2、c>1：RGB coefficient support。
- (0,1/4,0)：MSE Gram inequality，保B²及4Ac。
- (1,1,1)：STEP100 MSE support，保A_plus_B与endpoint。
- c=1/5：saved binary32 window denominator；限制来自本次保存词格，非一般有理MSE。
- 分母2^512：coefficient bit bound；保位数和外层原token。
- iterations=True、precision=True拒绝，不把bool当int。
- 非空journal：原Arithmetic入口拒绝fresh journal required；外层调用前须保存attempt。

有效算术出现负variance、根不等式或tangent低于可行lower等错误，完整保留并失败，不能删断言争取PASS。

## 后继保存数据验收

完整RESULT pin/终态/34行次序先核。随后从原有理数接合μ/variance；按保存h/k/s/平方差核导数、整数不等式核根、逐搜索核bracket、逐tangent核四角、最后核max-lower选择。这不重跑NN/test，也不把上游source的AST记录冒充本新模块执行。
