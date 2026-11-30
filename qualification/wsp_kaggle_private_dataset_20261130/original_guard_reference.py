import datetime as dt,fcntl,json,os
def isolated_oauth_load(self):
 """Use only the host-selected file, never ambient env/legacy/token fallback."""
 import kaggle_transport as t
 if self._loaded:return
 # Retry safely after a rejected/failed load within this short-lived process.
 if not self.oauth_path.exists():raise t.AdapterError('AUTH_REQUIRED','Authorize this explicit Kaggle account first.')
 fd=os.open(self.oauth_path.parent/'.hepta-credentials.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
 try:
  try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise t.AdapterError('AUTH_REFRESH_BUSY','This account is refreshing its credential.') from None
  try:data=json.loads(t.private_read(self.oauth_path))
  except (json.JSONDecodeError,UnicodeError):raise t.AdapterError('INVALID_OAUTH_CREDENTIAL','Account OAuth file is invalid.') from None
  if not isinstance(data,dict):raise t.AdapterError('INVALID_OAUTH_CREDENTIAL','Account OAuth file must be an object.')
  if data.get('username')!=self.expected_username:raise t.AdapterError('AUTH_ACCOUNT_MISMATCH','Stored credential account differs from the selected account.')
  refresh,access=data.get('refresh_token'),data.get('access_token')
  if not isinstance(refresh,str) or not refresh:raise t.AdapterError('INVALID_OAUTH_CREDENTIAL','Selected account requires an OAuth refresh credential.')
  t.remember_secret(refresh);t.remember_secret(access)
  try:
   expires=dt.datetime.fromisoformat(data.get('access_token_expiration','').replace('Z','+00:00'))
   if expires.tzinfo is None:expires=expires.replace(tzinfo=dt.timezone.utc)
  except (ValueError,TypeError):expires=dt.datetime.min.replace(tzinfo=dt.timezone.utc)
  if not access or expires<=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=5):
   result=self._request('refresh',{'refresh_token':refresh,'api_version':'API_VERSION_V1','expiration_duration':43200},mutation=True)
   access,seconds=result.get('token'),result.get('expiresIn')
   if isinstance(seconds,str) and seconds.isdigit():seconds=int(seconds)
   if not isinstance(access,str) or not access or type(seconds) not in (int,float) or seconds<=0:raise t.AdapterError('INVALID_REFRESH_RESPONSE','No usable account refresh response.')
   t.remember_secret(access);data['access_token']=access
   data['access_token_expiration']=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=seconds)).isoformat()
   t.atomic_json(self.oauth_path,data)
  if not isinstance(access,str) or any(c.isspace() for c in access):raise t.AdapterError('INVALID_CREDENTIAL','Selected account access credential is invalid.')
  self.token,self.credential_method=access,'oauth';t.remember_secret(access);self._loaded=True
 finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)

def invocation(alias,mode,args,config):
 entry=config['accounts'][alias]
 forbidden={'--credentials-file','--expected-username','--state-dir'}
 if any(a.split('=',1)[0] in forbidden for a in args):raise ValueError('ACCOUNT_IDENTITY_OVERRIDE_DENIED')
 statekey={'batch':'batch_state_dir','session':'session_state_dir','interactive':'interactive_state_dir'}[mode]
 argv=['--state-dir',entry[statekey]]
 if mode!='interactive':argv+=['--credentials-file',entry['credentials_file'],'--expected-username',entry['username']]
 return entry,[*argv,*args]
