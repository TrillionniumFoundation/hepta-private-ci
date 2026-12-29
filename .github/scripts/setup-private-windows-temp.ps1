# Provision this job's temporary parent with its private DACL at creation.
# Existing Dev Drive directories and their owner/ACL are never modified.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$BuildRoot
)

$ErrorActionPreference = 'Stop'
if ($BuildRoot -notmatch '^[A-Za-z]:$') {
    throw 'Expected the drive-letter CI_BUILD_ROOT produced by setup-dev-drive.ps1.'
}
if ([string]::IsNullOrEmpty($env:GITHUB_ENV)) {
    throw 'GITHUB_ENV is required before publishing a private temporary parent.'
}

Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;

public static class CodexWindowsPrivateTempDirectoryV1
{
    [StructLayout(LayoutKind.Sequential)]
    private struct SecurityAttributes
    {
        public uint Length;
        public IntPtr SecurityDescriptor;
        public int InheritHandle;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CreateDirectoryW(string path, ref SecurityAttributes attributes);

    public static void CreateExclusive(string path, byte[] descriptor)
    {
        if (descriptor == null || descriptor.Length == 0)
            throw new ArgumentException("A complete private security descriptor is required.");
        GCHandle pinned = GCHandle.Alloc(descriptor, GCHandleType.Pinned);
        try
        {
            var attributes = new SecurityAttributes
            {
                Length = checked((uint)Marshal.SizeOf<SecurityAttributes>()),
                SecurityDescriptor = pinned.AddrOfPinnedObject(),
                InheritHandle = 0
            };
            // Unlike Directory.CreateDirectory, an existing path is an error.
            if (!CreateDirectoryW(path, ref attributes))
                throw new Win32Exception(Marshal.GetLastWin32Error());
        }
        finally
        {
            pinned.Free();
        }
    }
}
'@

$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
try {
    if ($identity.ImpersonationLevel -ne [System.Security.Principal.TokenImpersonationLevel]::None) {
        throw 'Private CI temporary preparation requires the process identity without impersonation.'
    }
    $sid = $identity.User
    if ($null -eq $sid) { throw 'The current token has no user SID.' }
    $security = [System.Security.AccessControl.DirectorySecurity]::new()
    $security.SetOwner($sid)
    $security.SetAccessRuleProtection($true, $false)
    $inheritance = [System.Security.AccessControl.InheritanceFlags]::ContainerInherit -bor `
        [System.Security.AccessControl.InheritanceFlags]::ObjectInherit
    $rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
        $sid,
        [System.Security.AccessControl.FileSystemRights]::FullControl,
        $inheritance,
        [System.Security.AccessControl.PropagationFlags]::None,
        [System.Security.AccessControl.AccessControlType]::Allow
    )
    $security.AddAccessRule($rule)

    # Keep this leaf short for the original Windows argv/path constraints.
    # Exclusive creation, not name unpredictability, establishes freshness.
    $leaf = 't' + [Guid]::NewGuid().ToString('N').Substring(0, 8)
    $privateTempPath = [System.IO.Path]::Combine($BuildRoot + '\', $leaf)
    [CodexWindowsPrivateTempDirectoryV1]::CreateExclusive(
        $privateTempPath, $security.GetSecurityDescriptorBinaryForm()
    )

    $directory = [System.IO.DirectoryInfo]::new($privateTempPath)
    if (($directory.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'The new private temporary parent became a reparse point.'
    }
    $sections = [System.Security.AccessControl.AccessControlSections]::Owner -bor `
        [System.Security.AccessControl.AccessControlSections]::Access
    $actual = [System.IO.FileSystemAclExtensions]::GetAccessControl($directory, $sections)
    $raw = [System.Security.AccessControl.RawSecurityDescriptor]::new(
        $actual.GetSecurityDescriptorBinaryForm(), 0
    )
    if ($raw.Owner -ne $sid -or -not $actual.AreAccessRulesProtected -or
        $null -eq $raw.DiscretionaryAcl -or $raw.DiscretionaryAcl.Count -ne 1) {
        throw 'The new temporary parent does not have the required private owner/DACL.'
    }
    $ace = $raw.DiscretionaryAcl[0]
    $expectedFlags = [System.Security.AccessControl.AceFlags]::ContainerInherit -bor `
        [System.Security.AccessControl.AceFlags]::ObjectInherit
    if ($ace -isnot [System.Security.AccessControl.CommonAce] -or
        $ace.AceType -ne [System.Security.AccessControl.AceType]::AccessAllowed -or
        $ace.SecurityIdentifier -ne $sid -or $ace.AceFlags -ne $expectedFlags -or
        $ace.AccessMask -ne [int][System.Security.AccessControl.FileSystemRights]::FullControl) {
        throw 'The new temporary parent has an unexpected access-control entry.'
    }

    # Publish only after creation and exact owner/ACE readback. The original
    # Rust owner, DACL, identity, sharing and durability checks remain enabled.
    @("TEMP=$privateTempPath", "TMP=$privateTempPath") |
        Out-File -FilePath $env:GITHUB_ENV -Encoding utf8 -Append
    [ordered]@{
        kind = 'private Windows CI temporary-parent preparation'
        path = $privateTempPath
        token_user = $sid.Value
        owner = $raw.Owner.Value
        protected_dacl = $actual.AreAccessRulesProtected
        ace_count = $raw.DiscretionaryAcl.Count
        ace_flags = [int]$ace.AceFlags
        ace_mask = $ace.AccessMask
        existing_acl_modified = $false
        product_qualification_claimed = $false
    } | ConvertTo-Json -Compress | Write-Output
} finally {
    $identity.Dispose()
}
