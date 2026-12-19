import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from update_client import ALLOWED_FILES

@unittest.skipUnless(os.name=='nt','Windows installer test')
class InstallerTests(unittest.TestCase):
    def apply(self,fail=False):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            stage=root/'.updates'/'2.0.0'/'stage'
            stage.mkdir(parents=True)
            for name in ALLOWED_FILES:
                (root/name).write_text('old-'+name,encoding='utf-8')
                (stage/name).write_text('new-'+name,encoding='utf-8')
            settings=root/'app_settings.json'
            settings.write_text('user settings',encoding='utf-8')
            worker=Path(__file__).resolve().parents[1]/'src'/'updater.ps1'
            wrapper=root/'test-wrapper.ps1'
            text="param([string]$Root,[string]$Stage,[string]$Worker)\n$ErrorActionPreference='Stop'\nfunction global:Get-ScheduledTask { param($TaskName,$ErrorAction); return $null }\n"
            if fail:
                text+="function global:Copy-Item { param($LiteralPath,$Destination,[switch]$Force); if ($LiteralPath -eq (Join-Path $Stage 'automation.exe')) { throw 'Simulated locked file' }; Microsoft.PowerShell.Management\\Copy-Item -LiteralPath $LiteralPath -Destination $Destination -Force:$Force }\n"
            text+='& $Worker -Root $Root -Stage $Stage -NoRestart\n'
            wrapper.write_text(text,encoding='utf-8-sig')
            result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',str(wrapper),'-Root',str(root),'-Stage',str(stage),'-Worker',str(worker)],capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr.decode(errors='replace'))
            self.assertEqual(settings.read_text(encoding='utf-8'),'user settings')
            for name in ALLOWED_FILES:
                self.assertEqual((root/name).read_text(encoding='utf-8'),('old-' if fail else 'new-')+name)
            self.assertIn('Simulated locked file' if fail else 'Update installed',(root/'update.log').read_text(encoding='utf-8-sig'))

    def test_success_keeps_user_configuration(self): self.apply()
    def test_copy_failure_restores_old_files(self): self.apply(fail=True)

if __name__=='__main__': unittest.main()
