import os
from pathlib import Path
import struct
import sys
import unittest
import zlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from process_catalog import group_applications,filter_applications,rgb_png,icon_png_for_process

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.items=group_applications([
            {'name':'BackgroundSvc.exe','pid':1},
            {'name':'Game.exe','pid':2},{'name':'GAME.EXE','pid':3},
            {'name':'LeiXiaoYiAssistant.exe','pid':4},
            {'name':'automation.exe','pid':5},
        ],[{'pid':3,'hwnd':100,'title':'我的游戏窗口'},{'pid':4,'hwnd':101,'title':'任务助手'}])

    def test_default_only_shows_window_apps_and_merges_processes(self):
        items=filter_applications(self.items)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]['title'],'我的游戏窗口')
        self.assertEqual(items[0]['pids'],[2,3])
        self.assertEqual(items[0]['icon_pid'],3)

    def test_background_requires_explicit_option(self):
        self.assertEqual(len(filter_applications(self.items,include_background=True)),2)
        self.assertEqual(filter_applications(self.items,'background'),[])
        self.assertEqual(len(filter_applications(self.items,'background',True)),1)

    def test_search_matches_window_name_and_exe(self):
        self.assertEqual(len(filter_applications(self.items,'游戏')),1)
        self.assertEqual(len(filter_applications(self.items,'GAME.exe')),1)
        self.assertEqual(filter_applications(self.items,'nonexistent'),[])

    def test_rgb_png_has_correct_pixels_and_size(self):
        pixels=b'\xff\x00\x00\x00\xff\x00'
        png=rgb_png(2,1,pixels)
        self.assertTrue(png.startswith(b'\x89PNG\r\n\x1a\n'))
        self.assertEqual(struct.unpack('>II',png[16:24]),(2,1))
        offset=8
        compressed=b''
        while offset<len(png):
            size=struct.unpack('>I',png[offset:offset+4])[0]
            kind=png[offset+4:offset+8]
            data=png[offset+8:offset+8+size]
            if kind==b'IDAT':compressed+=data
            offset+=size+12
        self.assertEqual(zlib.decompress(compressed),b'\0'+pixels)

    @unittest.skipUnless(os.name=='nt','Native Windows icon extraction')
    def test_current_process_icon_can_be_read(self):
        png=icon_png_for_process(os.getpid())
        self.assertIsNotNone(png)
        self.assertTrue(png.startswith(b'\x89PNG\r\n\x1a\n'))

if __name__=='__main__':unittest.main()
