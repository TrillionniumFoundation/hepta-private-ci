# A：固定三候选与首次 USPS 解码
来源是实际 512 输入实验 82a5a6a41519e2356634ab5581c535e49716730f；只消费其保存的三个64维F64 bias，不重新拟合。
所有三 seed（7103/8207/9301）均进入评价，即使训练域 accepted=false；禁止挑选 seed、改变 ridge/半径或替换候选。
26个角色：原 USPS 压缩件1、producer freeze1、实际启动/终态/outer/driver/result/manifest6、原模型9、候选bias/proposal/roles9。
首末均核普通单链接文件完整SHA；实际 H job/request/argv、Owner wait0/ECHILD、driver与科学结果一致后，才准许首次原件解码。
所有三完整模型与候选角色身份、bias64个hex及原参数半径都先核。旧 data.npz 不读取，不读旧端点或旧标签。
usps_inputs.py逐字复用 f0c0afcefc2f02e9c72410ba126bfc761e10f739 的已发布转换；全2007行、固定原始顺序、ID3000000..3002006。
原压缩件1831726B，SHA a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e；只允许一次完整解码。
每2×2像素以Fraction合并后一次F64转换；固定32可见格的checkerboard，公共x由掩蔽图和mask组成。
目标与标签只用于实际端点返回后的指标，不能传入actor/生成器；转换同时产生它们并不表示live策略可见。
三seed分别保存所有2007个条件CE区间与所有负项，quality>=0、pixel error<=0、mean conditional net CE严格增加分别核验。
条件CE均值不等于均匀2007上下文的root CE；完整端点区间另存，供根单独预声明的root聚合，不以pooled替三门。
本组是SOURCE ONLY；输入槽尚缺即拒绝。没有USPS解码、模型调用或候选执行；也不声称NumPy/Torch初始化没有内部随机行为。
