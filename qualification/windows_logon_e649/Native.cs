// Native Windows credential-coordination qualification; never a production sandbox.
using System;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

namespace HeptaE649 {
    public static class Native {
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct User1 {
            public string Name, Password;
            public uint PasswordAge, Privilege;
            public string Home, Comment;
            public uint Flags;
            public string Script;
        }
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct UserPassword { public string Password; }
        [StructLayout(LayoutKind.Sequential)]
        private struct User23 {
            public IntPtr Name, FullName, Comment;
            public uint Flags;
            public IntPtr Sid;
        }
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct GroupMember { public string Name; }
        [StructLayout(LayoutKind.Sequential)]
        private struct Blob { public int Length; public IntPtr Data; }
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct Startup {
            public uint Size;
            public string Reserved, Desktop, Title;
            public uint X, Y, Width, Height, XChars, YChars, Fill, Flags;
            public ushort Show, ReservedLength;
            public IntPtr ReservedData, Input, Output, Error;
        }
        [StructLayout(LayoutKind.Sequential)]
        private struct ProcessInfo {
            public IntPtr Process, Thread;
            public uint ProcessId, ThreadId;
        }
        [DllImport("netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetUserAdd(string server, uint level, ref User1 data, out uint parameter);
        [DllImport("netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetUserSetInfo(string server, string user, uint level, ref UserPassword data, out uint parameter);
        [DllImport("netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetUserGetInfo(string server, string user, uint level, out IntPtr data);
        [DllImport("netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetUserDel(string server, string user);
        [DllImport("netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetUserModalsGet(string server, uint level, out IntPtr data);
        [DllImport("netapi32.dll", CharSet = CharSet.Unicode)]
        private static extern uint NetLocalGroupAddMembers(string server, string group, uint level, ref GroupMember member, uint count);
        [DllImport("netapi32.dll")]
        private static extern uint NetApiBufferFree(IntPtr data);
        [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        private static extern bool ConvertSidToStringSidW(IntPtr sid, out IntPtr text);
        [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        private static extern bool CreateProcessWithLogonW(string user, string domain, string password,
            uint logonFlags, string application, StringBuilder command, uint creationFlags,
            IntPtr environment, string directory, ref Startup startup, out ProcessInfo process);
        [DllImport("advapi32.dll", SetLastError = true)]
        private static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
        [DllImport("advapi32.dll", SetLastError = true)]
        private static extern bool GetTokenInformation(IntPtr token, int kind, IntPtr data, uint length, out uint required);
        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern uint ResumeThread(IntPtr thread);
        [DllImport("crypt32.dll", SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        private static extern bool CryptProtectData(ref Blob input, IntPtr description, IntPtr entropy,
            IntPtr reserved, IntPtr prompt, uint flags, out Blob output);
        [DllImport("crypt32.dll", SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        private static extern bool CryptUnprotectData(ref Blob input, IntPtr description, IntPtr entropy,
            IntPtr reserved, IntPtr prompt, uint flags, out Blob output);
        [DllImport("kernel32.dll")]
        private static extern IntPtr LocalFree(IntPtr data);
        [DllImport("kernel32.dll")]
        internal static extern bool CloseHandle(IntPtr handle);
        [DllImport("kernel32.dll")]
        internal static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);
        [DllImport("kernel32.dll", SetLastError = true)]
        internal static extern bool GetExitCodeProcess(IntPtr handle, out uint code);
        [DllImport("kernel32.dll", SetLastError = true)]
        internal static extern bool TerminateProcess(IntPtr handle, uint code);

        private static void CheckName(string name, string owner) {
            if (!Regex.IsMatch(name, @"\AH649[0-9a-f]{12}[on]\z") ||
                !Regex.IsMatch(owner, @"\Ahepta-e649-isolated:[0-9a-f]{32}\z"))
                throw new InvalidOperationException("Refuse non-test account identity");
        }
        private static void CheckStatus(uint status, string operation) {
            if (status != 0) throw new Win32Exception((int)status, operation + " failed: " + status);
        }
        public static string NewPassword() {
            byte[] bytes = new byte[10];
            RandomNumberGenerator.Fill(bytes);
            return "hA1!" + Convert.ToHexString(bytes);
        }
        public static string CreatedSid(string name, string owner) {
            CheckName(name, owner);
            IntPtr data;
            CheckStatus(NetUserGetInfo(null, name, 23, out data), "NetUserGetInfo");
            try {
                User23 info = Marshal.PtrToStructure<User23>(data);
                if (Marshal.PtrToStringUni(info.Comment) != owner)
                    throw new InvalidOperationException("Account ownership marker differs");
                IntPtr text;
                if (!ConvertSidToStringSidW(info.Sid, out text))
                    throw new Win32Exception(Marshal.GetLastWin32Error(), "SID conversion failed");
                string sid;
                try { sid = Marshal.PtrToStringUni(text); } finally { LocalFree(text); }
                return sid;
            } finally { NetApiBufferFree(data); }
        }
        private static void VerifyIdentity(string name, string owner, string expectedSid) {
            if (String.IsNullOrEmpty(expectedSid) || CreatedSid(name, owner) != expectedSid)
                throw new InvalidOperationException("Missing or changed account SID");
        }
        public static uint Create(string name, string owner, string password) {
            CheckName(name, owner);
            User1 data = new User1 { Name = name, Password = password, Privilege = 1,
                Flags = 0x10001, Comment = owner };
            uint parameter;
            // No update fallback. The caller records ownership only for status zero.
            return NetUserAdd(null, 1, ref data, out parameter);
        }
        public static void AddToUsers(string name, string owner, string sid, string usersGroup) {
            VerifyIdentity(name, owner, sid);
            GroupMember member = new GroupMember { Name = name };
            uint status = NetLocalGroupAddMembers(null, usersGroup, 3, ref member, 1);
            if (status != 1378) CheckStatus(status, "NetLocalGroupAddMembers");
        }
        public static void SetPassword(string name, string owner, string sid, string password) {
            VerifyIdentity(name, owner, sid);
            UserPassword data = new UserPassword { Password = password };
            uint parameter;
            CheckStatus(NetUserSetInfo(null, name, 1003, ref data, out parameter), "NetUserSetInfo");
        }
        public static void Delete(string name, string owner, string sid) {
            VerifyIdentity(name, owner, sid);
            CheckStatus(NetUserDel(null, name), "NetUserDel");
        }
        public static uint LockoutThreshold() {
            IntPtr data;
            CheckStatus(NetUserModalsGet(null, 3, out data), "Read account lockout policy");
            try { return (uint)Marshal.ReadInt32(data, 8); } finally { NetApiBufferFree(data); }
        }
        public static bool IsAbsent(string name, string owner) {
            CheckName(name, owner);
            IntPtr data;
            uint status = NetUserGetInfo(null, name, 23, out data);
            if (status == 2221) return true;
            CheckStatus(status, "Verify account deletion");
            NetApiBufferFree(data);
            return false;
        }
        private static byte[] Dpapi(byte[] data, bool protect) {
            Blob input = new Blob { Length = data.Length, Data = Marshal.AllocHGlobal(data.Length) };
            Blob output = new Blob();
            try {
                Marshal.Copy(data, 0, input.Data, data.Length);
                bool ok = protect
                    ? CryptProtectData(ref input, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, 5, out output)
                    : CryptUnprotectData(ref input, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, 5, out output);
                int error = ok ? 0 : Marshal.GetLastWin32Error();
                if (!ok) throw new Win32Exception(error, "DPAPI failed");
                byte[] result = new byte[output.Length];
                Marshal.Copy(output.Data, result, 0, result.Length);
                return result;
            } finally {
                Marshal.Copy(new byte[data.Length], 0, input.Data, data.Length);
                Marshal.FreeHGlobal(input.Data);
                if (output.Data != IntPtr.Zero) LocalFree(output.Data);
            }
        }
        public static string Protect(string value) {
            return Convert.ToBase64String(Dpapi(Encoding.UTF8.GetBytes(value), true));
        }
        public static string Unprotect(string value) {
            return Encoding.UTF8.GetString(Dpapi(Convert.FromBase64String(value), false));
        }
        private static string ChildSid(IntPtr process) {
            IntPtr token;
            if (!OpenProcessToken(process, 8, out token))
                throw new Win32Exception(Marshal.GetLastWin32Error(), "Open child token failed");
            try {
                uint required;
                bool sized = GetTokenInformation(token, 1, IntPtr.Zero, 0, out required);
                int error = sized ? 0 : Marshal.GetLastWin32Error();
                if (error != 122 || required == 0)
                    throw new Win32Exception(error, "Query child token size failed");
                IntPtr data = Marshal.AllocHGlobal(checked((int)required));
                try {
                    if (!GetTokenInformation(token, 1, data, required, out required))
                        throw new Win32Exception(Marshal.GetLastWin32Error(), "Query child token failed");
                    IntPtr text;
                    if (!ConvertSidToStringSidW(Marshal.ReadIntPtr(data), out text))
                        throw new Win32Exception(Marshal.GetLastWin32Error(), "Child SID conversion failed");
                    try { return Marshal.PtrToStringUni(text); } finally { LocalFree(text); }
                } finally { Marshal.FreeHGlobal(data); }
            } finally { CloseHandle(token); }
        }
        public static Child Spawn(string name, string owner, string sid, string password) {
            VerifyIdentity(name, owner, sid);
            string command = Path.Combine(Environment.SystemDirectory, "cmd.exe");
            Startup startup = new Startup { Size = (uint)Marshal.SizeOf<Startup>() };
            ProcessInfo process;
            bool ok = CreateProcessWithLogonW(name, ".", password, 0, command,
                new StringBuilder("\"" + command + "\" /d /c exit 0"), 0x08000404,
                IntPtr.Zero, Environment.SystemDirectory, ref startup, out process);
            int error = ok ? 0 : Marshal.GetLastWin32Error();
            if (!ok) return new Child(IntPtr.Zero, 0, error, null);
            try {
                string actualSid = ChildSid(process.Process);
                if (actualSid != sid) throw new InvalidOperationException("Child is not the owned sandbox identity");
                if (ResumeThread(process.Thread) == UInt32.MaxValue)
                    throw new Win32Exception(Marshal.GetLastWin32Error(), "Resume owned child failed");
                return new Child(process.Process, process.ProcessId, 0, actualSid);
            } catch {
                TerminateProcess(process.Process, 112); CloseHandle(process.Process); throw;
            } finally { CloseHandle(process.Thread); }
        }
    }

    public sealed class Child : IDisposable {
        private IntPtr handle;
        public readonly uint Pid;
        public readonly int Error;
        public readonly string Sid;
        internal Child(IntPtr handle, uint pid, int error, string sid) {
            this.handle = handle; Pid = pid; Error = error; Sid = sid;
        }
        public void Finish() {
            if (Error != 0) throw new Win32Exception(Error, "Native logon failed");
            if (Native.WaitForSingleObject(handle, 15000) != 0) {
                Native.TerminateProcess(handle, 111);
                throw new TimeoutException("Owned native child did not exit");
            }
            uint code;
            if (!Native.GetExitCodeProcess(handle, out code))
                throw new Win32Exception(Marshal.GetLastWin32Error(), "Child status failed");
            if (code != 0) throw new InvalidOperationException("Native child exit: " + code);
        }
        public void Dispose() { if (handle != IntPtr.Zero) { Native.CloseHandle(handle); handle = IntPtr.Zero; } }
    }

    public sealed class Lease : IDisposable {
        private Mutex mutex;
        private readonly int ownerThread;
        public readonly bool Abandoned;
        private Lease(Mutex mutex, bool abandoned) {
            this.mutex = mutex; Abandoned = abandoned; ownerThread = Thread.CurrentThread.ManagedThreadId;
        }
        public static Lease TryTake(string name, int milliseconds) {
            if (!Regex.IsMatch(name, @"\AGlobal\\HeptaE649\.[0-9a-f]{32}\z"))
                throw new InvalidOperationException("Refuse non-test mutex name");
            Mutex mutex = new Mutex(false, name);
            bool acquired;
            bool abandoned = false;
            try { acquired = mutex.WaitOne(milliseconds); }
            catch (AbandonedMutexException) { acquired = true; abandoned = true; }
            catch { mutex.Dispose(); throw; }
            if (!acquired) { mutex.Dispose(); return null; }
            return new Lease(mutex, abandoned);
        }
        public void Dispose() {
            if (mutex == null) return;
            if (ownerThread != Thread.CurrentThread.ManagedThreadId)
                throw new InvalidOperationException("Mutex owner thread changed");
            mutex.ReleaseMutex(); mutex.Dispose(); mutex = null;
        }
    }
}
