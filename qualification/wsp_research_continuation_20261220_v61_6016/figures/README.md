# 固定278原根零收益图

CSV保留两个law、全部278状态的精确有理字段，共556行。PNG和SVG呈现这些保存值；浮点转换只用于显示，没有新价值或概率DP。

- [PNG](https://chatgpt.com/library?file_id=libfile_fde3_f-aff89583a95c81919cf37e6fe9abc62a_8da960a3c0b48191a74898256d846263&account_id=personal)
- [SVG](https://chatgpt.com/library?file_id=libfile_fde3_f-df9d79b545b481918ce6e1a569af39d7_8da960a3c0b48191a74898256d846263&account_id=personal)
- [完整实际原件](https://chatgpt.com/library?file_id=libfile_fde3_f-462f5019ddcc81919ff973afe7b97cf2_8da960a3c0b48191a74898256d846263&account_id=personal)

plot_exposure278_original.py保存实际绘图源码与原路径。render_figure.py仅改为显式目录参数、要求空输出目录，未再次运行科学或绘图。可将原件中含RESULT和全部field pages的scientific目录传入：

```sh
python render_figure.py --scientific-dir /absolute/path/to/scientific --output /absolute/path/to/new_figures
```

脚本核对RESULT SHA及每个完整页面。图像逐字SHA还取决于绘图库和SVG元数据；精确CSV及原字段身份不以图像SHA代替。
