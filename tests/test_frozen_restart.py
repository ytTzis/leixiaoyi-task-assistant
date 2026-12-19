import ctypes
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

PROBE=r'''
import ctypes,json,os,subprocess,sys
from pathlib import Path
root=Path(sys.executable).parent
if '--child' in sys.argv:
    old=int(os.environ['LXY_OLD_PID'])
    k=ctypes.WinDLL('kernel32')
    k.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong]
    k.OpenProcess.restype=ctypes.c_void_p
    k.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_ulong]
    k.CloseHandle.argtypes=[ctypes.c_void_p]
    handle=k.OpenProcess(0x100000,False,old)
    parent_exited=not handle or k.WaitForSingleObject(handle,0)==0
    if handle:k.CloseHandle(handle)
    (root/'child.json').write_text(json.dumps({'pid':os.getpid(),'parent_exited':parent_exited,'temp':sys._MEIPASS,'runtime_exists':Path(sys._MEIPASS).exists()}))
else:
    (root/'parent.json').write_text(json.dumps({'pid':os.getpid(),'temp':sys._MEIPASS}))
    env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT='1',LXY_OLD_PID=str(os.getpid()),LXY_RESTART_EXE=sys.executable)
    env.pop('PSModulePath',None)
    subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-Command','Start-Sleep -Milliseconds 1800; & $env:LXY_RESTART_EXE --child'],env=env,creationflags=subprocess.CREATE_NO_WINDOW)
'''

@unittest.skipUnless(os.name=='nt' and importlib.util.find_spec('PyInstaller'),'Requires Windows and PyInstaller')
class FrozenRestartTests(unittest.TestCase):
    def test_new_frozen_process_outlives_old_parent_and_unpacks_again(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/'probe.py'
            source.write_text(PROBE,encoding='utf-8')
            built=subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--onefile','--windowed','--log-level','ERROR','--name','restart-probe','--distpath',str(root),'--workpath',str(root/'build'),'--specpath',str(root),str(source)],capture_output=True,timeout=120)
            self.assertEqual(built.returncode,0,built.stderr.decode(errors='replace'))
            app=subprocess.Popen([str(root/'restart-probe.exe')],creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(app.wait(timeout=30),0)
            deadline=time.monotonic()+30
            while not (root/'child.json').exists() and time.monotonic()<deadline:
                time.sleep(.1)
            self.assertTrue((root/'child.json').exists(),'Restarted frozen process did not reach Python')
            child=json.loads((root/'child.json').read_text())
            parent=json.loads((root/'parent.json').read_text())
            self.assertTrue(child['parent_exited'])
            self.assertTrue(child['runtime_exists'])
            self.assertNotEqual(child['temp'],parent['temp'])
            time.sleep(1)

if __name__=='__main__':unittest.main()
