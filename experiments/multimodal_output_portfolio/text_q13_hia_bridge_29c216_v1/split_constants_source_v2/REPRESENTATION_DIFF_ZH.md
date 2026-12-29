# 表示差异

sum原字继承q13_signed，原入口到total顺序不变，只删unused scale和四个affine/select后缀操作、改entry/module、ret改total。完整unified diff见diffs/COMPOSED_TO_SUM.patch。

affine只保留六入口词布局，新增真实helper以f1==21203选择21203*x或32768*x，末尾加8192*f2。完整diff见diffs/COMPOSED_TO_AFFINE.patch。两个函数均实际可达，不是空壳padding。

域内等价不是全输入旧新通用函数相等。sum mode=False；affine mode=True且alpha两词，外部mandatory门拒绝其它情况；官方新Core→其机器产物仍做all-input证明。没有改量化、参数、旧expected、target、旧proof、checker或budget。新角色与entry令workload成为新身份，必须新retain/context，不能沿用旧混合batch的SHA。
