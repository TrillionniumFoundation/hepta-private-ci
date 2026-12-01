"""A create-once private Dataset transaction, with read-only reconciliation."""
from __future__ import annotations
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
from kaggle_transport import AdapterError, RemoteError, atomic_json, remember_secret, scrub

PROFILES = {
    'renewal-whole-input-128m-256m-v1': {'max_file_bytes':128<<20,'max_total_bytes':256<<20},
    'laya-whole-input-1g-2g-v1': {'max_file_bytes':1<<30,'max_total_bytes':2<<30},
}
MAX_FILES = 8
READBACK_JOURNAL_RESERVE = 192 << 20
MAX_RECORD = 1 << 20
MAX_SAVED_REQUEST = 2 << 20
MAX_RPC_REQUEST = 64 << 10
MAX_RESPONSE_PREFIX = (4 << 20) + 1
MAX_STATE = 1 << 20
MAX_EVENT = 16 << 10
MAX_EVENTS = 256
MAX_TOKEN = 4096
MAX_URL = 16384
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z')
KEY = re.compile(r'[a-z0-9][a-z0-9_-]{0,159}\Z')

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def sync_directory(path):
    dfd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(dfd)
    finally:os.close(dfd)

def create_bytes(path, raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    sync_directory(Path(path).parent)

def read_input(path, size, sha):
    p=Path(path)
    if not p.is_absolute() or p.resolve(strict=True)!=p:
        raise AdapterError('INPUT_PATH','Input must be an absolute regular file without symlink components.')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_uid!=os.getuid() or before.st_nlink!=1 or before.st_size!=size:
            raise AdapterError('INPUT_IDENTITY','Input owner/type/link count/size failed.')
        h=hashlib.sha256();count=0
        with os.fdopen(fd,'rb',closefd=False) as f:
            while True:
                part=f.read(1<<20)
                if not part:break
                h.update(part);count+=len(part)
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise AdapterError('INPUT_CHANGED','Input changed during admission.')
        if count!=size or h.hexdigest()!=sha:
            raise AdapterError('INPUT_IDENTITY','Input whole SHA differs.')
    finally:os.close(fd)

def validate_manifest(raw):
    if len(raw)>MAX_RECORD:raise AdapterError('MANIFEST_LIMIT','Input manifest exceeds its byte limit.')
    m=json.loads(raw)
    if set(m)!={'schema','resource_profile','title','license_name','description','files'} or m['schema']!='hepta-private-dataset-input-v1':
        raise AdapterError('MANIFEST_SCHEMA','Exact private input manifest schema is required.')
    if m['resource_profile'] not in PROFILES:
        raise AdapterError('RESOURCE_PROFILE','A fixed named whole-input resource profile is required.')
    profile=PROFILES[m['resource_profile']]
    if not isinstance(m['title'],str) or not 6<=len(m['title'])<=50:
        raise AdapterError('TITLE','Dataset title must be 6..50 characters.')
    if not isinstance(m['license_name'],str) or not 1<=len(m['license_name'])<=80:
        raise AdapterError('LICENSE','An explicit applicable aggregate license identifier is required.')
    if not isinstance(m['description'],str) or not 1<=len(m['description'])<=16000:
        raise AdapterError('DESCRIPTION','A bounded component-license description is required.')
    if not isinstance(m['files'],list) or not 1<=len(m['files'])<=MAX_FILES:
        raise AdapterError('FILE_COUNT','Input requires one to eight complete files.')
    names=set();total=0
    for f in m['files']:
        if not isinstance(f,dict) or set(f)!={'name','logical_name','path','bytes','sha256'}:
            raise AdapterError('FILE_SCHEMA','Exact whole-file input fields are required.')
        if not isinstance(f['name'],str) or not NAME.fullmatch(f['name']) or f['name'] in names:
            raise AdapterError('FILE_NAME','Unique flat input filenames are required.')
        if not isinstance(f['logical_name'],str) or not NAME.fullmatch(f['logical_name']):
            raise AdapterError('LOGICAL_NAME','Each file retains its bounded original logical name.')
        if type(f['bytes']) is not int or not 1<=f['bytes']<=profile['max_file_bytes'] or not isinstance(f['sha256'],str) or not re.fullmatch('[0-9a-f]{64}',f['sha256']):
            raise AdapterError('FILE_PIN','Complete file size and SHA are required.')
        names.add(f['name']);total+=f['bytes']
    if total>profile['max_total_bytes']:raise AdapterError('TOTAL_INPUT_LIMIT','Whole input total exceeds its fixed named profile.')
    for f in m['files']:read_input(f['path'],f['bytes'],f['sha256'])
    return m

class DatasetManager:
    def __init__(self, transport, state_dir, *, source_sha256):
        self.transport=transport;self.root=Path(state_dir);self.source_sha256=source_sha256
        try:self.root.mkdir(mode=0o700,exist_ok=False)
        except FileExistsError:pass
        st=self.root.lstat()
        if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
            raise AdapterError('PRIVATE_STATE','Dataset state must be a private owned directory.')
        # A prior parent-fsync failure can leave an existing but unacknowledged entry.
        # Re-establish durability on every admission before a provider operation.
        sync_directory(self.root.parent)
        self.r=None;self.path=None

    @contextlib.contextmanager
    def locked(self):
        fd=os.open(self.root/'.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise AdapterError('DATASET_BUSY','Another operation owns this account Dataset journal.') from None
            yield
        finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)

    def _save(self):
        raw=(json.dumps(self.r,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        if len(raw)>MAX_STATE:raise AdapterError('STATE_LIMIT','Private transaction state exceeds its fixed byte cap.')
        atomic_json(self.path/'STATE.json',self.r)

    def _stage(self,name,fields=None):
        row=dict(stage=name,unix_time=time.time(),**(fields or {}))
        if len(self.r['events'])>=MAX_EVENTS or len(canonical(row))>MAX_EVENT:
            raise AdapterError('EVENT_LIMIT','Private transaction event bound reached.')
        self.r['events'].append(row)
        self.r['status']=name;self._save()

    def _rpc(self,label,action,values,mutation=False):
        count=sum(e['stage'].startswith('VERIFY_') and e['stage'].endswith('_DISPATCHED') for e in self.r['events'])
        if label.startswith('VERIFY_') and count>=32:
            raise AdapterError('OBSERVATION_LIMIT','At most 32 original read-only Dataset RPCs are allowed.')
        request=canonical(values)+b'\n'
        if len(request)>MAX_RPC_REQUEST:raise AdapterError('RPC_REQUEST_LIMIT','Complete RPC request exceeds 64 KiB.')
        create_bytes(self.path/(label+'.request.json'),request)
        self._stage(label+'_DISPATCHED',{'mutation':mutation})
        started=time.monotonic();cpu=time.process_time();response_written=False
        self.transport.last_response_bytes=None;self.transport.last_response_complete=None
        try:
            result=self.transport.call(action,values,mutation=mutation)
            raw=getattr(self.transport,'last_response_bytes',None)
            if not isinstance(raw,bytes):
                raise AdapterError('RAW_RESPONSE_REQUIRED','An original complete provider JSON response is required.')
            if len(raw)>MAX_RESPONSE_PREFIX:raise AdapterError('RAW_RESPONSE_LIMIT','Original provider response exceeds the bounded prefix cap.')
            create_bytes(self.path/(label+'.response.json'),raw);response_written=True
            if json.loads(raw)!=result:raise AdapterError('RAW_RESPONSE_MISMATCH','Provider object differs from its retained original JSON.')
            self._stage(label+'_ACK',{'response_bytes':len(raw),'response_sha256':digest(raw),
                'local_cpu_prefix_seconds':time.process_time()-cpu,'wall_prefix_seconds':time.monotonic()-started})
            return result
        except Exception as exc:
            error=exc.as_dict() if isinstance(exc,AdapterError) else {'code':'LOCAL_EXCEPTION','type':type(exc).__name__}
            observed={'observed':False,'complete':None}
            raw=getattr(self.transport,'last_response_bytes',None)
            if isinstance(raw,bytes):
                prefix=raw[:MAX_RESPONSE_PREFIX]
                if not response_written:create_bytes(self.path/(label+'.error_response.bin'),prefix)
                observed=dict(observed=True,bytes=len(prefix),sha256=digest(prefix),
                    complete=getattr(self.transport,'last_response_complete',None) if len(raw)<=MAX_RESPONSE_PREFIX else False,
                    path=label+('.response.json' if response_written else '.error_response.bin'))
            self._stage(label+'_UNKNOWN',{'error':error,'response':observed,'local_cpu_prefix_seconds':time.process_time()-cpu,
                                         'wall_prefix_seconds':time.monotonic()-started})
            raise

    def _public(self):
        return scrub(dict(schema='hepta-private-dataset-transaction-v1',request_id=self.r['request_id'],
            status=self.r['status'],ref=self.r['ref'],source_sha256=self.source_sha256,
            manifest_sha256=self.r['manifest_sha256'],account=self.r['account'],
            private_required=True,automatic_write_replay=False,version=self.r.get('version'),
            whole_inputs_verified=self.r.get('whole_inputs_verified',False),events=self.r['events'],
            create_attempted=self.r.get('create_attempted',False),
            verified_files=self.r.get('verified_files',[]),
            resource_profile=self.r.get('resource_profile'),
            dataset_source=self.r['ref']+'/1' if self.r.get('whole_inputs_verified') and self.r['status']=='PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED' else None))

    def _load(self,key):
        if not KEY.fullmatch(key):raise AdapterError('REQUEST_ID','Invalid Dataset request identity.')
        self.path=self.root/key
        with (self.path/'REQUEST.json').open('rb') as f:raw=f.read(MAX_SAVED_REQUEST+1)
        if len(raw)>MAX_SAVED_REQUEST:raise AdapterError('REQUEST_LIMIT','Saved Dataset request exceeds its bound.')
        with (self.path/'STATE.json').open('rb') as f:state_raw=f.read(MAX_STATE+1)
        if len(state_raw)>MAX_STATE:raise AdapterError('STATE_LIMIT','Saved Dataset state exceeds its bound.')
        request=json.loads(raw);self.r=json.loads(state_raw)
        if self.r['request_sha256']!=digest(raw) or request['source_sha256']!=self.source_sha256:
            raise AdapterError('SOURCE_IDENTITY','Original Dataset source/request identity differs.')
        account=self.transport.account()
        if account['username']!=request['account']['username']:
            raise AdapterError('AUTH_ACCOUNT_MISMATCH','Original Dataset belongs to a different configured account.')
        return request

    def create(self,key,manifest_raw):
        if not KEY.fullmatch(key):raise AdapterError('REQUEST_ID','Invalid Dataset request identity.')
        m=validate_manifest(manifest_raw)
        account=self.transport.account();owner=account['username']
        intent={'request_id':key,'account':account,'manifest':m,'manifest_sha256':digest(manifest_raw),
                'source_sha256':self.source_sha256}
        # Account identity is stable; ephemeral introspection expiry is not in the slug.
        slug='hepta-input-'+digest(canonical([owner.casefold(),key,digest(manifest_raw),self.source_sha256]))[:32]
        self.path=self.root/key
        if self.path.exists():
            previous=self._load(key)
            if previous['manifest_sha256']!=digest(manifest_raw):
                raise AdapterError('REQUEST_CONFLICT','Dataset key is already bound to different complete input bytes.')
            return self._public()
        free=os.statvfs(self.root)
        required=sum(f['bytes'] for f in m['files'])+READBACK_JOURNAL_RESERVE
        if free.f_bavail*free.f_frsize<required:
            raise AdapterError('READBACK_SPACE','Full private readback plus the bounded journal must fit before any upload.')
        self.path.mkdir(mode=0o700);sync_directory(self.root)
        raw=canonical(intent)+b'\n'
        if len(raw)>MAX_SAVED_REQUEST:raise AdapterError('REQUEST_LIMIT','Complete Dataset request exceeds 2 MiB.')
        create_bytes(self.path/'REQUEST.json',raw)
        create_bytes(self.path/'INPUT_MANIFEST.original.json',manifest_raw)
        self.r=dict(schema='hepta-private-dataset-journal-v1',request_id=key,account=account,
            request_sha256=digest(raw),manifest_sha256=digest(manifest_raw),source_sha256=self.source_sha256,
            ref=owner+'/'+slug,slug=slug,status='CLAIMED',events=[],create_attempted=False,
            resource_profile=m['resource_profile'],readback_space_reserved_bytes=required)
        self._save()
        try:
            try:
                self._rpc('ABSENCE','dataset_get',dict(owner_slug=owner,dataset_slug=slug))
            except RemoteError as exc:
                if exc.code!='HTTP_ERROR' or exc.status!=404:raise
                self._stage('EXACT_404_ABSENT')
            else:
                self._stage('COLLISION_NO_UPLOAD');return self._public()
            tokens=[]
            for i,f in enumerate(m['files']):
                label='BLOB_%02d'%i
                response=self._rpc(label,'blob_start',dict(type='DATASET',name=f['name'],
                    content_type='application/octet-stream',content_length=f['bytes']),True)
                token=response.get('token');url=response.get('createUrl')
                if not isinstance(token,str) or not 1<=len(token.encode())<=MAX_TOKEN or not isinstance(url,str) or not 1<=len(url.encode())<=MAX_URL:
                    raise AdapterError('BLOB_RESPONSE','Original upload token and URL are required.')
                remember_secret(token);remember_secret(url)
                self._stage(label+'_PUT_DISPATCHED',{'bytes':f['bytes'],'sha256':f['sha256']})
                ack=self.transport.put_blob(url,f['path'],expected_size=f['bytes'],expected_sha256=f['sha256'])
                create_bytes(self.path/(label+'.put.json'),canonical(ack)+b'\n')
                self._stage(label+'_PUT_ACK',ack);tokens.append({'token':token})
            self.r['create_attempted']=True;self._save()
            response=self._rpc('CREATE','dataset_create',dict(owner_slug=owner,slug=slug,title=m['title'],
                license_name=m['license_name'],is_private=True,files=tokens,description=m['description']),True)
            if response.get('error') or response.get('ref')!=self.r['ref']:
                raise AdapterError('CREATE_ACK','Create result does not acknowledge the exact requested private ref.')
            self._stage('CREATE_ACK_PENDING_READBACK')
            return self._public()
        except Exception as exc:
            error=exc.as_dict() if isinstance(exc,AdapterError) else {'code':'LOCAL_EXCEPTION','type':type(exc).__name__}
            self._stage('UNKNOWN_NO_WRITE_REPLAY',{'error':error})
            return self._public()

    def observe(self,key):
        request=self._load(key)
        if not self.r.get('create_attempted'):
            return self._public()
        self.r['whole_inputs_verified']=False;self._save()
        m=request['manifest'];owner=request['account']['username'];slug=self.r['slug']
        ordinal=sum(e['stage'].startswith('VERIFY_') and e['stage'].endswith('_DISPATCHED') for e in self.r['events'])
        if ordinal>=32:raise AdapterError('OBSERVATION_LIMIT','Dataset read-only observation budget reached.')
        prefix='VERIFY_%02d'%ordinal
        try:
            meta=self._rpc(prefix,'dataset_get',dict(owner_slug=owner,dataset_slug=slug))
            if type(meta.get('id')) is not int or meta['id']<=0 or meta.get('ref')!=self.r['ref'] or meta.get('ownerRef')!=owner or meta.get('isPrivate') is not True or type(meta.get('currentVersionNumber')) is not int or meta['currentVersionNumber']!=1:
                raise AdapterError('DATASET_IDENTITY','Provider must affirm exact owner/ref/id/private/version 1.')
            self.r['dataset_id']=meta['id'];self.r['version']=1;self._save()
            listed=self._rpc(prefix+'_FILES','dataset_list',dict(owner_slug=owner,dataset_slug=slug,dataset_version_number=1,page_size=100,page_token=''))
            if listed.get('errorMessage') or listed.get('nextPageToken') not in (None,''):
                raise AdapterError('FILE_LIST_INCOMPLETE','This at-most-eight-file input must have one complete versioned file page.')
            rows=listed.get('datasetFiles')
            if not isinstance(rows,list):raise AdapterError('FILE_LIST_SCHEMA','Original versioned file list is required.')
            names=[x.get('name') for x in rows if isinstance(x,dict)]
            expected={x['name']:x for x in m['files']}
            if len(names)!=len(rows) or len(names)!=len(set(names)) or set(names)!=set(expected):
                raise AdapterError('FILE_LIST_COVERAGE','Versioned file list must cover every complete original input exactly.')
            saved=self.path/'download';saved.mkdir(mode=0o700,exist_ok=True);checked=[]
            for i,f in enumerate(m['files']):
                target=saved/f['name']
                if target.exists():
                    read_input(target,f['bytes'],f['sha256'])
                    checked.append(dict(name=f['name'],bytes=f['bytes'],sha256=f['sha256'],existing_verified=True));continue
                response=self._rpc(prefix+'_DOWNLOAD_%02d'%i,'dataset_download',dict(owner_slug=owner,dataset_slug=slug,
                    file_name=f['name'],dataset_version_number=1,raw=True))
                u=response.get('request',{}).get('url')
                if not isinstance(u,str) or not 1<=len(u.encode())<=MAX_URL:raise AdapterError('DOWNLOAD_URL','Provider did not give a bounded versioned raw download.')
                remember_secret(u)
                got=self.transport.download(u,target,expected_size=f['bytes'],max_bytes=f['bytes'],require_content_length=True)
                if got['sha256']!=f['sha256']:raise AdapterError('DOWNLOAD_SHA','Provider raw file differs from its original whole input.')
                checked.append(dict(name=f['name'],**got))
                create_bytes(self.path/(prefix+'_DOWNLOAD_%02d.complete.json'%i),canonical(checked[-1])+b'\n')
            sync_directory(saved);sync_directory(self.path)
            self.r['whole_inputs_verified']=True;self.r['verified_files']=checked
            self._stage('PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED')
            return self._public()
        except Exception as exc:
            error=exc.as_dict() if isinstance(exc,AdapterError) else {'code':'LOCAL_EXCEPTION','type':type(exc).__name__}
            self._stage('READBACK_UNKNOWN_OR_REJECTED',{'error':error})
            return self._public()
