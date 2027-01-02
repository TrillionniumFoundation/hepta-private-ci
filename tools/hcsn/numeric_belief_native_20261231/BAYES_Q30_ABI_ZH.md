# 恢复版 Q16/Q30 原生 ABI

该文档恢复原数值合同。新生成的 HIA 图必须取得独立资格，不能继承已丢失旧图的资格。

函数：bayes_q30_step(readbuf config, mutbuf state, u32 observed) -> u32。所有字段 little-endian。

| 缓冲/偏移 | 字段 |
|---|---|
| config 0 | BQ16，4 字节 |
| config 4 | K:u32，1..64 |
| config 8+8i | p_i:u32，1..65535 |
| config 12+8i | h_i:u32，0..32768 |
| state 0 | BQ30，4 字节 |
| state 4 | 同一 K:u32 |
| state 8 | cursor:u32 |
| state 12+8i | a_i:u32，0..2^30 |
| state 16+8i | b_i:u32，0..2^30 |

Config 长度恰为 8+8K，state 恰为 12+8K；拒绝多余字节。输入全局 sum(a+b) <= 2^30。a,b 表示假设及两个隐状态的联合质量。observed 只允许 0/1。绑定层的 signed observation -1/+1 转换为 0/1。

## 算术

令 Q=65536，M=2^30。cursor=0 的首个观察跳过 transition。之后：

~~~
tplus  = ((Q-h)*a+h*b)//Q
tminus = ((Q-h)*b+h*a)//Q
~~~

Observed=1 时 u=tplus*p//Q、v=tminus*(Q-p)//Q；observed=0 时交换似然。全部假设共用 S=sum(u+v)>0，然后 a_new=u*M//S、b_new=v*M//S，最后 cursor 加一。

第一遍验证所有参数、状态、总质量和归一化 S；失败前没有写入。第二遍重算本假设的两个分量，再写回二者。不同假设不读取对方状态。Owned transport 提供不相互别名的独立缓冲。

检查后的转移和似然乘积不超过 2^46；归一化乘积不超过 2^60。图使用 unsigned checked 整数，无浮点/FMA。源码生成器、整数参考和实际 native 回执均保存以便审计。

## 失败语义

| 码 | 含义 |
|---:|---|
| 0 | 成功 |
| 10 | 头部、K、精确长度、observed 错误 |
| 11 | p/h、分量或全局质量越界 |
| 12 | 整数似然总质量 S=0 |
| 13 | cursor 已为 2^32-1 |

正常拒绝时 config 和整个 state 字节不变。异常执行结果不能视为成功，也不能换 request key 盲目重试。隔离内存缓冲的拒绝合同不等价于外部文件在任意进程终止时的事务保证。

## 模型绑定

裸核不含模型哈希。binding.py 的 BoundModel 绑定完整 F32 model_id、config SHA256 和 runtime_id。runtime_id 覆盖 HIA 源、原生 image、安装身份、binding、Q30 wrapper、共同 native transport 和 loader 源码。Checkpoint 也绑定这些身份，错配在 native 前拒绝。Driver 从实际合法 F32 张量导出 config 并建立身份联系。

参数改变后一般必须从 genesis 或完整观察历史重放，不能把旧后验重命名为新模型后验。哈希本身不证明调用者给出的元数据真实性。

## 精度

Q30 与连续 F64 或 log-domain 过滤不逐字等价；小分量可能被整数舍入消除。归一化后质量损失最多 2K-1 个 Q30 单位。仅供展示时可以再除以 sum(a+b)，但不得将展示值回写后称作原生结果。

给定同一旧状态，令理想未归一质量 v_i、实际整数质量 u_i，T=sum(v_i)，S=sum(u_i)>0，E=T-S。首次观察 0<=v_i-u_i<1，后续观察每分量差小于2。有：

~~~
||u/S - v/T||_1 <= 2E/T
~~~

最终 Q30 floor 另增加小于 2K/M 的 L1 误差。这是条件单步界。较小 S 会放大误差；有限序列验证不是无限时长精度、非消失或任务泛化保证。
