# v4功能资格范围

BIAS3_V4_FUNCTIONAL_QUALIFICATION.json绑定当前冻结源，CPU为1.949876186秒。只复用已保存v1 first TRAIN world：711个physical states、780个augmented states。0新world、0参数拟合、0test访问，没有比较质量目标或挑选gamma。五个固定gamma均通过4321词/其他字段保护、实际Fraction球、原Actor、全部physical state的score非增及路径前缀资格。

动作评价层有4284次原predict，其中18次为完全未缓存probe；编码阶段另有3次原predict资格，共4287次。一次zero控制仅因完整checkpoint bytes相同而复用动作。成功只覆盖这个声明图，不能外推为全部输入域保证。

固定数值负例也通过：dot=[1,1]、bias=[0,3×2^-55]、gamma=1/4，原两个score均为1并选最低索引；保存后实际bias都精确减少1/4，但新score为.75与.7500000000000001，first-argmax翻转。因此实际bias的共同平移仍不能代替实际输出/前缀条件检查。

初次资格保留于BIAS3_V4_FUNCTIONAL_QUALIFICATION_initial.json（CPU2.225123757秒）。初次收据将底层4177词摘要字段覆盖成4321计数；随后只修正收据字段，保留原摘要并另存4321词计数与摘要，再执行当前资格以绑定最终源。两次均没有新world、参数拟合或测试访问；初次记录未删除，也未当作独立质量样本。

底层checkpoint_edit的147坐标delta容器仅用于运输请求。v4只填三个bias坐标，并额外保护全部w2和b2第四项。允许支持集由三偏置程序、4321词检查和协议声明共同限定；不能把继承的147容器尺寸误读为v4允许编辑147个参数。
