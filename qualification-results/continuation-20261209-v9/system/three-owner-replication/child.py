import decimal,json,sys,zipfile
kind,op,arg=json.load(sys.stdin)
if kind=='zip':
    with zipfile.ZipFile(sys.argv[1]) as z:
        if op=='read':s=z.read(arg).decode()
        elif op=='file-size':s=str(z.getinfo(arg).file_size)
        elif op=='CRC':s=f'{z.getinfo(arg).CRC:08x}'
        elif op=='namelist':s='\n'.join(z.namelist())
        elif op=='comment':s=z.comment.decode()
        else:raise ValueError(op)
elif kind=='decimal':s=','.join(str(int(decimal.Decimal(v).quantize(decimal.Decimal('1'),rounding=getattr(decimal,op)))) for v in arg)
else:raise ValueError(kind)
sys.stdout.write(s)
