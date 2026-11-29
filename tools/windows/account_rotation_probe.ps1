param([Parameter(Mandatory = $true)][string]$OutputDirectory)

$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $OutputDirectory) { throw 'diagnostic output already exists' }
$null = New-Item -ItemType Directory -Path $OutputDirectory
$source = @'
using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;

namespace HiaAccountRotationProbe {
    public sealed class Observation {
        public string Stage;
        public bool Created;
        public int WindowsError;
        public uint ExitCode;
    }
    public sealed class Result {
        public string Schema = "codex.windows.account-rotation-observation.v1";
        public string Account;
        public string AccountSid;
        public bool FreshAccountCreated;
        public bool OwnedAccountDeleted;
        public List<Observation> Observations = new List<Observation>();
        public string Failure;
        public bool Passed;
    }
    public static class Native {
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct UserInfo1 {
            [MarshalAs(UnmanagedType.LPWStr)] public string Name;
            [MarshalAs(UnmanagedType.LPWStr)] public string Password;
            public uint PasswordAge;
            public uint Privilege;
            [MarshalAs(UnmanagedType.LPWStr)] public string Home;
            [MarshalAs(UnmanagedType.LPWStr)] public string Comment;
            public uint Flags;
            [MarshalAs(UnmanagedType.LPWStr)] public string Script;
        }
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct UserInfo1003 {
            [MarshalAs(UnmanagedType.LPWStr)] public string Password;
        }
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct GroupMember3 {
            [MarshalAs(UnmanagedType.LPWStr)] public string Name;
        }
        [StructLayout(LayoutKind.Sequential)]
        private struct StartupInfo {
            public uint Size;
            public IntPtr Reserved, Desktop, Title;
            public uint X, Y, XSize, YSize, XCountChars, YCountChars, FillAttribute, Flags;
            public ushort ShowWindow, ReservedBytes;
            public IntPtr Reserved2, StandardInput, StandardOutput, StandardError;
        }
        [StructLayout(LayoutKind.Sequential)]
        private struct ProcessInfo {
            public IntPtr Process, Thread;
            public uint ProcessId, ThreadId;
        }
        [DllImport("Netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetUserAdd(string server, uint level, ref UserInfo1 info, out uint parameterError);
        [DllImport("Netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetUserSetInfo(string server, string user, uint level, ref UserInfo1003 info, out uint parameterError);
        [DllImport("Netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetUserDel(string server, string user);
        [DllImport("Netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetLocalGroupAddMembers(string server, string group, uint level, ref GroupMember3 member, uint count);
        [DllImport("Advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern bool CreateProcessWithLogonW(string username, string domain, string password,
            uint logonFlags, string application, StringBuilder command, uint creationFlags,
            IntPtr environment, string directory, ref StartupInfo startup, out ProcessInfo process);
        [DllImport("Kernel32.dll", SetLastError = true)]
        private static extern uint WaitForSingleObject(IntPtr handle, uint timeout);
        [DllImport("Kernel32.dll", SetLastError = true)]
        private static extern bool GetExitCodeProcess(IntPtr handle, out uint exitCode);
        [DllImport("Kernel32.dll", SetLastError = true)]
        private static extern bool TerminateProcess(IntPtr handle, uint exitCode);
        [DllImport("Kernel32.dll")]
        private static extern bool CloseHandle(IntPtr handle);

        private static void Require(bool condition, string message) {
            if (!condition) throw new InvalidOperationException(message);
        }
        private static string Password() {
            return "Aa9!" + Guid.NewGuid().ToString("N") + "Zz?";
        }
        private static string Sid(string account) {
            return ((SecurityIdentifier)new NTAccount(Environment.MachineName, account)
                .Translate(typeof(SecurityIdentifier))).Value;
        }
        private static void Rotate(string account, string password) {
            UserInfo1003 info = new UserInfo1003 { Password = password };
            uint parameterError;
            uint status = NetUserSetInfo(null, account, 1003, ref info, out parameterError);
            Require(status == 0, "NetUserSetInfo failed: " + status + " parameter " + parameterError);
        }
        private static Observation Launch(string stage, string account, string password) {
            string directory = Environment.GetFolderPath(Environment.SpecialFolder.System);
            string application = Path.Combine(directory, "cmd.exe");
            StartupInfo startup = new StartupInfo();
            startup.Size = (uint)Marshal.SizeOf(typeof(StartupInfo));
            ProcessInfo process;
            bool created = CreateProcessWithLogonW(account, ".", password, 0, application,
                new StringBuilder("\"" + application + "\" /d /c exit 0"), 0x08000400,
                IntPtr.Zero, directory, ref startup, out process);
            int error = created ? 0 : Marshal.GetLastWin32Error();
            Observation observed = new Observation { Stage = stage, Created = created, WindowsError = error };
            if (!created) return observed;
            try {
                uint waited = WaitForSingleObject(process.Process, 10000);
                if (waited != 0) {
                    TerminateProcess(process.Process, 1);
                    Require(false, "owned diagnostic child did not terminate: " + waited);
                }
                uint exitCode;
                Require(GetExitCodeProcess(process.Process, out exitCode), "owned child exit status unavailable");
                observed.ExitCode = exitCode;
                return observed;
            } finally {
                CloseHandle(process.Thread);
                CloseHandle(process.Process);
            }
        }
        private static void Expect(Result result, string stage, string password, bool expectedSuccess) {
            Observation row = Launch(stage, result.Account, password);
            result.Observations.Add(row);
            Require(row.Created == expectedSuccess && row.WindowsError == (expectedSuccess ? 0 : 1326)
                && (!row.Created || row.ExitCode == 0), "unexpected original Windows result at " + stage);
        }
        public static Result Run() {
            Result result = new Result();
            result.Account = "Hia63" + Guid.NewGuid().ToString("N").Substring(0, 12);
            try {
                string passwordA = Password(), passwordB = Password(), passwordC = Password(), passwordD = Password();
                UserInfo1 info = new UserInfo1 {
                    Name = result.Account, Password = passwordA, Privilege = 1, Flags = 0x10001,
                    Comment = "Temporary HIA account-rotation diagnostic"
                };
                uint parameterError;
                uint added = NetUserAdd(null, 1, ref info, out parameterError);
                Require(added == 0, "fresh unique fixture account could not be created: " + added);
                result.FreshAccountCreated = true;
                result.AccountSid = Sid(result.Account);
                string users = ((NTAccount)new SecurityIdentifier("S-1-5-32-545").Translate(typeof(NTAccount))).Value;
                users = users.Substring(users.LastIndexOf('\\') + 1);
                GroupMember3 member = new GroupMember3 { Name = result.Account };
                uint grouped = NetLocalGroupAddMembers(null, users, 3, ref member, 1);
                Require(grouped == 0 || grouped == 1378, "fixture Users membership failed: " + grouped);

                Expect(result, "initial_credentials", passwordA, true);
                Rotate(result.Account, passwordB);
                Expect(result, "other_home_rotation_invalidates_first_snapshot", passwordA, false);
                Expect(result, "other_home_current_credentials", passwordB, true);

                // This is the legal interleaving between the existing refresh
                // and its one retry: a second home provisions the shared user.
                Rotate(result.Account, passwordC);
                Rotate(result.Account, passwordD);
                Expect(result, "second_rotation_invalidates_refreshed_snapshot", passwordC, false);
                Expect(result, "latest_credentials_after_interleaving", passwordD, true);
            } catch (Exception error) {
                result.Failure = error.GetType().FullName + ": " + error.Message;
            } finally {
                if (result.FreshAccountCreated) {
                    try {
                        Require(result.AccountSid != null && Sid(result.Account) == result.AccountSid,
                            "owned account identity changed before cleanup");
                        uint removed = NetUserDel(null, result.Account);
                        Require(removed == 0, "owned account cleanup failed: " + removed);
                        result.OwnedAccountDeleted = true;
                    } catch (Exception error) {
                        result.Failure = (result.Failure == null ? "" : result.Failure + "; ")
                            + "cleanup: " + error.GetType().FullName + ": " + error.Message;
                    }
                }
            }
            result.Passed = result.Failure == null && result.FreshAccountCreated
                && result.OwnedAccountDeleted && result.Observations.Count == 5;
            return result;
        }
    }
}
'@

$sourcePath = Join-Path $OutputDirectory 'account-rotation-native-source.cs'
$assemblyPath = Join-Path $OutputDirectory 'account-rotation-probe.dll'
[System.IO.File]::WriteAllText($sourcePath, $source, [System.Text.UTF8Encoding]::new($false))
Add-Type -TypeDefinition $source -OutputAssembly $assemblyPath -OutputType Library
$null = [System.Reflection.Assembly]::LoadFrom($assemblyPath)
$result = [HiaAccountRotationProbe.Native]::Run()
@{
    purpose = 'Original Win32 account rotation interleaving; no production fix is claimed'
    powershell_version = $PSVersionTable.PSVersion.ToString()
    source_sha256 = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash
    assembly_sha256 = (Get-FileHash -LiteralPath $assemblyPath -Algorithm SHA256).Hash
    result = $result
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'observations.json') -Encoding UTF8
if (-not $result.Passed) { throw 'original account-rotation observation or owned cleanup failed' }
