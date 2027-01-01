"""Pure command construction for existing Java/ApkSignerTool verification.
No key, signing, command or phone operation is performed by this module.
"""
import re

JAVA_PIN=(16320,'c561f8faf179d99738edff775993c5363f9d5166778831fef7d362c7936dd70f')
APKSIGNER_PIN=(1034092,'eefdd6aed9db9fb849e4c98a50d8741e19d1b674ba6547220bcb9c3ed152123a')
CERTIFICATE='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'

def need(ok,message):
    if not ok:raise ValueError('HTP027_SIGNATURE_'+message)

def verify_argv(java,jar,apk):
    need((java.get('bytes'),java.get('sha256'))==JAVA_PIN,'FIXED_ORIGINAL_JAVA')
    need((jar.get('bytes'),jar.get('sha256'))==APKSIGNER_PIN,'FIXED_ORIGINAL_APKSIGNER_JAR')
    need(all(type(row.get('resolved_path')) is str and row['resolved_path']==row.get('path')
        and row['path'].startswith('/') for row in (java,jar,apk)),'CANONICAL_VERIFIED_TOOL_INPUTS')
    return [java['resolved_path'],'-cp',jar['resolved_path'],'com.android.apksigner.ApkSignerTool',
        'verify','--verbose','--print-certs','--min-sdk-version','31',apk['resolved_path']]

def admit_output(stdout,command):
    need(type(stdout) is bytes and 0<len(stdout)<=4*1024*1024,'BOUNDED_VERBOSE_OUTPUT')
    need(type(command.get('returncode')) is int and command['returncode']==0
        and command.get('timed_out') is False,'COMPLETED_VERIFICATION')
    text=stdout.decode('utf-8','strict')
    need(re.search(r'(?m)^Verifies\s*$',text) is not None,'VERIFIES_RESULT')
    need(re.findall(r'Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]+)',text)==[CERTIFICATE],
        'SINGLE_ORIGINAL_CERTIFICATE')
    return True
