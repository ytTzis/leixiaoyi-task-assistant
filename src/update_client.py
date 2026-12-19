"""Opt-in updates from this project's public GitHub Releases only."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
from urllib.parse import urlparse
import zipfile
from app_config import ROOT
from version import VERSION, REPOSITORY

ALLOWED_FILES = frozenset({'LeiXiaoYiAssistant.exe','automation.exe','task_manager.ps1','install_task.ps1','app.ico','updater.ps1','VERSION'})
MAX_DOWNLOAD = 180 * 1024 * 1024

def version_tuple(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d+\.\d+\.\d+',value):
        raise ValueError('版本格式不正确。')
    return tuple(map(int,value.split('.')))

def allowed_asset_url(url):
    p=urlparse(url)
    return p.scheme=='https' and p.hostname=='github.com' and p.path.startswith('/'+REPOSITORY+'/releases/download/') and not p.username and not p.password

def request_json(url):
    request=urllib.request.Request(url,headers={'User-Agent':'LeiXiaoYiAssistant/'+VERSION,'Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(request,timeout=20) as response:
        payload=response.read(1024*1024+1)
        if len(payload)>1024*1024:
            raise ValueError('更新信息过大。')
        return json.loads(payload)

def check_update():
    release=request_json('https://api.github.com/repos/'+REPOSITORY+'/releases/latest')
    if release.get('draft') or release.get('prerelease'):
        raise ValueError('没有可用的正式版本。')
    tag=release.get('tag_name','')
    target=tag.removeprefix('v')
    newer=version_tuple(target)>version_tuple(VERSION)
    assets={item['name']:item['browser_download_url'] for item in release.get('assets',[])}
    if not newer:
        return {'available':False,'version':target,'notes':release.get('body','')}
    manifest_url=assets.get('update.json','')
    if not allowed_asset_url(manifest_url):
        raise ValueError('发布版本缺少可信的更新清单。')
    manifest=request_json(manifest_url)
    if manifest.get('version')!=target or manifest.get('tag')!=tag:
        raise ValueError('版本信息不一致，已停止更新。')
    url=manifest.get('url','')
    if not allowed_asset_url(url) or url not in assets.values():
        raise ValueError('更新包不属于此项目的发布附件。')
    if not re.fullmatch(r'[a-fA-F0-9]{64}',manifest.get('sha256','')):
        raise ValueError('更新包缺少完整性校验。')
    return dict(manifest,available=True,notes=release.get('body',''))

def extract_package(archive,destination):
    destination=Path(destination)
    with zipfile.ZipFile(archive) as bundle:
        items=bundle.infolist()
        if len(items)!=len(ALLOWED_FILES) or {i.filename for i in items}!=ALLOWED_FILES:
            raise ValueError('更新包文件列表不符合预期。')
        if sum(item.file_size for item in items)>MAX_DOWNLOAD:
            raise ValueError('解压后文件过大。')
        for item in items:
            if item.is_dir() or item.file_size>MAX_DOWNLOAD or ((item.external_attr >> 16) & 0o170000)==0o120000:
                raise ValueError('更新包包含不允许的文件。')
        destination.mkdir(parents=True,exist_ok=True)
        for item in items:
            with bundle.open(item) as source,(destination/item.filename).open('wb') as output:
                shutil.copyfileobj(source,output)

def download_update(info):
    version_tuple(info['version'])
    if not allowed_asset_url(info['url']):
        raise ValueError('不允许的更新地址。')
    base=ROOT/'.updates'/info['version']
    base.mkdir(parents=True,exist_ok=True)
    archive=base/'package.zip'
    digest=hashlib.sha256()
    count=0
    request=urllib.request.Request(info['url'],headers={'User-Agent':'LeiXiaoYiAssistant/'+VERSION})
    try:
        with urllib.request.urlopen(request,timeout=30) as response,archive.open('wb') as output:
            while True:
                block=response.read(1024*1024)
                if not block:
                    break
                count+=len(block)
                if count>MAX_DOWNLOAD:
                    raise ValueError('更新包超过大小限制。')
                digest.update(block)
                output.write(block)
        if digest.hexdigest().casefold()!=info['sha256'].casefold():
            raise ValueError('更新包校验失败，原程序未修改。')
        stage=base/'stage'
        extract_package(archive,stage)
        if (stage/'VERSION').read_text(encoding='utf-8').strip()!=info['version']:
            raise ValueError('更新包版本不一致。')
        return stage
    finally:
        archive.unlink(missing_ok=True)

def start_installer(stage):
    if not getattr(sys,'frozen',False):
        raise RuntimeError('源码运行模式不替换程序，请使用发布版 App 更新。')
    worker=Path(stage).parent/'apply-update.ps1'
    shutil.copy2(ROOT/'updater.ps1',worker)
    import os
    pwsh=Path(r'C:\Program Files\PowerShell\7\pwsh.exe')
    command=[str(pwsh) if pwsh.exists() else 'powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(worker),'-Root',str(ROOT),'-Stage',str(stage),'-ParentId',str(os.getpid())]
    env=dict(os.environ)
    env.pop('PSModulePath',None)
    # The restart must be a fresh onefile instance, not a child of the exiting app.
    env['PYINSTALLER_RESET_ENVIRONMENT']='1'
    return subprocess.Popen(command,creationflags=subprocess.CREATE_NO_WINDOW,env=env)
