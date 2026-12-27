# v3：保留原E6 decoder的147个已有参数编辑

本实验针对v1/v2的明确边界：zero159已改变terminal decoder，而且参数属于新增残差子系统。v3仅改原E6 w2前三行和b2前三项，共147个已有坐标；w1/b1、belief输出、tables及其他字段固定。原球、lambda={0,1/64,1/16,1/4}、alpha={.25,.5,1}、Direct/Adam4096保持。独立冻结新32训练、16选择、64测试，不重用前两次测试，不重试半径。

固定terminal winner t由原F64 score、legal mask及最低索引tie决定，score记m，真实learned-law风险效用记U_t。共同正尺度A下，continuation目标为m+(E[V_lambda(child)]−U_t)/A；inclusive teacher成本为.01+lambda。逐状态精确检查argmax映射和root support恒等式。实际p≠.5时STOP不能赢原terminal比较，是147域的明确能力限制。

真实F64加法写回后，actual delta以Fraction(saved)−Fraction(before)计算；不先浮点相减，不只检查计划delta。planned和realized二次目标/证书分别保存。模型质量由实际保存checkpoint构造的原NumpyPolicy.predict评分，每个physical state重算原w1/tanh/w2/b2/sigmoid。仅缓存受保护的represent输出，每world/unique checkpoint再以三个完全未缓存predict作位级资格；全部state核terminal词不变，E6首项核全score词。只有完整checkpoint bytes/hash相同时才复用动作，记录logical和actual成本。

fit/select没有nominal输入。seal后才读取完整172,222B原E6，按已封存recipe物化full checkpoint，saved147词与learner一致，canonical比较保护±0，再比较实际原Actor输出。新test seed在seal和物化收据验证之后才生成。失败只恢复research staging的整份before bytes，保留不可变候选与失败结果，不用负delta做inverse。

双方同一lambda×alpha菜单，以原E6 mean/risk/calls三预算选择，按原J排序，无合格者fallback。lambda0子菜单另作控制。完整14臂包括E6、zero147、8 raw臂和4 selected臂。主比较selected_direct−selected_adam，次比较相对E6与noprice。最终J仍为mean−pooled CVaR95(loss)/4−calls/100，不混入lambda。4,000次预注册whole-world配对bootstrap重算混合尾风险，pointwise近似区间条件于冻结模型，不含训练随机性和多重同时保证；mean/calls另给Hoeffding界。

优先官方Colab private CPU60，四个依赖阶段fit→select/seal→full物化→test+统计。源入口5124B、zip41591B，fit四输入合211796B。core存learner模型/元信息，checkpoints存full/staged/full_base；每份zip及单文件均拒绝超过4MiB，总输入不得超过8MiB。CPU45/46、wall60、AS1GiB由官方runner实际设置并回收证明，不能把协议声明当强制执行证据。Python/NumPy/zlib/线程/pools在fit实际记录，后续严格匹配。

Protocol SHA：92e49767ee21056f70d0c089ac52e8128aefe40284f01abb3a67c24b0b1fde3e。科学源码封存后不修改。功能资格和独立审计已通过，但本文件写入时尚未执行科学fit；无质量提升或生产采用声明。
