import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from version import VERSION,REPOSITORY
from update_client import ALLOWED_FILES
from release_notes import current_notes
release_notes = current_notes()  # Refuse to publish a version without user-facing notes.
out=ROOT/'dist'/'app'
out.mkdir(parents=True,exist_ok=True)
for source,name in [('task_app.py','LeiXiaoYiAssistant'),('run_daily.py','automation')]:
    args=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--uac-admin','--name',name,'--paths',str(ROOT/'src'),'--distpath',str(out),'--workpath',str(ROOT/'build'/name),'--specpath',str(ROOT/'build'),'--icon',str(ROOT/'src'/'app.ico'),str(ROOT/'src'/source)]
    subprocess.run(args,cwd=ROOT,check=True)
for name in ['task_manager.ps1','install_task.ps1','app.ico','updater.ps1']:
    shutil.copy2(ROOT/'src'/name,out/name)
(out/'VERSION').write_text(VERSION,encoding='utf-8')
asset=f'LeiXiaoYiAssistant-{VERSION}-windows-x64.zip'
archive=ROOT/'dist'/asset
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as bundle:
    for name in sorted(ALLOWED_FILES):
        bundle.write(out/name,name)
manifest={'version':VERSION,'tag':'v'+VERSION,'url':f'https://github.com/{REPOSITORY}/releases/download/v{VERSION}/{asset}','sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}
(ROOT/'dist'/'update.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
(ROOT/'dist'/'release-notes.md').write_text(release_notes,encoding='utf-8')
print(archive)
