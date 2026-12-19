import os, sys, time, re, logging, subprocess, msvcrt
from pathlib import Path
from game_guard import wait_until_game_exits, running_games
from app_config import load_executable, process_executable, ROOT
BASE = ROOT
V = BASE / 'vendor'
sys.path[:0] = [str(V), str(V/'win32'), str(V/'win32/lib'), str(V/'Pythonwin')]
_dll = os.add_dll_directory(str(V/'pywin32_system32')) if (V/'pywin32_system32').is_dir() else None
from pywinauto import Desktop
from pywinauto.keyboard import send_keys
import win32gui
import win32api
import win32con
import win32process
import ctypes
from ctypes import wintypes
EXE = load_executable()
TITLE = '雷小伊 脱机版 2.0.9'
TARGET_DISPLAY = r'\\.\DISPLAY2'
FALLBACK_DISPLAY = r'\\.\DISPLAY1'
_selected_monitor = None
DATA_READY_MESSAGES = ('游戏数据已全部更新完毕', '数据无需更新')
DATA_READY_TIMEOUT = 30 * 60
logging.basicConfig(filename=BASE/'daily.log', level=logging.INFO,
                    format='%(asctime)s %(levelname)s %(message)s', encoding='utf-8')

def windows():
    return [w for w in Desktop(backend='win32').windows() if is_main_window(w)]

def is_main_window(w):
    title = w.window_text()
    if '雷小伊' not in title or '脱机' not in title or 'GDI+' in title:
        return False
    path = process_executable(w.process_id())
    return path is not None and str(path).casefold() == str(EXE).casefold()

def wait_for(fn, seconds, message, interval=2):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        end += wait_until_game_exits()
        value = fn()
        if value:
            return value
        time.sleep(interval)
    raise TimeoutError(message)

def controls(w):
    return w.descendants()

def button(w, text):
    candidates = [c for c in controls(w) if c.class_name() == 'Button'
                  and c.window_text() == text and c.is_visible() and c.is_enabled()]
    if len(candidates) != 1:
        raise RuntimeError(f'{text}: expected one available button, found {len(candidates)}')
    return candidates[0]

def log_control(w):
    edits = [c for c in controls(w) if c.class_name() == 'Edit'
             and re.search(r'\[\d{2}:\d{2}:\d{2}\]', c.window_text())]
    if not edits:
        return None
    return max(edits, key=lambda c: c.rectangle().top)

def fresh_text(c, baseline):
    text = c.window_text()
    return text[len(baseline):] if text.startswith(baseline) else text

def login_ready(w):
    log = log_control(w)
    if log is None or not any(message in log.window_text() for message in DATA_READY_MESSAGES):
        return None
    try:
        button(w, '登录')  # The button must be visible and enabled as well.
        win32gui.SendMessageTimeout(w.handle, win32con.WM_NULL, 0, 0,
                                    win32con.SMTO_ABORTIFHUNG, 1000)
    except (RuntimeError, win32gui.error):
        return None
    return log

def wait_for_login_ready(w):
    return wait_for(lambda: login_ready(w), DATA_READY_TIMEOUT,
                    'Game data did not become ready within 30 minutes; login not clicked')

