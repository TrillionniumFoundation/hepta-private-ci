# Root静态审阅及三项数学修订确认

本文件只确认已经阅读的源码、协议与纯数学文本，0 solver、0模型、0端点计算。QP科学协议仍为 d767e0ab94de7a0e06bc4bcdc0456f8daa336d7c6bf0165ab42e343691de58cb，worker为 bea5ce74f93b5bc0d3950c70aaa20565bfe6d89d36e7dab65c434623a9643161，没有因出版改变原计算合同。

Root已全文静审method/worker/entry/helper，逐字核16输入、两个profile共8份关键SciPy源及local supervisor差异。其SOURCE_REVIEW决定是core_source_qualified，执行地点和一次科学执行仍待实际正常private-stage probe结果；这不是QP执行或候选通过回执。

独立审阅原5916字节数学稿后的三个修订，现已逐节读取6755字节新稿并确认：

1. p_ref明确定义为理想sigmoid参考；实际p_hat的exp、加法、除法与terminal误差必须纳入e_j，否则Call/Put另加2epsilon_p。
2. 饱和包围只允许ell>b_minus或u<a_plus激活相应有限仿射界；判断未知就省该半空间。
3. 必要外域采用覆盖全部允许存储F32的原盒与原rho²，不借用量化收紧盒或rho_in。

平方范数对偶原式正确；本QP使用half目标，故2g才与剩余平方半径比较。内域对偶排除仍不推广为原完整B49或actualFP排除。未增加新候选、实际域排除或模型质量结论。

此次Git出版共20个文本文件：原PUBLIC_SOURCE_MANIFEST.json及其15项是前一份来源准备快照，原字不变；本次增加ROOT_FULL_SOURCE_REVIEW.json、新版数学稿、其Library v1回执及本确认。没有修改主报告V31，没有发布私有H、Q数组、权重或literal NPZ。完整私有16输入另在原Library准备包保全。

新增原件pins：
{
  "B49_DUAL_MATH_LIBRARY_V1.json": {
    "bytes": 878,
    "sha256": "c4275fe8622a9b95b8d83a4cc542287f6aeaedc5d7702318d066d0fa66cded78"
  },
  "Hepta_B49_Exact_Dual_and_Outer_Domain_20261220_ZH.md": {
    "bytes": 6755,
    "sha256": "594f9cbba041b7f94aadd635868e3d074d4f086bd758bc98472128cb8f5e9646"
  },
  "ROOT_FULL_SOURCE_REVIEW.json": {
    "bytes": 1560,
    "sha256": "ef372ab996e3ef3a5794832cef0f294b69e684b6a47922ebf44a3c77311f846d"
  }
}
