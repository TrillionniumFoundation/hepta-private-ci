# 8cd860 文稿定位与实现范围补充

本补充不改冻结源或结论。绑定 SOURCE_MANIFEST SHA256 `8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486`，THEORY SHA256 `19a06f1949ff4b5efd883cabd53055b40d5a5f47cad6e4292e542f234d1acd69`，IMPLEMENTATION_CONTRACT SHA256 `e9c60aed873d96f4ec3760996d3c397034317ebcf21d1bf721d6d7e6db1a69a3`。

1. IMPLEMENTATION_CONTRACT_ZH.md 第 22 行写 `ds_value.value_row`。实际完整源没有这个函数；对应的是 `provenance/00_ds_value.py:72–121` 的 `one_class`，其中 85–98 行分开求 optimal child 包络和 own-policy child 值。
2. 同文第 23 行与 THEORY_ZH.md 第 9 行写 `ds_value.aggregate`。实际 `aggregate` 是 `ds_value.evaluate` 内的局部函数，见 `provenance/00_ds_value.py:124–145`；不能按模块属性调用。其固定 μ 的 initial G 结论正确。
3. THEORY_ZH.md 第 201 行称 leaf 值及标量 offset 可共享 θ。源码仅允许 leaf offset 的 Jacobian 非零；非 leaf 费用 offset 被固定，见 `source/jg_reverse.py:65–67` 与独立 `source/jg_directional.py:147–149`。宜读作“leaf affine 值和 p 可共享 θ；非 leaf 费用固定”。通用定理允许更多路径，但当前参考实现不包含可训练费用。

这三项均是文稿可定位性／范围措辞问题，不是本次发现的数值错误，不要求修改已冻结数学源才能保留其 source-only 结果。后续可另附勘误或在新身份文稿中修正。
