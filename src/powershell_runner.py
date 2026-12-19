"""Invoke only this app's helper with per-process policy and UTF-8 output."""
import os
from pathlib import Path
import subprocess

def task_call(script,action,daily_time='00:10',engine=None):
    pwsh=Path(r'C:\Program Files\PowerShell\7\pwsh.exe')
    program=engine or (str(pwsh) if pwsh.is_file() else 'powershell.exe')
    command=[program,'-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-Command',
             "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false); $OutputEncoding = [Console]::OutputEncoding; & $env:LXY_TASK_SCRIPT -Action $env:LXY_TASK_ACTION -Time $env:LXY_TASK_TIME"]
    env=dict(os.environ,LXY_TASK_SCRIPT=str(script),LXY_TASK_ACTION=action,LXY_TASK_TIME=daily_time)
    # A PS7 parent can otherwise make Windows PowerShell load incompatible modules.
    env.pop('PSModulePath',None)
    return command,env
