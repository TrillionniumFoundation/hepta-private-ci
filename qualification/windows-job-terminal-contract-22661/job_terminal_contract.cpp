// Isolated Win32 contract diagnostic. This is not a production launch path.
// It creates and terminates only its own copies of this executable.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using Clock = std::chrono::steady_clock;
using Deadline = Clock::time_point;
static bool cleanup_failed = false;

static void require(bool value, const char* message) {
    if (!value) throw std::runtime_error(message);
}

static void checked(BOOL value, const char* operation) {
    if (!value) {
        throw std::runtime_error(std::string(operation) + ": " +
                                 std::to_string(GetLastError()));
    }
}

struct Handle {
    HANDLE value = nullptr;
    Handle() = default;
    explicit Handle(HANDLE v) : value(v) {}
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    Handle(Handle&& other) noexcept : value(std::exchange(other.value, nullptr)) {}
    Handle& operator=(Handle&& other) noexcept {
        if (this != &other) {
            close();
            value = std::exchange(other.value, nullptr);
        }
        return *this;
    }
    void close() noexcept {
        if (value && value != INVALID_HANDLE_VALUE) CloseHandle(value);
        value = nullptr;
    }
    ~Handle() { close(); }
};

static DWORD wait_until(HANDLE handle, Deadline deadline) {
    for (;;) {
        const auto now = Clock::now();
        if (now >= deadline) return WAIT_TIMEOUT;
        const auto microseconds = std::chrono::duration_cast<std::chrono::microseconds>(
                                      deadline - now).count();
        const auto milliseconds = (microseconds + 999) / 1000;
        const DWORD result = WaitForSingleObject(
            handle, static_cast<DWORD>(std::max<int64_t>(1, milliseconds)));
        // A late observation does not renew the caller's original deadline.
        if (Clock::now() > deadline) return WAIT_TIMEOUT;
        if (result != WAIT_TIMEOUT) return result;
    }
}

static ULONGLONG creation_time(HANDLE process) {
    FILETIME creation{}, exit{}, kernel{}, user{};
    checked(GetProcessTimes(process, &creation, &exit, &kernel, &user),
            "GetProcessTimes");
    return (static_cast<ULONGLONG>(creation.dwHighDateTime) << 32) |
           creation.dwLowDateTime;
}

static std::wstring executable() {
    std::wstring result(32768, L'\0');
    const DWORD count = GetModuleFileNameW(nullptr, result.data(),
                                          static_cast<DWORD>(result.size()));
    require(count > 0 && count < result.size(), "exact executable path unavailable");
    result.resize(count);
    require(result.find(L'"') == std::wstring::npos, "invalid executable path");
    return result;
}

static std::wstring quote(const std::wstring& value) {
    require(!value.empty() && value.find(L'"') == std::wstring::npos &&
                value.back() != L'\\', "unsupported diagnostic argument");
    return L"\"" + value + L"\"";
}

struct Process {
    Handle process;
    Handle thread;
    DWORD pid = 0;
    ULONGLONG creation = 0;
    Process() = default;
    Process(const Process&) = delete;
    Process& operator=(const Process&) = delete;
    Process(Process&&) noexcept = default;
    Process& operator=(Process&&) noexcept = default;
    ~Process() {
        if (process.value && WaitForSingleObject(process.value, 0) != WAIT_OBJECT_0) {
            // Error cleanup targets this exact owned handle, never a PID lookup.
            TerminateProcess(process.value, 93);
        }
    }
    void resume() {
        require(thread.value != nullptr, "no owned primary thread");
        require(ResumeThread(thread.value) == 1, "unexpected initial suspend count");
    }
    bool signaled() const {
        return process.value && WaitForSingleObject(process.value, 0) == WAIT_OBJECT_0;
    }
    DWORD exit_code() const {
        require(signaled(), "exit code requested without native terminal observation");
        DWORD code = 0;
        checked(GetExitCodeProcess(process.value, &code), "GetExitCodeProcess");
        return code;
    }
};

static Process spawn(const std::wstring& arguments, const std::vector<HANDLE>& jobs,
                     bool resume) {
    auto command = quote(executable()) + L" " + arguments;
    STARTUPINFOW startup{};
    startup.cb = static_cast<DWORD>(sizeof(startup));
    PROCESS_INFORMATION information{};
    checked(CreateProcessW(nullptr, command.data(), nullptr, nullptr, FALSE,
                           CREATE_SUSPENDED | CREATE_NO_WINDOW, nullptr, nullptr,
                           &startup, &information), "CreateProcessW");
    Process child;
    child.process = Handle(information.hProcess);
    child.thread = Handle(information.hThread);
    child.pid = information.dwProcessId;
    child.creation = creation_time(child.process.value);
    for (HANDLE job : jobs) {
        checked(AssignProcessToJobObject(job, child.process.value),
                "AssignProcessToJobObject before first resume");
    }
    if (resume) child.resume();
    return child;
}

