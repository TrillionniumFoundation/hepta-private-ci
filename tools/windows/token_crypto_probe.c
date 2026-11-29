/* Observe Windows crypto initialization without importing a crypto DLL or CRT. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winternl.h>

typedef NTSTATUS(WINAPI *GenRandom)(PVOID, PUCHAR, ULONG, ULONG);
typedef BOOL(WINAPI *ProcessPrng)(PBYTE, SIZE_T);
typedef NTSTATUS(NTAPI *NtOpenFileFn)(PHANDLE, ACCESS_MASK, POBJECT_ATTRIBUTES,
                                    PIO_STATUS_BLOCK, ULONG, ULONG);

static void text(const char *value) {
  DWORD written = 0;
  DWORD size = (DWORD)lstrlenA(value);
  if (!WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), value, size, &written, NULL) ||
      written != size)
    ExitProcess(91);
}

static void number(ULONG value) {
  char digits[10];
  DWORD count = 0;
  do {
    digits[count++] = (char)('0' + value % 10);
    value /= 10;
  } while (value);
  while (count) {
    DWORD written = 0;
    if (!WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), &digits[--count], 1,
                   &written, NULL) || written != 1)
      ExitProcess(92);
  }
}

static void crypto(BOOL use_prng) {
  BYTE bytes[32];
  FARPROC function;
  HMODULE module;
  DWORD error;
  SetLastError(0);
  module = LoadLibraryExW(use_prng ? L"bcryptprimitives.dll" : L"bcrypt.dll",
                          NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
  error = GetLastError();
  text(use_prng ? "{\"operation\":\"prng\",\"module_loaded\":"
                : "{\"operation\":\"cng\",\"module_loaded\":");
  number(module != NULL);
  text(",\"load_error\":");
  number(error);
  if (module) {
    function = GetProcAddress(module, use_prng ? "ProcessPrng" : "BCryptGenRandom");
    text(",\"function_found\":");
    number(function != NULL);
    if (function) {
      text(",\"result_u32\":");
      if (use_prng)
        number(((ProcessPrng)function)(bytes, sizeof(bytes)));
      else
        number((ULONG)((GenRandom)function)(NULL, bytes, sizeof(bytes), 2));
    }
    FreeLibrary(module);
  }
  text("}\n");
}

static void device(void) {
  static const ULONG access[] = {0, 1, 2, 0x80, 0xC0000000};
  static WCHAR name[] = L"\\Device\\KsecDD";
  UNICODE_STRING path;
  OBJECT_ATTRIBUTES attributes;
  NtOpenFileFn open_file = (NtOpenFileFn)GetProcAddress(GetModuleHandleW(L"ntdll.dll"),
                                                       "NtOpenFile");
  ULONG index;
  path.Length = sizeof(name) - sizeof(WCHAR);
  path.MaximumLength = sizeof(name);
  path.Buffer = name;
  attributes.Length = sizeof(attributes);
  attributes.RootDirectory = NULL;
  attributes.ObjectName = &path;
  attributes.Attributes = 0x40;
  attributes.SecurityDescriptor = NULL;
  attributes.SecurityQualityOfService = NULL;
  text("{\"operation\":\"device\",\"function_found\":");
  number(open_file != NULL);
  text(",\"opens\":[");
  if (open_file) {
    for (index = 0; index < sizeof(access) / sizeof(access[0]); ++index) {
      HANDLE handle = NULL;
      IO_STATUS_BLOCK io;
      NTSTATUS status;
      io.Status = 0;
      io.Information = 0;
      status = open_file(&handle, access[index], &attributes, &io, 3, 0);
      if (index)
        text(",");
      text("{\"access_u32\":");
      number(access[index]);
      text(",\"status_u32\":");
      number((ULONG)status);
      text("}");
      if (status >= 0 && handle)
        CloseHandle(handle);
    }
  }
  text("]}\n");
}

void probe_start(void) {
  WCHAR *argument = GetCommandLineW();
  WCHAR *cursor = argument;
  SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
  while (*cursor) {
    if (*cursor == L' ')
      argument = cursor + 1;
    ++cursor;
  }
  if (lstrcmpW(argument, L"cng") == 0)
    crypto(FALSE);
  else if (lstrcmpW(argument, L"prng") == 0)
    crypto(TRUE);
  else if (lstrcmpW(argument, L"device") == 0)
    device();
  else
    ExitProcess(2);
  ExitProcess(0);
}