def monitor_is_powered_off(monitor):
    # DDC/CI is optional. Unsupported power queries leave availability unchanged.
    class PhysicalMonitor(ctypes.Structure):
        _fields_ = [('handle', wintypes.HANDLE), ('description', wintypes.WCHAR*128)]
    api = ctypes.WinDLL('dxva2', use_last_error=True)
    count_fn = api.GetNumberOfPhysicalMonitorsFromHMONITOR
    count_fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    list_fn = api.GetPhysicalMonitorsFromHMONITOR
    list_fn.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(PhysicalMonitor)]
    query_fn = api.GetVCPFeatureAndVCPFeatureReply
    query_fn.argtypes = [wintypes.HANDLE, wintypes.BYTE, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
    destroy_fn = api.DestroyPhysicalMonitors
    destroy_fn.argtypes = [wintypes.DWORD, ctypes.POINTER(PhysicalMonitor)]
    count = wintypes.DWORD()
    if not count_fn(int(monitor), ctypes.byref(count)) or not count.value:
        return False
    physical = (PhysicalMonitor*count.value)()
    if not list_fn(int(monitor), count.value, physical):
        return False
    try:
        states = []
        for item in physical:
            current, maximum, kind = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
            if not query_fn(item.handle, 0xD6, ctypes.byref(kind), ctypes.byref(current), ctypes.byref(maximum)):
                return False
            states.append(current.value)
        return all(state in (2, 3, 4, 5) for state in states)
    finally:
        destroy_fn(count.value, physical)

def target_monitor():
    global _selected_monitor
    if _selected_monitor is not None:
        return _selected_monitor
    available = []
    for monitor, _, _ in win32api.EnumDisplayMonitors():
        info = win32api.GetMonitorInfo(monitor)
        available.append(info)
        if info['Device'] == TARGET_DISPLAY and not monitor_is_powered_off(monitor):
            _selected_monitor = info
            logging.info('Selected display 2')
            return _selected_monitor
    fallback = next((info for info in available if info['Device'] == FALLBACK_DISPLAY), None)
    if fallback is None:
        fallback = next((info for info in available if info['Flags'] & 1), None)
    if fallback is None:
        raise RuntimeError('No available monitor')
    _selected_monitor = fallback
    logging.info('Display 2 unavailable or powered off; selected %s', fallback['Device'])
    return _selected_monitor

def place_on_display_2(w):
    wait_until_game_exits()
    left, top, right, bottom = target_monitor()['Work']
    r = w.rectangle()
    x = left + max(0, (right-left-r.width())//2)
    y = top + max(0, (bottom-top-r.height())//2)
    win32gui.SetWindowPos(w.handle, 0, x, y, 0, 0,
                         win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)
    device = win32api.GetMonitorInfo(win32api.MonitorFromWindow(w.handle, 2))['Device']
    if device != target_monitor()['Device']:
        raise RuntimeError('Window could not be placed on selected display')
    logging.info('Window placed on %s: %s at %s', device, w.window_text(), w.rectangle())

def click_at(x, y):
    wait_until_game_exits()
    # Cursor coordinates cover the entire virtual desktop, including negative X.
    win32api.SetCursorPos((x, y))
    time.sleep(0.15)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    time.sleep(0.15)

def click_on_screen(c):
    wait_until_game_exits()
    c.set_focus()
    r = c.rectangle()
    click_at((r.left+r.right)//2, (r.top+r.bottom)//2)

def launch_hidden():
    left, top, right, bottom = target_monitor()['Work']
    startup = win32process.STARTUPINFO()
    startup.dwFlags = win32con.STARTF_USESHOWWINDOW | win32con.STARTF_USEPOSITION
    startup.wShowWindow = win32con.SW_HIDE
    startup.dwX = left + max(0, (right-left-860)//2)
    startup.dwY = top + max(0, (bottom-top-640)//2)
    process, thread, pid, _ = win32process.CreateProcess(
        str(EXE), subprocess.list2cmdline([str(EXE)]), None, None, False,
        0, None, str(EXE.parent), startup)
    thread.Close()
    process.Close()
    logging.info('Hidden launch requested on %s; process %s', target_monitor()['Device'], pid)

def reveal_on_target(w):
    place_on_display_2(w)
    if not w.is_visible():
        wait_until_game_exits()
        win32gui.ShowWindow(w.handle, win32con.SW_SHOWNOACTIVATE)
        logging.info('Window shown after positioning: %s', w.window_text())

def startup_window():
    for popup in Desktop(backend='win32').windows(visible_only=False):
        if popup.window_text().strip() == '提示':
            texts = '\n'.join(c.window_text() for c in popup.descendants())
            if '更新说明' in texts and '旧版本已无法使用' in texts:
                reveal_on_target(popup)
                click_on_screen(button(popup, '取消'))
                logging.info('Optional update prompt cancelled')
        if popup.window_text().strip() in ('信息：', '信息:', '信息'):
            logging.info('Startup information window detected')
            texts = '\n'.join(c.window_text() for c in popup.descendants())
            if '欢迎' in texts and '每周日常已更新' in texts:
                reveal_on_target(popup)
                logging.info('Confirming startup information')
                click_on_screen(button(popup, '确定'))
                logging.info('Startup information confirmed')
    for w in Desktop(backend='win32').windows(visible_only=False):
        if not is_main_window(w):
            continue
        # Move the owner while hidden, before its modal dialogs can center on it.
        if win32api.GetMonitorInfo(win32api.MonitorFromWindow(w.handle, 2))['Device'] != target_monitor()['Device']:
            place_on_display_2(w)
        if w.is_enabled():
            reveal_on_target(w)
            return w
    return None

def main():
    lock = open(BASE/'run.lock', 'a+b')
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        logging.info('Another automation is running; skipped')
        return
    if '--probe' in sys.argv:
        ws = windows()
        if not ws:
            raise RuntimeError('No target window available for inspection')
        for w in ws:
            if not any(c.class_name() == 'Button' and c.window_text() == '开始' for c in controls(w)):
                raise RuntimeError('Start button missing')
            if log_control(w) is None:
                raise RuntimeError('Cannot locate progress log')
        print(f'PASS: {len(ws)} target windows; start buttons and progress logs readable')
        return
    if '--check-game' in sys.argv:
        print({'running_games': running_games()})
        return
    wait_until_game_exits()
    if windows():
        raise RuntimeError('Software is already open; skipped to avoid interfering with another run')
    if not EXE.is_file():
        raise FileNotFoundError(EXE)
    target_monitor()
    logging.info('Launching software')
    wait_until_game_exits()
    launch_hidden()
    logging.info('Process launched; waiting for startup information')
    w = wait_for(startup_window, 120, 'Window did not appear', interval=0.05)
    place_on_display_2(w)
    logging.info('Waiting for game data update completion or no-update confirmation')
    log = wait_for_login_ready(w)
    logging.info('Game data ready and login button available; selecting account')
    accounts = [c for c in controls(w) if c.class_name() == 'ComboBox' and c.is_visible()]
    if len(accounts) != 1:
        raise RuntimeError('Cannot uniquely locate the saved account dropdown')
    account = accounts[0]
    wait_until_game_exits()
    account.set_focus()
    account.send_message(0x014F, 1, 0)  # CB_SHOWDROPDOWN
    time.sleep(0.5)
    r = account.rectangle()
    click_at(r.left+20, r.bottom+8)
    time.sleep(1)
    if account.selected_index() != 0:
        raise RuntimeError('No saved account was selected')
    logging.info('First saved account selected')
    log = wait_for_login_ready(w)
    baseline = log.window_text()
    wait_until_game_exits()
    button(w, '登录').click()
    logging.info('Login clicked')
    wait_for(lambda: '登录成功' in fresh_text(log, baseline), 180, 'Login was not confirmed')
    logging.info('Login success confirmed')
    wait_until_game_exits()
    button(w, '开始').click()
    logging.info('Success: Start clicked; automation exiting and software left running')
    return

if __name__ == '__main__':
    try:
        main()
    except Exception:
        logging.exception('Automation failed; software left open for inspection')
        raise
