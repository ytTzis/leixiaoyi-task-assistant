import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from app_config import load_executable, save_executable, validate_executable, DEFAULT_EXECUTABLE

class LocationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.exe = self.root/'雷小伊 测试 2.1.exe'
        self.exe.write_bytes(b'MZ')
        self.settings = self.root/'app_settings.json'

    def test_default_and_saved_unicode_path(self):
        self.assertEqual(load_executable(self.settings),DEFAULT_EXECUTABLE)
        save_executable('"'+str(self.exe)+'"',self.settings)
        self.assertEqual(load_executable(self.settings),self.exe.resolve())
        self.assertEqual(list(self.root.glob('*.tmp')),[])

    def test_invalid_file_does_not_overwrite_saved_selection(self):
        save_executable(str(self.exe),self.settings)
        for value in (str(self.root/'missing.exe'),str(self.root),'relative.exe'):
            with self.subTest(value=value),self.assertRaises(ValueError):
                save_executable(value,self.settings)
        self.assertEqual(load_executable(self.settings),self.exe.resolve())

    def test_preserves_unrelated_settings_and_repairs_malformed_json(self):
        self.settings.write_text(json.dumps({'other_setting':42}),encoding='utf-8')
        save_executable(str(self.exe),self.settings)
        self.assertEqual(json.loads(self.settings.read_text(encoding='utf-8'))['other_setting'],42)
        self.settings.write_text('{broken',encoding='utf-8')
        save_executable(str(self.exe),self.settings)
        self.assertEqual(load_executable(self.settings),self.exe.resolve())

    def test_cannot_choose_the_task_manager_as_target(self):
        helper = self.root/'雷小伊任务助手.exe'
        helper.write_bytes(b'MZ')
        with self.assertRaises(ValueError):
            validate_executable(str(helper))

if __name__=='__main__':
    unittest.main()
