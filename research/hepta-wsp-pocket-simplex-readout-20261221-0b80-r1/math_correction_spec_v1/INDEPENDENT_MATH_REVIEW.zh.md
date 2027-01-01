# 核心公式的独立静审记录

审查者：/root/hia_runtime_audit。审查对象是发送给其的数学公式与边界说明；不是未来求解器源码，也不是一次数值试验。

确认：平移投影 ell+Pi_(s Delta)(z−ell)，H_jj>0的BCD列中心，下界LMO ell^T G+s min G，以及相应FW界成立。a为正整数、sum a=M且0<beta<=1时，1<=ceil(beta a)<=a，所以prior-grid初始化可行。R=0时b=a为单例。量化须从实际存储F64字的精确Fraction残差取数，任何负残差或R>0但S=0都拒绝，不静默clip或fallback。最大余数分配后sum m=M、m>=b，F32 grid可精确表示。正则reference保持pi*，prior-grid初始化的变更须单列。

Proper-score恒等式确认。措辞修正：只能排除非平凡弱支配或所有标签严格改善；q=pi的逐标签全相等仍允许。范围是同一输入、同一输出、全支持pi、全部可能标签，不推出平均泛化不可能。

本记录0模型、0数值执行、0拟合、0评分、0native；不提供质量背书或执行批准。完整修正规格包括另外的表达范围、量化误差和协议要求，仍供root全文审阅。
