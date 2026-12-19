import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import update_client as update

def package(extra=None):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w') as archive:
        for name in update.ALLOWED_FILES:
            archive.writestr(name,'2.0.0' if name=='VERSION' else 'test contents')
        if extra:
            archive.writestr(extra,'unexpected')
    return stream.getvalue()

class UpdatesTests(unittest.TestCase):
    def test_update_check_preserves_chinese_release_notes(self):
        base='https://github.com/'+update.REPOSITORY+'/releases/download/v2.0.0/'
        notes='新增更新日志\n修复启动问题，保留用户设置。'
        release={'tag_name':'v2.0.0','body':notes,'assets':[
            {'name':'update.json','browser_download_url':base+'update.json'},
            {'name':'package.zip','browser_download_url':base+'package.zip'}]}
        manifest={'version':'2.0.0','tag':'v2.0.0','url':base+'package.zip','sha256':'a'*64}
        with patch.object(update,'request_json',side_effect=[release,manifest]):
            result=update.check_update()
            self.assertTrue(result['available'])
            self.assertEqual(result['notes'],notes)
        with patch.object(update,'VERSION','2.0.0'),patch.object(update,'request_json',return_value=release):
            result=update.check_update()
            self.assertFalse(result['available'])
            self.assertEqual(result['notes'],notes)

    def test_versions_and_trusted_repository(self):
        self.assertGreater(update.version_tuple('1.10.0'),update.version_tuple('1.9.0'))
        for value in ('../1.0.0','1.0.0-beta','latest'):
            with self.assertRaises(ValueError): update.version_tuple(value)
        for url in ('http://github.com/'+update.REPOSITORY+'/releases/download/v1/x','https://evil.example/x','https://github.com/other/project/releases/download/v1/x'):
            self.assertFalse(update.allowed_asset_url(url))

    def test_rejects_extra_or_traversal_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'package.zip'
            for extra in ('../app_settings.json','app_settings.json','evil.exe'):
                path.write_bytes(package(extra))
                with self.assertRaises(ValueError): update.extract_package(path,Path(directory)/'stage')
            self.assertFalse((Path(directory)/'stage').exists())

    def test_valid_package_preserves_user_settings(self):
        payload=package()
        info={'version':'2.0.0','url':'https://github.com/'+update.REPOSITORY+'/releases/download/v2.0.0/package.zip','sha256':hashlib.sha256(payload).hexdigest()}
        with tempfile.TemporaryDirectory() as directory,patch.object(update,'ROOT',Path(directory)),patch.object(update.urllib.request,'urlopen',return_value=io.BytesIO(payload)):
            settings=Path(directory)/'app_settings.json'
            settings.write_text('{"executable_path":"user choice"}',encoding='utf-8')
            stage=update.download_update(info)
            self.assertEqual({p.name for p in stage.iterdir()},update.ALLOWED_FILES)
            self.assertEqual(json.loads(settings.read_text())['executable_path'],'user choice')

    def test_checksum_failure_does_not_stage_or_change_app(self):
        info={'version':'2.0.0','url':'https://github.com/'+update.REPOSITORY+'/releases/download/v2.0.0/package.zip','sha256':'0'*64}
        with tempfile.TemporaryDirectory() as directory,patch.object(update,'ROOT',Path(directory)),patch.object(update.urllib.request,'urlopen',return_value=io.BytesIO(package())):
            app=Path(directory)/'LeiXiaoYiAssistant.exe'
            app.write_bytes(b'old app')
            with self.assertRaises(ValueError): update.download_update(info)
            self.assertEqual(app.read_bytes(),b'old app')
            self.assertFalse((Path(directory)/'.updates'/'2.0.0'/'stage').exists())

    def test_installer_launch_requests_a_fresh_frozen_instance(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            stage=root/'.updates'/'2.0.0'/'stage'
            stage.mkdir(parents=True)
            (root/'updater.ps1').write_text('# trusted helper',encoding='utf-8')
            with patch.object(update,'ROOT',root),patch.object(update.sys,'frozen',True,create=True),patch.object(update.subprocess,'Popen') as spawn:
                update.start_installer(stage)
                self.assertEqual(spawn.call_args.kwargs['env']['PYINSTALLER_RESET_ENVIRONMENT'],'1')

if __name__=='__main__': unittest.main()
