# 已有依赖与待填真实身份

固定 checkout 为 /home/qian-qi/.cache/ndu-hia-fixed-compiler-d3-checkout-282018167c22-v1/checkout；commit d3e2c90173cf733e42b299d0c4274df4b593a12f，tree 8d8b0fb8d015fb7edab302498bb9ed4c74ab6f49。Root 的实际获取H1a2a85dd5bc-d253-1d0af已保存2580 tracked/72,216,576B；本资格不运行Git、不复制checkout、不执行冷启动工具，只核实际build的1080 dependency union。

Python为Root已识别的/usr/bin/python3.14，7,477,160B/SHA256 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，参数-I -S -B。Root仍以原实际身份派发，路径本身不是新测量。

Z3须复用已真实物化成功的z3-solver4.15.4.0站点，API version为4.15.4。本包不下载/解包/安装。RUNTIME_SELECTION.template.json中的z3_site、binding_sha256、library_sha256暂空；Root从原实际probe/solver identity填写，不能猜或预填passed。

两个SHA与原hia_safe_core._solver_identity的wire一致：按名称排序的顶层*.py，连续hash(name UTF-8+NUL+全字节+NUL)；共享库完整SHA。不能用wheel SHA、site manifest SHA或版本号替代。新代码实际加载后和结束时均核同，增加明确数量/长度门。

实际selection保存到本修订根transport_v1/RUNTIME_SELECTION.json，Root计算全SHA填唯一请求。source freeze SHA固定。bytecode写入禁用，新空pycache prefix避免使用旧checker pyc；任何HEPTA_HIA_* selector均拒绝，不因此改变安装或自动选Native parser/hash。
