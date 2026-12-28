from pathlib import Path


def attach(code):
    code=code.replace("int mode=7+(run+rep)%4,seed=503+rep*14;",
                      "int mode=8,seed=607+rep*14;")
    at=code.index("int main(int argc")
    body=Path(__file__).with_name("retention.cuh").read_text()
    code=code[:at]+body+"\n"+code[at:]
    point="double rate=0,weight=0;"
    assert code.count(point)==1
    return code.replace(point,"memory_test(net,data,tab);\n        "+point)
