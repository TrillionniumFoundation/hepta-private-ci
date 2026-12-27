# 预案执行修正

按 NEXT.md 完成源码封存并重载全部 5 例开发案例之后，confirm.py run 的首次启动在 study 起始处的父件校验因漏导入 MODEL 抛出 NameError。其时已用固定种子生成内存面板，尚未对第一例调用 job，未查看样本或得分，未生成动作、计时及评估文件。

保留原封存代码及 next_frozen.json。resume.py 只从既有 pool 导入同一常驻父件，在调用冻结入口之前补齐 confirm.MODEL。校正脚本及本文单独封存为 resume.json，程序与选择规则、抽样顺序、数量、上限及评分不变。以 python3 -B resume.py verify 复核，原 confirm.py post 入口不受影响。
