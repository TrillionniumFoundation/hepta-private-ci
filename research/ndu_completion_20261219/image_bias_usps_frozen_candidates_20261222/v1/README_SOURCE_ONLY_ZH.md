# USPS 三固定候选完整评价候选
这一实现延续实际完成的512输入实验；三候选都保留，训练域拒绝不作过滤。
原实验H1a2a46db9ac-d253-154fa实际0，科学213.768645098s/CPU212.913618705s，outer228.665685740s；这些是原实验窗口而非USPS估计实测。
原seed7103/8207/9301的质量均下降，root CE严格负；USPS不改半径/ridge/候选，不以新域选择更好的seed。
完整2007样本×3seed×2端点；3.85M完整叶、4.62M Dense/7.78G注册MAC，所有audit成本记入。
这是两个输出（token/image）的固定跨域评价，不是四模态生成，也不宣称IID新holdout、泛化或生产adopt。
完整逐端点CE区间保留；均值条件CE和均匀2007-context root CE分开，后者需单独保存分析。
候选目录包含可执行薄driver、完整保存检查、原Owner接线和metadata入口；当前仅SOURCE ONLY，尚无USPS解码/模型执行。
PLAN.template保留空预算，PLAN.proposed是基于原实耗的新预算建议；最终PLAN/INPUT_BINDINGS及runtime冻结由根审定并发布。
所有来源先核字节；父run、原候选和旧冻结都不改。新source每逻辑组<500行，机械引用单独列明。
