import os,sys,json,pathlib,platform,shutil,subprocess,stat,hashlib,re,time
start=time.monotonic();home=pathlib.Path.home();out={'schema':'hepta.runtime-readonly-inventory.v1','host_label':'x230','platform':platform.platform(),'python':sys.version.split()[0],'uid':os.getuid(),'executable_candidates':[],'processes':[],'services':[],'unix_sockets':[],'tcp_listeners':[],'config_presence':[],'errors':[],'scope':'Hepta/Codex/HIA runtime metadata only; environment and full process argv are not collected in output'}
def metadata(p):
 p=pathlib.Path(p);r={'path':str(p),'exists':p.exists()}
 try:
  s=p.stat();r.update(resolved=str(p.resolve()),bytes=s.st_size,mode=oct(stat.S_IMODE(s.st_mode)),uid=s.st_uid,file=stat.S_ISREG(s.st_mode),socket=stat.S_ISSOCK(s.st_mode))
  if stat.S_ISREG(s.st_mode) and s.st_size<=32*1024*1024:
   with p.open('rb') as f:r['sha256']=hashlib.file_digest(f,'sha256').hexdigest()
 except OSError as e:r['read_error']=type(e).__name__
 return r
candidates=[]
for name in ['hepta','codex','hia','hepta-agentd','hepta-infer-worker','hepta-supervisor']:
 found=shutil.which(name)
 if found:candidates.append((name,found,'process PATH lookup'))
 for d in [home/'.local/bin',home/'.cargo/bin',pathlib.Path('/usr/local/bin'),pathlib.Path('/usr/bin'),pathlib.Path('/opt/hepta/bin')]:
  p=d/name
  if p.exists():candidates.append((name,str(p),'named standard executable location'))
seen=set()
for name,path,origin in candidates:
 if path in seen:continue
 seen.add(path);r=metadata(path);r.update(name=name,discovery=origin);out['executable_candidates'].append(r)
inodes={};cwd_roots=set();pid_limit=0
for p in pathlib.Path('/proc').iterdir():
 if not p.name.isdigit():continue
 pid_limit+=1
 if pid_limit>4096:out['errors'].append('PID enumeration bounded at 4096');break
 try:
  comm=(p/'comm').read_text().strip()
  match=bool(re.search(r'hepta|codex|hia|app-server',comm,re.I))
  argv=[];script_path=None
  if match or comm.startswith(('python','node')):
   argv=(p/'cmdline').read_bytes()[:4096].split(bytes([0]))
   for v in argv[:3]:
    text=v.decode('utf-8','replace')
    if text.startswith('/') and re.search(r'(?:^|[/_-])(hepta|codex|hia)(?:[/_.-]|$)',text,re.I):script_path=text;match=True
   if len(argv)>=3 and argv[1]==b'-m' and re.fullmatch(rb'(?:hepta|hia|codex)(?:[._][A-Za-z0-9_]+)*',argv[2]):match=True
  if not match:continue
  record={'pid':int(p.name),'comm':comm,'argv_count':len([v for v in argv if v]),'flag_names':sorted({v.decode('ascii','ignore').split('=',1)[0] for v in argv if v.startswith(b'--') and re.fullmatch(rb'--[a-z][a-z0-9-]*(?:=.*)?',v)})}
  for field in ['exe','cwd']:
   try:record[field]=os.readlink(p/field)
   except OSError:record[field+'_unavailable']=True
  if script_path:record['entry_script_path']=script_path
  if record.get('cwd'):cwd_roots.add(record['cwd'])
  record['recognized_subcommands']=[v.decode() for v in argv[1:5] if v in {b'app-server',b'agentd',b'supervisor',b'serve',b'hia',b'worker',b'run'}]
  record['uid']=p.stat().st_uid
  try:
   for fd in (p/'fd').iterdir():
    try:
     target=os.readlink(fd)
     m=re.fullmatch(r'socket:\[([0-9]+)\]',target)
     if m:inodes.setdefault(m.group(1),[]).append(record['pid'])
    except OSError:pass
  except OSError:pass
  out['processes'].append(record)
  if len(out['processes'])>=48:out['errors'].append('matching processes bounded at 48');break
 except (OSError,ValueError):continue
try:
 for line in pathlib.Path('/proc/net/unix').read_text().splitlines()[1:]:
  pieces=line.split(maxsplit=7)
  if len(pieces)<7:continue
  inode=pieces[6];path=pieces[7] if len(pieces)>7 else None
  if inode in inodes or path and re.search(r'hepta|codex|hia',path,re.I):
   out['unix_sockets'].append({'inode':inode,'path':path,'state':pieces[5],'type':pieces[4],'observed_pids':inodes.get(inode,[])})
except OSError:out['errors'].append('Unix socket metadata unavailable')
for family in ['tcp','tcp6']:
 try:
  for line in (pathlib.Path('/proc/net')/family).read_text().splitlines()[1:]:
   columns=line.split()
   if len(columns)>9 and columns[3]=='0A' and columns[9] in inodes:
    address,port=columns[1].split(':');out['tcp_listeners'].append({'family':family,'port':int(port,16),'loopback':address in {'0100007F','00000000000000000000000001000000'},'wildcard':set(address)=={'0'},'pids':inodes[columns[9]]})
 except OSError:pass
for scope in ['system','user']:
 cmd=['systemctl']+(['--user'] if scope=='user' else [])+['list-units','--all','--type=service','--no-legend','--no-pager','--plain']
 try:
  r=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=5,check=False)
  for line in r.stdout.splitlines():
   cols=line.split()
   if cols and re.search(r'hepta|codex|hia',cols[0],re.I):out['services'].append({'scope':scope,'unit':cols[0],'load':cols[1] if len(cols)>1 else None,'active':cols[2] if len(cols)>2 else None,'substate':cols[3] if len(cols)>3 else None})
  if r.returncode:out['errors'].append(scope+' systemd listing unavailable')
 except (OSError,subprocess.TimeoutExpired):out['errors'].append(scope+' systemd listing timed out/unavailable')
for root in sorted(cwd_roots):
 for name in ['config.toml','hepta.toml','Cargo.toml','pyproject.toml','package.json']:
  p=pathlib.Path(root)/name
  if p.is_file():out['config_presence'].append(metadata(p))
for p in [home/'.codex/config.toml',home/'.config/hepta/config.toml',home/'.config/hepta/config.json',home/'.hepta/config.toml']:
 if p.is_file():out['config_presence'].append(metadata(p))
out['wall_seconds']=time.monotonic()-start
print(json.dumps(out,indent=2),flush=True)