static Handle make_job() {
    Handle job(CreateJobObjectW(nullptr, nullptr));
    require(job.value != nullptr, "CreateJobObjectW failed");
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    checked(SetInformationJobObject(job.value, JobObjectExtendedLimitInformation,
                                    &limits, static_cast<DWORD>(sizeof(limits))), "set private job limits");
    return job;
}

static JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits_of(HANDLE job) {
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION value{};
    checked(QueryInformationJobObject(job, JobObjectExtendedLimitInformation,
                                      &value, static_cast<DWORD>(sizeof(value)), nullptr), "query job limits");
    return value;
}

static void print_accounting(const std::string& name, const char* phase, HANDLE job) {
    JOBOBJECT_BASIC_ACCOUNTING_INFORMATION value{};
    checked(QueryInformationJobObject(job, JobObjectBasicAccountingInformation,
                                      &value, static_cast<DWORD>(sizeof(value)), nullptr), "query job accounting");
    std::cout << "{\"case\":\"" << name << "\",\"stage\":\"" << phase
              << "\",\"total_user_100ns\":" << value.TotalUserTime.QuadPart
              << ",\"period_user_100ns\":" << value.ThisPeriodTotalUserTime.QuadPart
              << ",\"total_kernel_100ns\":" << value.TotalKernelTime.QuadPart
              << ",\"total_processes\":" << value.TotalProcesses
              << ",\"active_processes_not_a_terminal_oracle\":" << value.ActiveProcesses
              << ",\"limit_terminated_processes\":" << value.TotalTerminatedProcesses << "}\n";
}

static bool same_limits(const JOBOBJECT_EXTENDED_LIMIT_INFORMATION& a,
                        const JOBOBJECT_EXTENDED_LIMIT_INFORMATION& b) {
    const auto& x = a.BasicLimitInformation;
    const auto& y = b.BasicLimitInformation;
    return x.PerProcessUserTimeLimit.QuadPart == y.PerProcessUserTimeLimit.QuadPart &&
           x.PerJobUserTimeLimit.QuadPart == y.PerJobUserTimeLimit.QuadPart &&
           x.LimitFlags == y.LimitFlags &&
           x.MinimumWorkingSetSize == y.MinimumWorkingSetSize &&
           x.MaximumWorkingSetSize == y.MaximumWorkingSetSize &&
           x.ActiveProcessLimit == y.ActiveProcessLimit && x.Affinity == y.Affinity &&
           x.PriorityClass == y.PriorityClass && x.SchedulingClass == y.SchedulingClass &&
           a.ProcessMemoryLimit == b.ProcessMemoryLimit && a.JobMemoryLimit == b.JobMemoryLimit;
}

static void publish_record(const std::filesystem::path& path, DWORD pid, ULONGLONG creation) {
    const auto staging = path.wstring() + L".pending";
    const std::string bytes = std::to_string(pid) + " " + std::to_string(creation) + "\n";
    {
        Handle file(CreateFileW(staging.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                                FILE_ATTRIBUTE_NORMAL, nullptr));
        require(file.value != INVALID_HANDLE_VALUE, "create diagnostic staging record failed");
        DWORD written = 0;
        checked(WriteFile(file.value, bytes.data(), static_cast<DWORD>(bytes.size()),
                          &written, nullptr), "write diagnostic record");
        require(written == bytes.size(), "short diagnostic record write");
        checked(FlushFileBuffers(file.value), "flush diagnostic record");
    }
    checked(MoveFileW(staging.c_str(), path.c_str()), "publish complete diagnostic record");
}

