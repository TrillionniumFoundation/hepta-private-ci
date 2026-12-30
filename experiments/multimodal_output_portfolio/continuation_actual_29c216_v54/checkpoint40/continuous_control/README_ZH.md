# 连续输出控制的局部极限合同

本包是独立数学正文、反例和未来有限检查合同；没有新模型、求解器、训练、H、native、云运行或Git ref更新。全部actual为空。原9e/7876、费用和实际结果保持不变。

## 建议阅读顺序

1. THEORY_ZH.md：同现金盒的有限算子、显式矩误差、diffusion/jump、四模态条件allocation、点费用/QVI、jump BSDE比较边界、固定任务μ和训练范围。
2. CONDITIONS_AND_COUNTEREXAMPLES_ZH.md：盒外非单调、错误缩放、终点reset跳跃、Lipschitz跳跃比较失败、非凹梯度和shared actor不可拼接的完整反例。
3. FUTURE_EXPERIMENT_CONTRACT.json：36条合成有限记录的完整待实现合同。只有8条补充解析控制和7组四网格关系；不以四个网格点验证全域收敛。
4. READSET.json及provenance/：所读原文字节、路径和阅读范围。来源复制不等于执行，也不把未读原文标为已审。

主要可直接使用的结论是统一一步矩误差到生成元误差的式(8)，合法域上的非扩张及有限图累计式(28)，以及固定critic/law allocation的gap(20)/(21)。平方根风险的二次近似误差是单侧的，已核二次子问题gap可加一次E_quad转成原条件目标上界。

当前四模态源码的quarter输出份额、16个physical tick、risk h=1/4、γ=4/5与2层flow，是固定有限模型身份。要研究连续动态份额，需要新state-dependent输出/计算控制合同、预算/时钟标定及统一误差，不能靠重命名这些常量完成。

## 待完成

未来36条检查的producer、真正独立saved reader、carrier和root审核均未实现/未发生。本稿不将7727 frontier消费者自己的关系检查称作第二独立算术准入器；该后继仍待单独作者和根审核。

完整PDE/QVI/BSDE适定性与比较、全域数值稳定/收敛、真实encoder充分性、shared actor部署实现性及hard codec全部参数训练没有由本包关闭。引用文献的范围见REFERENCES_ZH.md。
