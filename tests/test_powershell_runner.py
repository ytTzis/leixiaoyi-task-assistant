import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from powershell_runner import task_call

@unittest.skipUnless(os.name=='nt','Windows PowerShell integration')
class PowerShellTests(unittest.TestCase):
    def test_downloaded_script_restricted_parent_and_chinese_output(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)/"中文 & space ' folder"
            folder.mkdir()
            script=folder/'task.ps1'
            script.write_text("param($Action,$Time)\n@{ok=$true; message='中文状态正常'; action=$Action; time=$Time; policy=$env:PSExecutionPolicyPreference} | ConvertTo-Json -Compress\n",encoding='utf-8-sig')
            Path(str(script)+':Zone.Identifier').write_text('[ZoneTransfer]\nZoneId=3\n',encoding='ascii')
            command,env=task_call(script,'status','00:10',engine='powershell.exe')
            env['PSExecutionPolicyPreference']='Restricted'
            result=subprocess.run(command,env=env,capture_output=True,encoding='utf-8-sig',timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue(result.stdout,repr(result.stderr))
            data=json.loads(result.stdout)
            self.assertEqual(data['message'],'中文状态正常')
            self.assertEqual(data['policy'],'Bypass')
            self.assertEqual(data['time'],'00:10')
            self.assertEqual(env['PSExecutionPolicyPreference'],'Restricted')

    def test_helper_path_is_passed_as_data_not_interpolated_code(self):
        path=r"C:\用户\a'; Write-Output 'unexpected.ps1"
        command,env=task_call(path,'status',engine='powershell.exe')
        self.assertNotIn(path,command[-1])
        self.assertEqual(env['LXY_TASK_SCRIPT'],path)
        self.assertIn('-ExecutionPolicy',command)

if __name__=='__main__': unittest.main()