static std::pair<DWORD, ULONGLONG> read_record(const std::filesystem::path& path,
                                            Deadline deadline, HANDLE root) {
    while (Clock::now() < deadline) {
        Handle file(CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr,
                                OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr));
        if (file.value != INVALID_HANDLE_VALUE) {
            char bytes[128]{};
            DWORD count = 0;
            checked(ReadFile(file.value, bytes, static_cast<DWORD>(sizeof(bytes)), &count, nullptr),
                    "read complete diagnostic record");
            require(count > 0 && count < sizeof(bytes), "diagnostic record extent invalid");
            std::istringstream input(std::string(bytes, count));
            DWORD pid = 0;
            ULONGLONG creation = 0;
            std::string extra;
            require(static_cast<bool>(input >> pid >> creation) && pid != 0 &&
                        creation != 0 && !(input >> extra), "diagnostic record format invalid");
            return {pid, creation};
        }
        require(GetLastError() == ERROR_FILE_NOT_FOUND, "unexpected diagnostic record error");
        require(WaitForSingleObject(root, 0) == WAIT_TIMEOUT,
                "owned root exited before publishing its descendant");
        Sleep(5);
    }
    throw std::runtime_error("diagnostic descendant readiness deadline expired");
}

struct Cohort {
    std::string name;
    std::filesystem::path directory;
    Handle outer;
    Handle inner;
    Process root;
    Process descendant;
    Process sentinel;
    Deadline cleanup_deadline;
    bool armed = false;
    bool terminal = false;
    bool cleaned = false;

