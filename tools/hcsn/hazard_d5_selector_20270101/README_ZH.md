# Hazard D5 精确选择器 R0（待官方资格）

这是一组独立的新源码，严格限定共同分母 D5=7,372,800、声明短历史t≤5、最多32行、总重数≤256和Q2..Q24。原hazard-fit R0、已执行的原生高斯程序及任何owner均未改动。

核心交付：

- `source/selector_d5.py`：16位limb精确算术、符号Horner、相邻候选乘积比较、精确D5适配和帧编码。
- `source/hazard_d5_selector.hepta`：真实Core v9指令组成的14函数、92block、677条operation/terminator。唯一外部f0使用原borrowed-buffer ABI；没有新opcode、浮点运算、动态Core分配或递归。
- `source/generate_hia.py`：确定性的源码拼写器，包含局部值/边/调用类型一致性检查；它不替代官方HIA验证器。
- `source/qualification_cases.py`、`source/qualify_once.py`：预定110正向selector、28原生拒绝及全部参考算术/完整小网格对照。
- `source/oracle_mixture_fit.py`、`source/oracle_path_evidence.py`：已执行旧hazard-fit R0的独立Fraction oracle原字节副本，SHA保持；本切片没有重新运行它们。
- `PROTOCOL_R0.json`、`SPEC_AND_PROOF_ZH.md`、`STATIC_BUDGET.json`：冻结数值域、位宽、内存、有限成本及待验门。

现在仅完成源码编写、文本生成和Python AST检查。一次源码生成器括号错误及其修订后的文本生成exit0保留在私密construction history中；它不是参考算术失败，也不是官方HIA或native执行。**本切片参考资格0、官方parse/verify/emit0、VM0、native0。**

只有另行审阅并冻结完整官方Hepta checkout、Python/ld环境和进程资源封套之后，才能执行如下入口（占位路径不构成已观察环境）：

```sh
python3 -I -S -B source/qualify_once.py \
  --protocol PROTOCOL_R0.json \
  --hepta-root <exact-readback-of-Hepta-dc7c2d6> \
  --output-parent <new-create-only-private-directory>
```

主进程计划CPU180/190s、main240s、outer300s、AS1GiB、payload16MiB/1024文件、ZIP32MiB；没有自动重试。官方compile内部会重emit，所以总emit计划2而不是1。若任何入口、编译、原生或保管门失败，保存该次原始失败，不改阈值后冒充同次成功。

marker与RESULT不是独立完成证明：验收必须同时获得完整原始返回、无FAILURE、源前后身份、ZIP全成员CRC/SHA回读以及实际outer/provider终态。理论中的62,300,172是源操作/terminator保守界，非实测VM fuel或机器时钟。

该数值入口不认证episode来源、独立性或真实cursor。精确拟合更高的原目标也不授予参数写入、同历史迁移、在线学习或控制收益资格。一般256位Fraction、T64及±2^-200反例不属于本D5合法域；适配器对此明确拒绝。
