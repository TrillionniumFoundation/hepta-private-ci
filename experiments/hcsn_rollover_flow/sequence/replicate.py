"""Independent module evaluation, longer horizon, fresh initialization and minibatches."""
# No module in this list occurs among the first study's train/dev/test files.
MODULES = ("asyncio/base_events concurrent/futures/_base email/message "
           "http/client html/parser importlib/metadata/__init__ json/decoder "
           "multiprocessing/pool os socket subprocess tempfile urllib/parse "
           "xml/etree/ElementTree stringprep random pickletools").split()


def replicate(code):
    # Use the original LIF body for the two-LIF control. Same .55 drive and trainable gate.
    from pathlib import Path
    raw = Path(__file__).with_name("blocks.cuh").read_text()
    lif = raw[raw.index("template<bool REV> __global__ void recurrent"):raw.index(
        "template<bool REV> __global__ void embedding")].replace("void recurrent(", "void spike(")
    changes = [
        ('"tune_tanh"};', '"tune_tanh","attention","lif"};'),
        ("end>13","end>15"), ("seed=17+", "seed=101+"),
        ("mode!=9&&mode!=12", "mode!=9&&mode!=12&&mode<=12"),
        ("if(rep==0&&mode!=2)", "if(rep==0&&mode!=14)"),
        ("int m=j?5:i;", "int m=i==14?2:(i==13||j?5:i);"),
        ("template<bool REV> __global__ void embedding", lif+
         "template<bool REV> __global__ void embedding"),
        ("else recurrent<false>", "else if(m==2)spike<false><<<B*D/TILE,TILE>>>(2,qkv,tab,z,mixout,d,dqkv);\n        else recurrent<false>"),
        ("else recurrent<true>", "else if(m==2)spike<true><<<B*D/TILE,TILE>>>(2,qkv,tab,z,mixout,d,dqkv);\n        else recurrent<true>"),
        ("steps/4","steps/8"), ("steps%4", "steps%8"),
        ("double elapsed=0,low=1e6;", "double elapsed=0,low=1e6,hit=-1;"),
        ("double dev=metric(net,data[1]);",
         "double dev=metric(net,data[1]);if(hit<0&&dev<=2.12)hit=elapsed;"),
        ("data[3];", "data[%d];" % (2+len(MODULES))),
        ('test_rows','first_test_file_rows'),
        ("auto test=metric(net,data[2]);", r'''double test=0;
        printf("],\"first_ms\":%.4f,\"files\":[",hit);
        for(int i=2;i<int(sizeof(data)/sizeof(data[0]));i++){
            double z=metric(net,data[i]);
            test+=z/(sizeof(data)/sizeof(data[0])-2);
            printf("%s%.7f",i==2?"":",",z);
        }''')]
    for before,after in changes:
        assert before in code
        code = code.replace(before,after)
    return code
