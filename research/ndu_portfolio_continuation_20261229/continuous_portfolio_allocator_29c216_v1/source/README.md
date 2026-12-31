# Scalar-risk bare-simplex allocator

Source-only，两份活跃标准库模块；没有执行候选、saved checker、H或Git。

source/scalar_allocator.py：精确Fraction的15支持KKT枚举、64步有理二分。
saved/verify_allocator.py：独立原方程/KKT/平方/原F-gap验收，不导入producer、不消元、不isqrt。

FIXED_INPUTS.json为root登记5例完整有理输入。仅bare Δ4，R严格正对角，完整L及z0。原始τ文件全留：15支持的矩阵、rhs、weights、lambda、slack、variance、精确符号和拒绝原因。没有clip-renormalize。最终按原F gap≤1e−12记MET，否则HOLD；均分比较和distance²≤2gap/eta完整保留。

固定最多203τ、3045个≤5阶系统、10个最终Q96根、210个成功数学文件。128MiB只覆盖数学raw及有限失败保全；外层archive/source/lifecycle另计。未来owner、时间/CPU/AS及actual未准入。

接口均为回调库：
- scalar_allocator.produce_registered(input_bytes, put)
- verify_allocator.verify_registered(input_bytes, read, file_names)

put必须由受审owner做独占、有界、完整持久写入。返回值及AllocationFailure.prefix使用显式可逆Fraction wire，pending_bytes是完整原件。saved只消费既有完整成功数学文件；source/H生命周期在外层另核。路径是两层相对名cases/c00_qp_000.json等，统一数学子目录下需至多210件，不能沿用旧owner的128文件帽。

IMPLEMENTATION_CONTRACT_ZH.md给正确性与有限上界；RESOURCE_CONTRACT.json和INTERFACE.json给机器合同。FUTURE_NORMAL.template.json保持null/flagsfalse。所有Git identity仅本地计算，没有上传或ref操作。

