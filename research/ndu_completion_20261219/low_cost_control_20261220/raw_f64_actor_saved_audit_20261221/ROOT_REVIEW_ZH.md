# Raw96 R2 保存结果审计：root 源码审阅

root 已逐行读 audit_math.py、audit_custody.py、audit_saved.py 与协议，并核对远端迁移回读的四源身份。候选清单 SHA256 为 a6be04d7048b66c21fa68ab2ce7e1678e140ce9b7d85e4cf1d6ce54e53882b54。此次提交是执行前的源与审阅记录，不是审计通过结果。

精确数值路径从每条实际保存的96个binary64位串开始，使用标准库 struct 与 Fraction.from_float，再由 Fraction 的 nearest-even round 形成整数。完整有限性、域、used、onehot、remaining拒绝顺序保持；独立回算三点积及每项有号范围。所有2048字节分配对象的before/after重建覆盖成功和拒绝，并核完整64位ABI/Core返回。

闭包检查区分原运行记录的1303项身份与归档实际包含的48项源码/编译器/profile；不会把前者说成此次重新读取全部原文件。24个target、48个stage和child、完整真实wait链及原工具终态都单独连接。R1实际失败保留，R2不覆盖它。

未发现阻止后续运行的确定错误。audit snapshot自身不检查硬链接计数，因此解包外层必须按协议拒绝tar符号链接、硬链接、额外成员及路径穿越，只写新的目录；执行前另核四源和清单的精确字节。实际审计还需独立父进程的返回码、完整stdout/stderr、部分失败保留和输入前后身份核对。

未导入或执行候选审计，未重跑原模型、案例生成器、原生入口或编译器。该审计只重算原保存结果，不产生新的泛化、推理延迟或速度比较。