    Cohort(const char* label, bool nested) : name(label), outer(make_job()),
        cleanup_deadline(Clock::now() + std::chrono::seconds(15)) {
        wchar_t temporary[MAX_PATH + 1]{};
        const DWORD length = GetTempPathW(MAX_PATH, temporary);
        require(length > 0 && length < MAX_PATH, "temporary path unavailable");
        directory = std::filesystem::path(temporary) /
            (L"ci22661-job-seal-" + std::to_wstring(GetCurrentProcessId()) + L"-" +
             std::to_wstring(GetTickCount64()) + L"-" + std::wstring(name.begin(), name.end()));
        checked(CreateDirectoryW(directory.c_str(), nullptr), "create own diagnostic directory");
        if (nested) inner = make_job();
        std::vector<HANDLE> root_jobs{outer.value};
        if (inner.value) root_jobs.push_back(inner.value);
        root = spawn(L"--root " + quote(directory.wstring()), root_jobs, true);
        sentinel = spawn(L"--sentinel", {outer.value}, false);
        const auto reported = read_record(directory / L"descendant.record",
                                          Clock::now() + std::chrono::seconds(10), root.process.value);
        descendant.process = Handle(OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION |
                                                 PROCESS_TERMINATE, FALSE, reported.first));
        require(descendant.process.value != nullptr, "open exact owned descendant failed");
        descendant.pid = reported.first;
        descendant.creation = creation_time(descendant.process.value);
        require(descendant.creation == reported.second, "descendant native creation identity changed");
        for (const auto* process : {&root, &descendant, &sentinel}) {
            BOOL member = FALSE;
            checked(IsProcessInJob(process->process.value, outer.value, &member), "outer membership");
            require(member != FALSE && !process->signaled(), "live own cohort membership absent");
        }
        if (inner.value) {
            for (const auto* process : {&root, &descendant}) {
                BOOL member = FALSE;
                checked(IsProcessInJob(process->process.value, inner.value, &member), "inner membership");
                require(member != FALSE, "nested member missing");
            }
        }
        // Prove association works before the limit; post-limit refusal must not
        // merely be an unrelated hierarchy error.
        auto association_control = spawn(L"--idle", {}, false);
        checked(AssignProcessToJobObject(outer.value, association_control.process.value),
                "pre-limit association control");
        checked(TerminateProcess(association_control.process.value, 92), "control cleanup request");
        require(wait_until(association_control.process.value, cleanup_deadline) == WAIT_OBJECT_0,
                "association control did not reach native termination");
        require(WaitForSingleObject(outer.value, 0) == WAIT_TIMEOUT,
                "unarmed job unexpectedly signaled");
        std::cout << "{\"case\":\"" << name << "\",\"stage\":\"ready\",\"root\":"
                  << root.pid << ",\"descendant\":" << descendant.pid << ",\"sentinel\":"
                  << sentinel.pid << ",\"nested\":" << (nested ? "true" : "false") << "}\n";
        print_accounting(name, "before_limit_accounting", outer.value);
    }

    bool arm(Deadline deadline) {
        if (Clock::now() >= deadline) return false;
        const auto previous = limits_of(outer.value);
        const auto flags = previous.BasicLimitInformation.LimitFlags;
        // This experiment does not overwrite an existing time limit, widen a
        // process cap, or relax another resource limit.
        if (flags != JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE) return false;
        JOBOBJECT_END_OF_JOB_TIME_INFORMATION end{};
        end.EndOfJobTimeAction = JOB_OBJECT_TERMINATE_AT_END_OF_JOB;
        checked(SetInformationJobObject(outer.value, JobObjectEndOfJobTimeInformation,
                                        &end, static_cast<DWORD>(sizeof(end))), "set terminal time-limit action");
        auto updated = previous;
        updated.BasicLimitInformation.LimitFlags |= JOB_OBJECT_LIMIT_JOB_TIME;
        updated.BasicLimitInformation.PerJobUserTimeLimit.QuadPart = 1;
        checked(SetInformationJobObject(outer.value, JobObjectExtendedLimitInformation,
                                        &updated, static_cast<DWORD>(sizeof(updated))), "arm private job time limit");
        armed = true;
        if (WaitForSingleObject(outer.value, 0) != WAIT_OBJECT_0) {
            const DWORD previous_count = ResumeThread(sentinel.thread.value);
            require(previous_count == 1 || WaitForSingleObject(outer.value, 0) == WAIT_OBJECT_0,
                    "sentinel did not resume from its one original suspension");
        }
        return true;
    }

    bool observe(Deadline deadline) {
        if (!armed || Clock::now() >= deadline) return false;
        const DWORD job_wait = wait_until(outer.value, deadline);
        const DWORD root_wait = WaitForSingleObject(root.process.value, 0);
        const DWORD descendant_wait = WaitForSingleObject(descendant.process.value, 0);
        const DWORD sentinel_wait = WaitForSingleObject(sentinel.process.value, 0);
        std::cout << "{\"case\":\"" << name << "\",\"stage\":\"observe\",\"job_wait\":"
                  << job_wait << ",\"root_wait\":" << root_wait << ",\"descendant_wait\":"
                  << descendant_wait << ",\"sentinel_wait\":" << sentinel_wait << "}\n";
        terminal = job_wait == WAIT_OBJECT_0 && root_wait == WAIT_OBJECT_0 &&
                   descendant_wait == WAIT_OBJECT_0 && sentinel_wait == WAIT_OBJECT_0 &&
                   Clock::now() < deadline;
        print_accounting(name, "after_observation_accounting", outer.value);
        return terminal;
    }

    void retain_after_refusal() const {
        require(!terminal, "refused operation published terminal success");
        for (const auto* process : {&root, &descendant, &sentinel}) {
            DWORD flags = 0;
            checked(GetHandleInformation(process->process.value, &flags), "retained process handle");
            require(!process->signaled(), "negative control was no longer live");
        }
        DWORD flags = 0;
        checked(GetHandleInformation(outer.value, &flags), "retained job owner");
        require(WaitForSingleObject(outer.value, 0) == WAIT_TIMEOUT,
                "refused operation acquired a terminal job");
    }

    void cleanup() noexcept {
        if (cleaned) return;
        cleaned = true;
        if (outer.value) TerminateJobObject(outer.value, 94);
        bool all_known_native = true;
        for (const auto* process : {&root, &descendant, &sentinel}) {
            if (process->process.value && !process->signaled() &&
                wait_until(process->process.value, cleanup_deadline) != WAIT_OBJECT_0) {
                all_known_native = false;
            }
        }
        cleanup_failed = cleanup_failed || !all_known_native;
        std::cout << "{\"case\":\"" << name << "\",\"stage\":\"test_cleanup\","
                  << "\"all_tracked_native_terminal\":" << (all_known_native ? "true" : "false")
                  << ",\"does_not_change_operation_result\":true}\n";
    }

    ~Cohort() {
        cleanup();
        std::error_code error;
        std::filesystem::remove_all(directory, error);
    }
};

