"""Shared, local settings for the task manager and scheduled automation."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
SETTINGS_FILE = ROOT/'app_settings.json'
DEFAULT_EXECUTABLE = ROOT/'雷小伊脱机日常.exe'

def load_executable(settings_file=None):
    file = Path(settings_file) if settings_file is not None else SETTINGS_FILE
    if not file.exists():
        return DEFAULT_EXECUTABLE
    data = json.loads(file.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict):
        raise ValueError('软件位置配置无效，请在“软件位置”窗口重新保存。')
    value = data.get('executable_path',str(DEFAULT_EXECUTABLE))
    if not isinstance(value, str) or not value.strip():
        raise ValueError('软件位置配置无效，请在“软件位置”窗口重新保存。')
    return Path(value)

def validate_executable(value):
    value = os.path.expandvars(str(value).strip().strip('"'))
    path = Path(value)
    if not path.is_absolute():
        raise ValueError('请选择雷小伊 EXE 文件的完整路径。')
    if path.suffix.casefold() != '.exe' or not path.is_file():
        raise ValueError('找不到这个 EXE 文件，请重新浏览并选择。')
    if path.name.casefold().startswith('雷小伊任务助手') or path.name.casefold() in ('leixiaoyiassistant.exe','automation.exe'):
        raise ValueError('请选择雷小伊脱机日常程序，不要选择任务助手本身。')
    return path.resolve()

def save_executable(value, settings_file=None):
    path = validate_executable(value)
    file = Path(settings_file) if settings_file is not None else SETTINGS_FILE
    try:
        data = json.loads(file.read_text(encoding='utf-8-sig')) if file.exists() else {}
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    data['executable_path'] = str(path)
    data['version'] = 1
    write_settings(data,file)
    return path

def write_settings(data,settings_file=None):
    file = Path(settings_file) if settings_file is not None else SETTINGS_FILE
    temporary = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=file.parent, prefix='app-settings-', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, file)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def process_executable(pid):
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    api.OpenProcess.restype = wintypes.HANDLE
    api.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = api.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        count = wintypes.DWORD(len(buffer))
        if api.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(count)):
            return Path(buffer.value)
        return None
    finally:
        api.CloseHandle(handle)
