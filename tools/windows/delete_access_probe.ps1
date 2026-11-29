param([Parameter(Mandatory = $true)][string]$OutputDirectory)

$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $OutputDirectory) {
    throw 'The observation directory must be new.'
}
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null

# Diagnostic only. Every permission change and destructive operation is confined
# to freshly created fixture trees under OutputDirectory. No product test changes.
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Principal;

public static class DeleteAccessObservation {
    public static object Progress;
    [StructLayout(LayoutKind.Sequential)] struct SidAndAttributes {
        public IntPtr Sid;
        public uint Attributes;
    }
    [StructLayout(LayoutKind.Sequential)] struct Luid {
        public uint Low;
        public int High;
    }
    [StructLayout(LayoutKind.Sequential)] struct Privileges {
        public uint Count;
        public Luid Luid;
        public uint Attributes;
    }
    [StructLayout(LayoutKind.Sequential)] struct GenericMapping {
        public uint Read, Write, Execute, All;
    }
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool CloseHandle(IntPtr value);
    [DllImport("kernel32.dll")] static extern IntPtr LocalFree(IntPtr value);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool CreateRestrictedToken(IntPtr original, uint flags, uint disabledCount, IntPtr disabled, uint privilegeCount, IntPtr privileges, uint sidCount, [In] SidAndAttributes[] sids, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool DuplicateToken(IntPtr token, int level, out IntPtr duplicate);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool ImpersonateLoggedOnUser(IntPtr token);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool RevertToSelf();
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool GetTokenInformation(IntPtr token, int kind, IntPtr output, uint size, out uint needed);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool ConvertStringSidToSid(string value, out IntPtr sid);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool ConvertSidToStringSid(IntPtr sid, out IntPtr value);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool ConvertStringSecurityDescriptorToSecurityDescriptor(string value, uint revision, out IntPtr descriptor, out uint size);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool GetSecurityDescriptorDacl(IntPtr descriptor, out bool present, out IntPtr acl, out bool defaulted);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool SetTokenInformation(IntPtr token, int kind, ref IntPtr value, uint size);
    [DllImport("advapi32.dll", EntryPoint = "SetTokenInformation", SetLastError = true)] static extern bool SetTokenIntegrity(IntPtr token, int kind, ref SidAndAttributes value, uint size);
    [DllImport("advapi32.dll")] static extern uint GetLengthSid(IntPtr sid);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool GetSecurityDescriptorSacl(IntPtr descriptor, out bool present, out IntPtr acl, out bool defaulted);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool ConvertSecurityDescriptorToStringSecurityDescriptor(IntPtr descriptor, uint revision, uint information, out IntPtr text, out uint length);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode)] static extern uint SetNamedSecurityInfo(string path, uint kind, uint information, IntPtr owner, IntPtr group, IntPtr acl, IntPtr sacl);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool LookupPrivilegeValue(string system, string name, out Luid value);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool AdjustTokenPrivileges(IntPtr token, bool disableAll, ref Privileges value, uint size, IntPtr previous, IntPtr needed);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode)] static extern uint GetNamedSecurityInfo(string path, uint kind, uint information, out IntPtr owner, out IntPtr group, out IntPtr acl, out IntPtr sacl, out IntPtr descriptor);
    [DllImport("advapi32.dll")] static extern void MapGenericMask(ref uint mask, ref GenericMapping mapping);
    [DllImport("advapi32.dll", SetLastError = true)] static extern bool AccessCheck(IntPtr descriptor, IntPtr token, uint desired, ref GenericMapping mapping, IntPtr privileges, ref uint size, out uint granted, out bool allowed);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateFile(string path, uint access, uint sharing, IntPtr security, uint disposition, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool WriteFile(IntPtr handle, byte[] bytes, uint length, out uint written, IntPtr overlapped);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool DeleteFile(string path);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool RemoveDirectory(string path);

    static readonly string[] Caps = { "S-1-5-21-101-202-303-404", "S-1-5-21-111-222-333-444" };
    const string OtherCap = "S-1-5-21-121-232-343-454";
    const uint Writable = 0x001301bf; // Original read/write/execute + DELETE; no DELETE_CHILD.
    static readonly uint[] FileMasks = { 0x80000000, 0x40000000, 1, 2, 0x10000, 0x10001, 0x10002 };
    static readonly uint[] DirectoryMasks = { 1, 2, 0x40, 0x10000, 0x10040 };

    static void Require(bool ok, string stage) {
        if (!ok) throw new Win32Exception(Marshal.GetLastWin32Error(), stage);
    }
    static Dictionary<string, object> Result(bool ok, int error) {
        return new Dictionary<string, object> { { "success", ok }, { "win32_error", error } };
    }
    static string SidText(IntPtr sid) {
        IntPtr value;
        Require(ConvertSidToStringSid(sid, out value), "format SID");
        try { return Marshal.PtrToStringUni(value); }
        finally { LocalFree(value); }
    }
    static List<Dictionary<string, object>> TokenSids(IntPtr token, int kind) {
        uint needed;
        GetTokenInformation(token, kind, IntPtr.Zero, 0, out needed);
        if (Marshal.GetLastWin32Error() != 122 || needed < 4 || needed > 65536) throw new Exception("token SID size");
        IntPtr buffer = Marshal.AllocHGlobal((int)needed);
        try {
            Require(GetTokenInformation(token, kind, buffer, needed, out needed), "read token SIDs");
            uint count = (uint)Marshal.ReadInt32(buffer);
            if (count == 0) return new List<Dictionary<string, object>>();
            int offset = (4 + IntPtr.Size - 1) & ~(IntPtr.Size - 1);
            int stride = Marshal.SizeOf(typeof(SidAndAttributes));
            if ((long)offset + (long)count * stride > needed) throw new Exception("token SID bounds");
            var result = new List<Dictionary<string, object>>();
            for (int index = 0; index < count; index++) {
                var entry = (SidAndAttributes)Marshal.PtrToStructure(IntPtr.Add(buffer, offset + index * stride), typeof(SidAndAttributes));
                result.Add(new Dictionary<string, object> { { "sid", SidText(entry.Sid) }, { "attributes", entry.Attributes } });
            }
            return result;
        } finally { Marshal.FreeHGlobal(buffer); }
    }
    static Dictionary<string, object> Integrity(IntPtr token) {
        uint needed;
        GetTokenInformation(token, 25, IntPtr.Zero, 0, out needed);
        if (Marshal.GetLastWin32Error() != 122 || needed < Marshal.SizeOf(typeof(SidAndAttributes)) || needed > 65536) throw new Exception("integrity label size");
        IntPtr buffer = Marshal.AllocHGlobal((int)needed);
        string sid;
        uint attributes;
        try {
            Require(GetTokenInformation(token, 25, buffer, needed, out needed), "read integrity label");
            var label = (SidAndAttributes)Marshal.PtrToStructure(buffer, typeof(SidAndAttributes));
            sid = SidText(label.Sid);
            attributes = label.Attributes;
        } finally { Marshal.FreeHGlobal(buffer); }
        if (!sid.StartsWith("S-1-16-", StringComparison.Ordinal)) throw new Exception("unexpected integrity SID authority");
        buffer = Marshal.AllocHGlobal(4);
        try {
            Require(GetTokenInformation(token, 27, buffer, 4, out needed), "read mandatory policy");
            if (needed != 4) throw new Exception("mandatory policy size");
            return new Dictionary<string, object> { { "sid", sid }, { "rid", UInt32.Parse(sid.Substring(7)) },
                { "attributes", attributes }, { "mandatory_policy", (uint)Marshal.ReadInt32(buffer) } };
        } finally { Marshal.FreeHGlobal(buffer); }
    }
    static void SetLowIntegrity(IntPtr token) {
        IntPtr sid;
        Require(ConvertStringSidToSid("S-1-16-4096", out sid), "allocate low integrity SID");
        try {
            var label = new SidAndAttributes { Sid = sid, Attributes = 0x20 };
            Require(SetTokenIntegrity(token, 25, ref label, (uint)Marshal.SizeOf(typeof(SidAndAttributes)) + GetLengthSid(sid)), "set low integrity on isolated observed token");
        } finally { LocalFree(sid); }
    }
    static string IntegrityLabel(string path) {
        IntPtr owner, group, acl, sacl, descriptor;
        uint error = GetNamedSecurityInfo(path, 1, 0x10, out owner, out group, out acl, out sacl, out descriptor);
        if (error != 0) throw new Win32Exception((int)error, "read fixture integrity label");
        try {
            IntPtr text;
            uint length;
            Require(ConvertSecurityDescriptorToStringSecurityDescriptor(descriptor, 1, 0x10, out text, out length), "format fixture integrity label");
            try { return Marshal.PtrToStringUni(text); }
            finally { LocalFree(text); }
        } finally { LocalFree(descriptor); }
    }
    static void SetLowDirectoryLabel(string path) {
        IntPtr descriptor;
        uint size;
        Require(ConvertStringSecurityDescriptorToSecurityDescriptor("S:(ML;OICI;NW;;;LW)", 1, out descriptor, out size), "fixture low label descriptor");
        try {
            bool present, defaulted;
            IntPtr sacl;
            Require(GetSecurityDescriptorSacl(descriptor, out present, out sacl, out defaulted), "fixture mandatory label SACL");
            if (!present || sacl == IntPtr.Zero) throw new Exception("fixture label missing");
            uint error = SetNamedSecurityInfo(path, 1, 0x10, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, sacl);
            if (error != 0) throw new Win32Exception((int)error, "label isolated fixture directory");
        } finally { LocalFree(descriptor); }
    }
    static void OriginalDefaultDaclAndTraverse(IntPtr token, string logon) {
        string sddl = "D:(A;;GA;;;" + logon + ")(A;;GA;;;WD)";
        foreach (string cap in Caps) sddl += "(A;;GA;;;" + cap + ")";
        IntPtr descriptor;
        uint size;
        Require(ConvertStringSecurityDescriptorToSecurityDescriptor(sddl, 1, out descriptor, out size), "default DACL descriptor");
        try {
            bool present, defaulted;
            IntPtr acl;
            Require(GetSecurityDescriptorDacl(descriptor, out present, out acl, out defaulted), "default DACL");
            if (!present || acl == IntPtr.Zero) throw new Exception("default DACL missing");
            Require(SetTokenInformation(token, 6, ref acl, (uint)IntPtr.Size), "set original default DACL");
        } finally { LocalFree(descriptor); }
        Privileges privileges = new Privileges { Count = 1, Attributes = 2 };
        Require(LookupPrivilegeValue(null, "SeChangeNotifyPrivilege", out privileges.Luid), "lookup traverse privilege");
        Require(AdjustTokenPrivileges(token, false, ref privileges, 0, IntPtr.Zero, IntPtr.Zero), "enable original traverse privilege");
        if (Marshal.GetLastWin32Error() != 0) throw new Win32Exception(Marshal.GetLastWin32Error(), "traverse privilege not assigned");
    }
    static void Grant(string path, string sid, uint mask) {
        DirectorySecurity security = Directory.GetAccessControl(path);
        security.AddAccessRule(new FileSystemAccessRule(new SecurityIdentifier(sid), (FileSystemRights)mask,
            InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit, PropagationFlags.None, AccessControlType.Allow));
        Directory.SetAccessControl(path, security);
    }
    static void SetProtectedParent(string path, string logon, bool deleteChild) {
        // A paired causal observation on a new fixture only: normalize inherited
        // grants so the sole difference is FILE_DELETE_CHILD on ordinary ACEs.
        var security = new DirectorySecurity();
        security.SetAccessRuleProtection(true, false);
        uint mask = deleteChild ? 0x001f01ffu : 0x001f01bfu;
        foreach (string sid in new[] { logon, "S-1-1-0" }) {
            security.AddAccessRule(new FileSystemAccessRule(new SecurityIdentifier(sid), (FileSystemRights)mask,
                InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit, PropagationFlags.None, AccessControlType.Allow));
        }
        Directory.SetAccessControl(path, security);
    }
    static Dictionary<string, object> Check(string path, IntPtr token, uint mask) {
        IntPtr owner, group, acl, sacl, descriptor;
        uint error = GetNamedSecurityInfo(path, 1, 7, out owner, out group, out acl, out sacl, out descriptor);
        if (error != 0) throw new Win32Exception((int)error, "read fixture descriptor");
        IntPtr duplicate = IntPtr.Zero, privileges = IntPtr.Zero;
        try {
            Require(DuplicateToken(token, 2, out duplicate), "duplicate access-check token");
            GenericMapping mapping = new GenericMapping { Read = 0x120089, Write = 0x120116, Execute = 0x1200a0, All = 0x1f01ff };
            MapGenericMask(ref mask, ref mapping);
            uint size = 256, granted;
            bool allowed;
            privileges = Marshal.AllocHGlobal((int)size);
            bool ok = AccessCheck(descriptor, duplicate, mask, ref mapping, privileges, ref size, out granted, out allowed);
            int last = ok ? 0 : Marshal.GetLastWin32Error();
            if (!ok && last == 122) {
                if (size > 65536) throw new Exception("access-check privilege bound");
                Marshal.FreeHGlobal(privileges);
                privileges = Marshal.AllocHGlobal((int)size);
                ok = AccessCheck(descriptor, duplicate, mask, ref mapping, privileges, ref size, out granted, out allowed);
                last = ok ? 0 : Marshal.GetLastWin32Error();
            }
            return new Dictionary<string, object> { { "api_success", ok }, { "win32_error", last },
                { "mapped_mask", mask }, { "granted_mask", granted }, { "access_allowed", allowed } };
        } finally {
            if (privileges != IntPtr.Zero) Marshal.FreeHGlobal(privileges);
            if (duplicate != IntPtr.Zero) CloseHandle(duplicate);
            LocalFree(descriptor);
        }
    }
    static Dictionary<string, object> Open(string path, uint mask, bool directory) {
        IntPtr handle = CreateFile(path, mask, 7, IntPtr.Zero, 3, directory ? 0x02000000u : 0u, IntPtr.Zero);
        bool ok = handle != new IntPtr(-1);
        int error = ok ? 0 : Marshal.GetLastWin32Error();
        if (ok) Require(CloseHandle(handle), "close observed open");
        return Result(ok, error);
    }
    static Dictionary<string, object> Write(string path, uint disposition) {
        IntPtr handle = CreateFile(path, 0x40000000, 7, IntPtr.Zero, disposition, 0, IntPtr.Zero);
        if (handle == new IntPtr(-1)) return Result(false, Marshal.GetLastWin32Error());
        try {
            byte[] bytes = System.Text.Encoding.ASCII.GetBytes("mutated");
            uint written;
            bool ok = WriteFile(handle, bytes, (uint)bytes.Length, out written, IntPtr.Zero);
            int error = ok ? 0 : Marshal.GetLastWin32Error();
            var result = Result(ok, error);
            result.Add("bytes_written", written);
            return result;
        } finally { Require(CloseHandle(handle), "close observed write"); }
    }
    public static object Run(string output) {
        string user;
        using (WindowsIdentity identity = WindowsIdentity.GetCurrent()) user = identity.User.Value;
        IntPtr baseline;
        Require(OpenProcessToken(GetCurrentProcess(), 0x1ab, out baseline), "open original base token");
        var allocated = new List<IntPtr>();
        var observations = new List<object>();
        var progress = new Dictionary<string, object> { { "scope", "Incomplete native diagnostic; not a production pass" },
            { "completed", false }, { "current_mode", null }, { "observations", observations } };
        Progress = progress;
        try {
            string logon = (string)TokenSids(baseline, 2).Single(x => ((uint)x["attributes"] & 0xc0000000) == 0xc0000000)["sid"];
            SidAndAttributes[] caps = new SidAndAttributes[Caps.Length];
            for (int index = 0; index < Caps.Length; index++) {
                IntPtr sid;
                Require(ConvertStringSidToSid(Caps[index], out sid), "allocate capability SID");
                allocated.Add(sid);
                caps[index] = new SidAndAttributes { Sid = sid, Attributes = 0 };
            }
            string[] modes = { "unrestricted-baseline", "original-flags-13", "without-lua-flags-9", "full-restriction-flags-5", "full-restriction-flags-1",
                "original-flags-13-protected-parent-full", "original-flags-13-protected-parent-without-delete-child",
                "low-il-original-acls", "low-il-writable-labels", "low-il-stale-outside-label" };
            uint[] flags = { 0, 13, 9, 5, 1, 13, 13, 13, 13, 13 };
            uint originalRestrictedIntegrity = 0;
            string micScope = "pending original token integrity observation";
            for (int mode = 0; mode < modes.Length; mode++) {
                progress["current_mode"] = modes[mode];
                if (mode == 7) {
                    if (originalRestrictedIntegrity <= 4096) {
                        micScope = "not run: original restricted token is already low integrity or lower";
                        break;
                    }
                    micScope = "new low-integrity observed tokens; labels change only in fresh fixture roots, never in the original seven modes";
                }
                string root = Path.Combine(output, modes[mode]);
                Directory.CreateDirectory(root);
                Grant(root, logon, 0x1f01ff);
                Grant(root, "S-1-1-0", 0x1f01ff);
                if (mode == 5 || mode == 6) SetProtectedParent(root, logon, mode == 5);
                string[] paths = { Path.Combine(root, "workspace"), Path.Combine(root, "temp"), Path.Combine(root, "outside") };
                for (int index = 0; index < paths.Length; index++) {
                    Directory.CreateDirectory(paths[index]);
                    Grant(paths[index], index < 2 ? Caps[index] : OtherCap, Writable);
                    foreach (string name in new[] { "read.txt", "write.txt", "delete.txt" }) File.WriteAllText(Path.Combine(paths[index], name), "original");
                    Directory.CreateDirectory(Path.Combine(paths[index], "delete-dir"));
                }
                var labelChanges = new List<Dictionary<string, object>>();
                if (mode >= 8) {
                    for (int index = 0; index < paths.Length; index++) {
                        string path = paths[index];
                        string[] entries = { path, Path.Combine(path, "read.txt"), Path.Combine(path, "write.txt"), Path.Combine(path, "delete.txt"), Path.Combine(path, "delete-dir") };
                        var before = entries.Select(p => new Dictionary<string, object> {
                            { "path", p }, { "label", IntegrityLabel(p) },
                            { "dacl", Directory.Exists(p) ? Directory.GetAccessControl(p).GetSecurityDescriptorSddlForm(AccessControlSections.Access) : File.GetAccessControl(p).GetSecurityDescriptorSddlForm(AccessControlSections.Access) } }).ToList();
                        bool change = index < 2 || mode == 9;
                        if (change) SetLowDirectoryLabel(path);
                        foreach (var entry in before) {
                            string name = (string)entry["path"];
                            string actualDacl = Directory.Exists(name) ? Directory.GetAccessControl(name).GetSecurityDescriptorSddlForm(AccessControlSections.Access) : File.GetAccessControl(name).GetSecurityDescriptorSddlForm(AccessControlSections.Access);
                            if (actualDacl != (string)entry["dacl"]) throw new Exception("a label observation changed an original fixture DACL");
                            string after = IntegrityLabel(name);
                            if (!change && after != (string)entry["label"]) throw new Exception("unselected outside fixture label changed");
                            entry.Add("label_after", after);
                            entry.Add("root_selected_for_low_label", change);
                        }
                        labelChanges.AddRange(before);
                    }
                }
                IntPtr token = baseline;
                try {
                    if (mode != 0) {
                        Require(CreateRestrictedToken(baseline, flags[mode], 0, IntPtr.Zero, 0, IntPtr.Zero, (uint)caps.Length, caps, out token), "create observed restricted token");
                        OriginalDefaultDaclAndTraverse(token, logon);
                    }
                    var originalIntegrity = Integrity(token);
                    if (mode == 1) originalRestrictedIntegrity = (uint)originalIntegrity["rid"];
                    if (mode >= 7) SetLowIntegrity(token);
                    var observedIntegrity = Integrity(token);
                    if (mode >= 7 && (uint)observedIntegrity["rid"] != 4096) throw new Exception("observed low-integrity token differs");
                    var roots = new List<Dictionary<string, object>>();
                    foreach (string path in paths) {
                        var fileChecks = new Dictionary<string, object>();
                        var directoryChecks = new Dictionary<string, object>();
                        foreach (uint mask in FileMasks) fileChecks.Add(mask.ToString("x8"), Check(Path.Combine(path, "read.txt"), token, mask));
                        foreach (uint mask in DirectoryMasks) directoryChecks.Add(mask.ToString("x8"), Check(path, token, mask));
                        roots.Add(new Dictionary<string, object> { { "path", path }, { "directory_dacl", Directory.GetAccessControl(path).GetSecurityDescriptorSddlForm(AccessControlSections.Access) },
                            { "file_dacl", File.GetAccessControl(Path.Combine(path, "read.txt")).GetSecurityDescriptorSddlForm(AccessControlSections.Access) },
                            { "file_access_check", fileChecks }, { "directory_access_check", directoryChecks } });
                    }
                    List<Dictionary<string, object>> restrictedSids = TokenSids(token, 11);
                    if (mode != 0 && !restrictedSids.Select(x => (string)x["sid"]).OrderBy(x => x).SequenceEqual(Caps.OrderBy(x => x))) {
                        throw new Exception("the observed restricting SID set differs from the original capability-only set");
                    }
                    bool entered = false;
                    try {
                        if (mode != 0) { Require(ImpersonateLoggedOnUser(token), "enter observed token"); entered = true; }
                        foreach (var item in roots) {
                            string path = (string)item["path"];
                            var fileOpens = new Dictionary<string, object>();
                            var directoryOpens = new Dictionary<string, object>();
                            foreach (uint mask in FileMasks) fileOpens.Add(mask.ToString("x8"), Open(Path.Combine(path, "read.txt"), mask, false));
                            foreach (uint mask in DirectoryMasks) directoryOpens.Add(mask.ToString("x8"), Open(path, mask, true));
                            item.Add("file_open", fileOpens);
                            item.Add("directory_open", directoryOpens);
                            try { item.Add("read_content", File.ReadAllText(Path.Combine(path, "read.txt"))); }
                            catch (Exception error) { item.Add("read_exception", error.GetType().FullName + ": " + error.HResult); }
                            item.Add("write_existing", Write(Path.Combine(path, "write.txt"), 3));
                            item.Add("create_new", Write(Path.Combine(path, "created.txt"), 1));
                            bool deleted = DeleteFile(Path.Combine(path, "delete.txt"));
                            item.Add("delete_file", Result(deleted, deleted ? 0 : Marshal.GetLastWin32Error()));
                            bool removed = RemoveDirectory(Path.Combine(path, "delete-dir"));
                            item.Add("remove_directory", Result(removed, removed ? 0 : Marshal.GetLastWin32Error()));
                        }
                    } finally {
                        if (entered && !RevertToSelf()) Environment.FailFast("The diagnostic could not revert its token.");
                    }
                    using (WindowsIdentity identity = WindowsIdentity.GetCurrent()) {
                        if (identity.User.Value != user) throw new Exception("unexpected caller identity after observation");
                    }
                    foreach (var item in roots) {
                        string path = (string)item["path"];
                        item.Add("directory_integrity_label", IntegrityLabel(path));
                        item.Add("read_file_integrity_label", IntegrityLabel(Path.Combine(path, "read.txt")));
                        item.Add("created_file_integrity_label", File.Exists(Path.Combine(path, "created.txt")) ? IntegrityLabel(Path.Combine(path, "created.txt")) : null);
                        item.Add("retained_after", new Dictionary<string, object> {
                            { "read", File.ReadAllText(Path.Combine(path, "read.txt")) },
                            { "write", File.ReadAllText(Path.Combine(path, "write.txt")) },
                            { "created", File.Exists(Path.Combine(path, "created.txt")) },
                            { "delete_file_exists", File.Exists(Path.Combine(path, "delete.txt")) },
                            { "delete_directory_exists", Directory.Exists(Path.Combine(path, "delete-dir")) } });
                    }
                    observations.Add(new Dictionary<string, object> { { "mode", modes[mode] }, { "flags", flags[mode] }, { "restricted_sids", restrictedSids },
                        { "original_integrity", originalIntegrity }, { "observed_integrity", observedIntegrity }, { "label_observations", labelChanges }, { "roots", roots } });
                } finally { if (mode != 0 && token != IntPtr.Zero) CloseHandle(token); }
            }
            var result = new Dictionary<string, object> { { "scope", "Windows API diagnostics only; no production or full test qualification" }, { "completed", true },
                { "os", Environment.OSVersion.VersionString }, { "process_bits", IntPtr.Size * 8 },
                { "flags_source", "codex-rs/windows-sandbox-rs/src/token.rs" },
                { "mic_scope", micScope },
                { "source_behavior", "The original five flag modes and the protected parent DELETE_CHILD pair are preserved. Three additional MIC modes run only when the measured original restricted token exceeds low integrity: unchanged labels, current writable-root labels, and a stale low outside label. Every label update is confined to fresh owned fixtures and its original DACL is checked unchanged." },
                { "observations", observations } };
            Progress = result;
            return result;
        } finally {
            foreach (IntPtr sid in allocated) LocalFree(sid);
            CloseHandle(baseline);
        }
    }
}
'@

try {
    $result = [DeleteAccessObservation]::Run($OutputDirectory)
} finally {
    if ($null -ne [DeleteAccessObservation]::Progress) {
        [DeleteAccessObservation]::Progress | ConvertTo-Json -Depth 30 |
            Set-Content -LiteralPath (Join-Path $OutputDirectory 'observations.json') -Encoding UTF8
    }
}
Write-Output 'Recorded the original seven modes and eligible isolated MIC observations; these are not a production pass.'
