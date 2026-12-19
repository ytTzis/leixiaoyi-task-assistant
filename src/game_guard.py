"""Read process names only; never open or alter the game's memory."""
import ctypes
from ctypes import wintypes
import logging
import time

GAME_NAMES = frozenset({
    'deltaforceclient.exe',
    'deltaforceclient-win64-shipping.exe',
    'leagueclient.exe',
    'leagueclientux.exe',
    'leagueclientuxrender.exe',
    'league of legends.exe',
    'valorant.exe',
    'valorant-win64-shipping.exe',
    '无畏契约登录器.exe',
})
POLL_SECONDS = 10
CLEAR_SECONDS = 30

class ProcessEntry(ctypes.Structure):
    _fields_ = [
        ('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
        ('th32ProcessID', wintypes.DWORD), ('th32DefaultHeapID', ctypes.c_size_t),
        ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
        ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', wintypes.LONG),
        ('dwFlags', wintypes.DWORD), ('szExeFile', wintypes.WCHAR * 260),
    ]

def running_games():
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    api.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    api.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
    api.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = api.CreateToolhelp32Snapshot(2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        entry = ProcessEntry()
        entry.dwSize = ctypes.sizeof(entry)
        if not api.Process32FirstW(snapshot, ctypes.byref(entry)):
            raise ctypes.WinError(ctypes.get_last_error())
        matches = []
        while True:
            if entry.szExeFile.casefold() in GAME_NAMES:
                matches.append(entry.szExeFile)
            if not api.Process32NextW(snapshot, ctypes.byref(entry)):
                error = ctypes.get_last_error()
                if error != 18:  # ERROR_NO_MORE_FILES
                    raise ctypes.WinError(error)
                break
        return matches
    finally:
        api.CloseHandle(snapshot)

def wait_until_game_exits():
    """Return time spent waiting; require a stable exit after a game is seen."""
    started = time.monotonic()
    waiting = False
    clear_since = None
    while True:
        games = running_games()  # Fail closed if process enumeration fails.
        now = time.monotonic()
        if games:
            if not waiting:
                logging.info('Protected game detected; automation deferred: %s', ', '.join(games))
            waiting = True
            clear_since = None
        elif not waiting:
            return 0
        elif clear_since is None:
            clear_since = now
            logging.info('All protected games exited; confirming exit for %s seconds', CLEAR_SECONDS)
        elif now - clear_since >= CLEAR_SECONDS:
            logging.info('All protected games exit confirmed; resuming automation')
            return time.monotonic() - started
        time.sleep(POLL_SECONDS)