static void positive(const char* name, bool nested) {
    Cohort cohort(name, nested);
    const auto deadline = Clock::now() + std::chrono::milliseconds(5000);
    require(cohort.arm(deadline), "time-limit mechanism refused the fresh private job");
    require(cohort.observe(deadline), "job signal did not establish all observed native terminations");
    require(cohort.root.exit_code() == ERROR_NOT_ENOUGH_QUOTA &&
                cohort.descendant.exit_code() == ERROR_NOT_ENOUGH_QUOTA &&
                cohort.sentinel.exit_code() == ERROR_NOT_ENOUGH_QUOTA,
            "a known process lacks the documented time-limit exit status");
    const DWORD first_signal = WaitForSingleObject(cohort.outer.value, 0);
    require(first_signal == WAIT_OBJECT_0, "job terminal signal was not retained");
    auto rejected = spawn(L"--idle", {}, false);
    SetLastError(ERROR_SUCCESS);
    const BOOL associated = AssignProcessToJobObject(cohort.outer.value, rejected.process.value);
    const DWORD error = GetLastError();
    require(associated == FALSE, "exhausted time limit accepted a new process");
    require(wait_until(rejected.process.value, deadline) == WAIT_OBJECT_0,
            "rejected process lacked a native terminal observation within the same deadline");
    require(WaitForSingleObject(cohort.outer.value, 0) == WAIT_OBJECT_0,
            "rejected assignment changed the terminal signal");
    std::cout << "{\"case\":\"" << name << "\",\"stage\":\"accepted\",\"root_exit\":"
              << cohort.root.exit_code() << ",\"descendant_exit\":" << cohort.descendant.exit_code()
              << ",\"sentinel_exit\":" << cohort.sentinel.exit_code()
              << ",\"assignment_error\":" << error << ",\"rejected_exit\":" << rejected.exit_code()
              << ",\"original_deadline_renewed\":false}\n";
}

static void expired_deadline() {
    Cohort cohort("expired_deadline", false);
    const auto previous = limits_of(cohort.outer.value);
    const auto original_deadline = Clock::now() + std::chrono::milliseconds(5000);
    const DWORD native_wait = wait_until(cohort.outer.value, original_deadline);
    require(native_wait == WAIT_TIMEOUT, "unarmed native timeout control was not a timeout");
    require(!cohort.arm(original_deadline), "expired operation changed job limits");
    require(!cohort.observe(original_deadline), "expired observation claimed native completion");
    require(same_limits(previous, limits_of(cohort.outer.value)), "refusal changed original limits");
    cohort.retain_after_refusal();
    std::cout << "{\"case\":\"expired_deadline\",\"stage\":\"refused_and_retained\","
              << "\"original_native_wait\":" << native_wait
              << ",\"original_deadline_renewed\":false}\n";
}

static void existing_time_limit() {
    Cohort cohort("existing_time_limit", false);
    auto previous = limits_of(cohort.outer.value);
    previous.BasicLimitInformation.LimitFlags |= JOB_OBJECT_LIMIT_JOB_TIME;
    previous.BasicLimitInformation.PerJobUserTimeLimit.QuadPart = 1200000000LL;
    checked(SetInformationJobObject(cohort.outer.value, JobObjectExtendedLimitInformation,
                                    &previous, static_cast<DWORD>(sizeof(previous))), "configure original time-limit control");
    previous = limits_of(cohort.outer.value);
    require(!cohort.arm(Clock::now() + std::chrono::milliseconds(5000)),
            "mechanism overwrote an existing resource limit");
    require(same_limits(previous, limits_of(cohort.outer.value)), "existing resource limits changed");
    cohort.retain_after_refusal();
    std::cout << "{\"case\":\"existing_time_limit\",\"stage\":\"refused_and_retained\"}\n";
}

int wmain(int argc, wchar_t** argv) {
    try {
        if (argc == 2 && std::wstring(argv[1]) == L"--idle") {
            Sleep(INFINITE);
            return 95;
        }
        if (argc == 2 && std::wstring(argv[1]) == L"--sentinel") {
            volatile unsigned long counter = 0;
            for (;;) counter = counter + 1;
        }
        if (argc == 3 && std::wstring(argv[1]) == L"--root") {
            const std::filesystem::path directory(argv[2]);
            auto descendant = spawn(L"--idle", {}, true);
            publish_record(directory / L"descendant.record", descendant.pid, descendant.creation);
            Sleep(INFINITE);
            return 96;
        }
        require(argc == 1, "unexpected diagnostic arguments");
        std::cout.setf(std::ios::unitbuf);
        BOOL in_job = FALSE;
        checked(IsProcessInJob(GetCurrentProcess(), nullptr, &in_job), "parent job observation");
        std::cout << "{\"schema\":\"ci22661-job-terminal-contract-v1\",\"parent_already_in_job\":"
                  << (in_job ? "true" : "false") << ",\"production_admission\":false}\n";
        positive("standalone_job", false);
        positive("nested_descendant_job", true);
        expired_deadline();
        existing_time_limit();
        require(!cleanup_failed, "one or more known native owners remain unresolved");
        std::cout << "{\"complete\":true,\"cases\":4,\"production_admission\":false}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "job-terminal-contract failure: " << error.what() << "\n";
        return 1;
    }
}
