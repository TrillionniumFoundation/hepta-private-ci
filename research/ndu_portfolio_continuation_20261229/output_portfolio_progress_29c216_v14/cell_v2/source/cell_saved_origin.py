"""Strict saved producer admission. No producer, graph builder or root solver."""
from pathlib import Path,PurePosixPath
import io,struct,zipfile
import cell_contract as K
import cell_io as I


def fields(x,names,where):
    I.need(type(x) is dict and set(x)==set(names),'Complete '+where)


def pin_value(p):
    fields(p,('bytes','sha256'),'byte pin')
    I.need(type(p['bytes']) is int and 0<=p['bytes']<=K.TOTAL_CAP,'Strict byte length')
    I.need(type(p['sha256']) is str and len(p['sha256'])==64 and
           all(c in '0123456789abcdef' for c in p['sha256']),'Full SHA256')


class ProducerOriginals:
    def __init__(self,args,source,source_sha,output,guard):
        self.guard=guard;self.source=source;self.source_sha=source_sha
        self.root=Path(args.producer_root).resolve(strict=True)
        I.need(str(self.root)==args.producer_root,'Canonical producer root')
        I.disjoint(self.root,source);I.disjoint(self.root,output)
        admission_path=Path(args.producer_admission).resolve(strict=True)
        for target in (self.root,source,output):I.disjoint(target,admission_path)
        self.admission_raw,self.admission_record=I.read(admission_path,1<<20)
        I.need(K.pin(self.admission_raw)['sha256']==args.producer_admission_sha,'Root producer-admission SHA')
        a=K.strict_json(self.admission_raw,1<<20)
        fields(a,('schema','approved','source_manifest_sha256','producer_root','artifacts',
                  'external','root_full_original_admission'),'producer root admission')
        I.need(a['schema']=='ndu.q4.cell-producer-root-admission.v1' and
               a['approved'] is True and a['root_full_original_admission'] is True,
               'Explicit independent root admission, not producer self-approval')
        I.need(a['source_manifest_sha256']==source_sha and a['producer_root']==str(self.root),
               'Exact current source and producer namespace')
        fields(a['artifacts'],('RESULT.json','PROCESS.json','RECEIPT.json','OUTPUT_MANIFEST.json'),
               'four full producer artifacts')
        for p in a['artifacts'].values():pin_value(p)
        self.artifacts=a['artifacts'];self.external_records={}
        external=a['external']
        fields(external,('exit_code','stdout','stderr','tool_records'),'external process originals')
        I.need(type(external['exit_code']) is int and external['exit_code']==0,'Actual external exit zero')
        logs={}
        for role in ('stdout','stderr'):
            logs[role]=self.external_original(role,external[role],output,2<<20)
        I.need(logs['stderr']==b'','Complete external stderr is empty')
        traces=external['tool_records']
        I.need(type(traces) is list and 1<=len(traces)<=16,'Complete nonempty external tool records')
        total=0
        for index,record in enumerate(traces):
            raw=self.external_original('tool_%02d'%index,record,output,2<<20)
            total+=len(raw);I.need(total<=4<<20,'External tool raw-byte cap')
        self.external_total_bytes=total
        self.snapshot=self.scan()
        for name,p in self.artifacts.items():
            I.need(I.same(self.snapshot['files'][name]['pin'],p),'Root artifact joins '+name)
        manifest=self.json('OUTPUT_MANIFEST.json')
        fields(manifest,('schema','files','total_bytes'),'producer whole output manifest')
        I.need(manifest['schema']=='ndu.q4.cell-output-manifest.v1' and type(manifest['files']) is dict,
               'Producer manifest schema')
        I.need(set(manifest['files'])==set(self.snapshot['files'])-{'OUTPUT_MANIFEST.json','RECEIPT.json'},
               'No missing or extra producer artifacts')
        total=0
        for name,p in manifest['files'].items():
            pin_value(p);I.need(I.same(p,self.snapshot['files'][name]['pin']),'Complete manifest member '+name)
            total+=p['bytes']
        I.need(type(manifest['total_bytes']) is int and manifest['total_bytes']==total,'Manifest complete byte sum')
        receipt=self.json('RECEIPT.json')
        expected_receipt={'schema':'ndu.q4.cell-local-receipt.v1','role':'producer','passed':True,
            'source_manifest_sha256':source_sha,'output_manifest':self.artifacts['OUTPUT_MANIFEST.json'],
            'result':self.artifacts['RESULT.json'],'process':self.artifacts['PROCESS.json'],
            'external_exit_and_full_logs_required':True,'actual':None}
        I.need(I.same(receipt,expected_receipt),'Receipt complete typed joins')
        I.need(logs['stdout']==self.fetch('RECEIPT.json'),'Whole external stdout equals receipt bytes')
        self.check_process();self.check_source();self.check_request_inputs()

    def external_original(self,role,record,output,cap):
        fields(record,('path','pin'),'external original '+role);pin_value(record['pin'])
        path=Path(record['path']).resolve(strict=True)
        I.need(str(path)==record['path'],'Canonical external original')
        for target in (self.root,self.source,output):I.disjoint(target,path)
        raw,current=I.read(path,cap)
        I.need(I.same(current['pin'],record['pin']),'Full external original '+role)
        self.external_records[role]=current;return raw

    def scan(self,check_work=True):
        files,dirs=I.inventory(self.root);I.need(len(files)<=K.MAX_FILES,'Parent file count')
        records={};total=0;want_dirs=set()
        for name in files:
            if check_work:self.guard()
            raw,record=I.read(self.root/name,K.FILE_CAP)
            total+=len(raw);I.need(total<=K.TOTAL_CAP,'Parent complete bytes')
            records[name]=record
            for p in PurePosixPath(name).parents:
                if str(p)!='.':want_dirs.add(str(p))
        I.need(dirs==sorted(want_dirs),'Parent has only registered artifact directories')
        return {'schema':'ndu.q4.cell-producer-snapshot.v1','root':str(self.root),'files':records,
                'total_bytes':total,'external_files':dict(self.external_records)}

    def fetch(self,name):
        self.guard();I.relative(name);I.need(name in self.snapshot['files'],'Complete saved member '+name)
        raw,record=I.read(self.root/name,K.FILE_CAP)
        I.need(I.same(record,self.snapshot['files'][name]),'Exact saved original unchanged '+name)
        return raw

    def json(self,name):return K.strict_json(self.fetch(name))

    def check_process(self):
        p=self.json('PROCESS.json')
        fields(p,('schema','role','status','source_manifest_sha256','elapsed_ns','first_work_alarm',
                  'preservation_errors','runtime_kind','pid','single_cpu','cpu_soft_seconds',
                  'cpu_hard_seconds','address_space_bytes','work_seconds','close_seconds',
                  'absolute_seconds','mathematical_actual_inherited'),'producer process')
        I.need(type(p['elapsed_ns']) is int and 0<=p['elapsed_ns']<=180_000_000_000,
               'Producer recorded absolute bound')
        I.need(type(p['pid']) is int and p['pid']>0,'Producer strict process identifier')
        expected={'schema':'ndu.q4.cell-local-process.v1','role':'producer','status':'COMPLETE',
            'source_manifest_sha256':self.source_sha,'elapsed_ns':p['elapsed_ns'],'first_work_alarm':None,
            'preservation_errors':[],'runtime_kind':'root_local_process','pid':p['pid'],'single_cpu':True,
            'cpu_soft_seconds':90,'cpu_hard_seconds':120,'address_space_bytes':768<<20,
            'work_seconds':120,'close_seconds':60,'absolute_seconds':180,'mathematical_actual_inherited':False}
        I.need(I.same(p,expected),'Complete process/resource identity; no preservation error')

    def check_source(self):
        before=self.json('SOURCE_BEFORE.json');after=self.json('SOURCE_AFTER.json')
        current=I.source_snapshot(self.source,self.source_sha)
        I.need(I.same(before,after) and I.same(before,current),'Parent source before/after/current bytes and tokens')
        raw=self.fetch('SOURCE_ORIGINALS.zip')
        I.need(22<=len(raw)<=5<<20,'Complete source archive size')
        end=struct.unpack('<4s4H2IH',raw[-22:])
        I.need(end[0]==b'PK\x05\x06' and end[1]==end[2]==0 and end[3]==end[4] and end[-1]==0
               and end[5]+end[6]+22==len(raw),'Exact source archive EOF and central directory')
        with zipfile.ZipFile(io.BytesIO(raw),'r') as ar:
            entries=ar.infolist();names=[x.filename for x in entries]
            I.need(names==sorted(before['files']) and len(set(names))==len(names)==end[4],
                   'Exact whole source archive namespace')
            for member in entries:
                I.need(member.compress_type==zipfile.ZIP_STORED and not member.is_dir()
                       and not member.flag_bits&1 and member.file_size<=4<<20,'Source member form')
                body=ar.read(member)
                I.need(I.same(K.pin(body),before['files'][member.filename]['pin']),
                       'Complete source archive member SHA/CRC '+member.filename)

    def check_request_inputs(self):
        request=self.json('REQUEST.json')
        fields(request,('schema','role','argv','cwd','executable','runtime_kind','source_root',
                        'output_root','source_manifest_sha256','producer_root'),'producer request')
        I.need(request['schema']=='ndu.q4.cell-local-request.v1' and request['role']=='producer'
               and request['runtime_kind']=='root_local_process' and request['source_root']==str(self.source)
               and request['output_root']==str(self.root) and request['source_manifest_sha256']==self.source_sha
               and request['producer_root'] is None,'Current exact producer request')
        I.need(type(request['cwd']) is str and Path(request['cwd']).is_absolute()
               and type(request['executable']) is str and Path(request['executable']).is_absolute(),
               'Explicit cwd and interpreter')
        b=self.json('INPUT_SNAPSHOTS_BEFORE.json');a=self.json('INPUT_SNAPSHOTS_AFTER.json')
        fields(b,('root_review','fixed_input'),'producer two input roles')
        I.need(I.same(b,a),'Complete typed before/after input joins')
        for role,record in b.items():
            fields(record,('path','pin','token','cap'),'input snapshot '+role)
            pin_value(record['pin'])
            I.need(type(record['cap']) is int and record['cap']==(1<<20 if role=='root_review' else 1<<16),
                   'Exact input role cap')
            _,current=I.read(record['path'],record['cap'])
            I.need(I.same(record,current),'Input role currently identical '+role)
        I.need(b['fixed_input']['path']==str(self.source/'CELL_INPUT.json') and
               I.same(b['fixed_input']['pin'],{'bytes':K.INPUT_BYTES,'sha256':K.INPUT_SHA}),
               'Current full fixed input original')
        review_raw=self.fetch('ROOT_REVIEW.original.json')
        I.need(I.same(K.pin(review_raw),b['root_review']['pin']),'Archived root review full bytes')
        review=K.strict_json(review_raw,1<<20)
        I.need(I.same(review,{'schema':'ndu.q4.cell-root-review.v1','approved':True,'role':'producer',
            'source_manifest_sha256':self.source_sha,'input_sha256':K.INPUT_SHA,
            'output_root':str(self.root),'producer_admission_sha256':None,'actual':None}),
            'Producer root review exact original')
        expected_argv=[str(self.source/'RUN_CELLS.py'),'--out',str(self.root),
            '--source-sha',self.source_sha,'--review',b['root_review']['path'],
            '--review-sha',b['root_review']['pin']['sha256']]
        I.need(I.same(request['argv'],expected_argv),'Exact producer entry and ordered argv')

    def after(self):
        # Closing I/O is allowed under the existing hard-close clock; no math.
        for role,record in self.external_records.items():
            _,current=I.read(record['path'],record['cap'])
            I.need(I.same(current,record),'External original unchanged '+role)
        current=self.scan(check_work=False)
        I.need(I.same(current,self.snapshot),'All producer originals unchanged after independent reading')
        return current
