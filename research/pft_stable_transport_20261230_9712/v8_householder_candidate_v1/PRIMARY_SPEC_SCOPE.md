# V8 浮点存储的规范来源

Root检索并读取ECMAScript 2026官方规范中的DataView.prototype.setFloat32与NumericToRawBytes条款。前者进入float32写入；后者规定binary32的roundTiesToEven编码，显式littleEndian参数选择字节序。

- https://tc39.es/ecma262/2026/multipage/structured-data.html#sec-dataview.prototype.setfloat32
- https://tc39.es/ecma262/2026/multipage/structured-data.html#sec-numerictorawbytes

本说明不新增规范符合性测试或数值运行。实际固定候选的接受证据仍是已保存的1536 B逐字等于原精确RNE；未存储F64残差和stored F32残差保持分开。
