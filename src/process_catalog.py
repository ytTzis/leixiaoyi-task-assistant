"""Local application/window metadata and file icons for the process picker."""
import ctypes
from ctypes import wintypes
import struct
import zlib
import win32gui
import win32process
from app_config import process_executable
from game_guard import list_processes
from game_settings import OWN_PROGRAMS

def visible_windows():
    result=[]
    dwm=ctypes.WinDLL('dwmapi')
    dwm.DwmGetWindowAttribute.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
    def collect(hwnd,_):
        try:
            if not win32gui.IsWindowVisible(hwnd): return
            if win32gui.GetWindowLong(hwnd,-20)&0x80: return  # Tool windows.
            title=win32gui.GetWindowText(hwnd).strip()
            if not title: return
            cloaked=wintypes.DWORD()
            if dwm.DwmGetWindowAttribute(hwnd,14,ctypes.byref(cloaked),ctypes.sizeof(cloaked))==0 and cloaked.value:
                return
            _,pid=win32process.GetWindowThreadProcessId(hwnd)
            result.append({'pid':pid,'hwnd':hwnd,'title':title})
        except win32gui.error:
            pass  # A window can disappear during enumeration.
    win32gui.EnumWindows(collect,None)
    return result

def group_applications(processes,windows):
    by_pid={}
    for window in windows:
        by_pid.setdefault(window['pid'],window)
    grouped={}
    for process in processes:
        name=process['name']
        key=name.casefold()
        if not key.endswith('.exe') or key in OWN_PROGRAMS or key.startswith('雷小伊任务助手'):
            continue
        item=grouped.setdefault(key,{'name':name,'pids':[],'title':'','has_window':False,'icon_pid':process['pid']})
        item['pids'].append(process['pid'])
        window=by_pid.get(process['pid'])
        if window and not item['has_window']:
            item.update(title=window['title'],has_window=True,icon_pid=process['pid'])
    return sorted(grouped.values(),key=lambda a:(not a['has_window'],(a['title'] or a['name']).casefold()))

def application_catalog():
    return group_applications(list_processes(),visible_windows())

def filter_applications(items,query='',include_background=False):
    query=query.strip().casefold()
    return [item for item in items if (include_background or item['has_window']) and
            (not query or query in item['name'].casefold() or query in item['title'].casefold())]

def rgb_png(width,height,rgb):
    if len(rgb)!=width*height*3: raise ValueError('Invalid RGB image size')
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    rows=b''.join(b'\0'+rgb[y*width*3:(y+1)*width*3] for y in range(height))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')

def icon_png_for_process(pid,size=24):
    path=process_executable(pid)
    if path is None: return None
    icons=[]
    dc=bitmap=old=None
    gdi=ctypes.WinDLL('gdi32',use_last_error=True)
    gdi.CreateCompatibleDC.argtypes=[wintypes.HDC]
    gdi.CreateCompatibleDC.restype=wintypes.HDC
    gdi.CreateDIBSection.argtypes=[wintypes.HDC,ctypes.c_void_p,wintypes.UINT,ctypes.POINTER(ctypes.c_void_p),wintypes.HANDLE,wintypes.DWORD]
    gdi.CreateDIBSection.restype=wintypes.HBITMAP
    gdi.SelectObject.argtypes=[wintypes.HDC,wintypes.HANDLE]
    gdi.SelectObject.restype=wintypes.HANDLE
    gdi.DeleteObject.argtypes=[wintypes.HANDLE]
    gdi.DeleteDC.argtypes=[wintypes.HDC]
    class Header(ctypes.Structure):
        _fields_=[('size',wintypes.DWORD),('width',wintypes.LONG),('height',wintypes.LONG),('planes',wintypes.WORD),('bits',wintypes.WORD),('compression',wintypes.DWORD),('image_size',wintypes.DWORD),('x',wintypes.LONG),('y',wintypes.LONG),('used',wintypes.DWORD),('important',wintypes.DWORD)]
    class BitmapInfo(ctypes.Structure):
        _fields_=[('header',Header),('colors',wintypes.DWORD*1)]
    try:
        large,small=win32gui.ExtractIconEx(str(path),0,1)
        icons=list(dict.fromkeys(large+small))
        if not icons: return None
        dc=gdi.CreateCompatibleDC(None)
        if not dc: return None
        info=BitmapInfo()
        info.header=Header(ctypes.sizeof(Header),size,-size,1,32,0,size*size*4,0,0,0,0)
        pixels=ctypes.c_void_p()
        bitmap=gdi.CreateDIBSection(dc,ctypes.byref(info),0,ctypes.byref(pixels),None,0)
        if not bitmap or not pixels.value: return None
        old=gdi.SelectObject(dc,bitmap)
        ctypes.memset(pixels,255,size*size*4)
        win32gui.DrawIconEx(dc,0,0,icons[0],size,size,0,None,3)
        bgra=ctypes.string_at(pixels,size*size*4)
        rgb=bytearray(size*size*3)
        rgb[0::3]=bgra[2::4]
        rgb[1::3]=bgra[1::4]
        rgb[2::3]=bgra[0::4]
        return rgb_png(size,size,bytes(rgb))
    except (win32gui.error,OSError):
        return None
    finally:
        if old and dc: gdi.SelectObject(dc,old)
        if bitmap: gdi.DeleteObject(bitmap)
        if dc: gdi.DeleteDC(dc)
        for icon in icons: win32gui.DestroyIcon(icon)
