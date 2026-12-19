"""User-managed process names; no anti-cheat probing or classification."""
import copy
import json
import ntpath
from pathlib import Path
import uuid
from app_config import SETTINGS_FILE,write_settings

DISCLAIMER='免责声明：仅按已启用进程名单暂缓本助手，不保证反作弊兼容或免封。点击“开始”后脚本退出，不再监控游戏；请遵守游戏规则。'
DEFAULT_GAMES=[
    {'id':'delta-force','name':'三角洲行动','enabled':True,'process_names':['deltaforceclient.exe','deltaforceclient-win64-shipping.exe']},
    {'id':'league','name':'英雄联盟','enabled':True,'process_names':['leagueclient.exe','leagueclientux.exe','leagueclientuxrender.exe','league of legends.exe']},
    {'id':'valorant','name':'无畏契约','enabled':True,'process_names':['valorant.exe','valorant-win64-shipping.exe','无畏契约登录器.exe']},
]
OWN_PROGRAMS=frozenset({'leixiaoyiassistant.exe','automation.exe'})

def validate_process_name(value):
    if not isinstance(value,str) or not value or ntpath.basename(value)!=value or any(c in value for c in '<>:"/\\|?*') or not value.casefold().endswith('.exe'):
        raise ValueError('游戏程序名称无效，请重新选择 EXE。')
    if value.casefold() in OWN_PROGRAMS or value.casefold().startswith('雷小伊任务助手'):
        raise ValueError('不能把任务助手或自动化程序自身加入保护名单。')
    return value.casefold()

def validate_games(games):
    if not isinstance(games,list) or len(games)>200:
        raise ValueError('游戏保护配置无效，请在管理窗口重新设置。')
    result=[]
    ids=set()
    for game in games:
        if not isinstance(game,dict): raise ValueError('游戏保护条目无效。')
        key=game.get('id')
        name=game.get('name')
        enabled=game.get('enabled')
        names=game.get('process_names')
        if not isinstance(key,str) or not key or len(key)>80 or key in ids:
            raise ValueError('游戏保护条目标识无效。')
        if not isinstance(name,str) or not name.strip() or len(name)>100 or type(enabled) is not bool:
            raise ValueError('游戏保护名称或启用状态无效。')
        if not isinstance(names,list) or not 1<=len(names)<=30:
            raise ValueError('每个游戏需要至少一个有效的程序名称。')
        ids.add(key)
        result.append({'id':key,'name':name.strip(),'enabled':enabled,'process_names':list(dict.fromkeys(validate_process_name(n) for n in names))})
    return result

def load_games(settings_file=None):
    file=Path(settings_file) if settings_file is not None else SETTINGS_FILE
    if not file.exists(): return copy.deepcopy(DEFAULT_GAMES)
    data=json.loads(file.read_text(encoding='utf-8-sig'))
    if not isinstance(data,dict): raise ValueError('配置文件无效，无法安全检查游戏保护名单。')
    if 'protected_games' not in data: return copy.deepcopy(DEFAULT_GAMES)
    return validate_games(data['protected_games'])

def save_games(games,settings_file=None):
    file=Path(settings_file) if settings_file is not None else SETTINGS_FILE
    validated=validate_games(games)
    data=json.loads(file.read_text(encoding='utf-8-sig')) if file.exists() else {}
    if not isinstance(data,dict): raise ValueError('配置文件无效，未覆盖原设置。')
    data['protected_games']=validated
    data['version']=1
    write_settings(data,file)
    return validated

def add_process(games,process_name,name=None):
    names=validate_games(games)
    process_name=validate_process_name(process_name)
    for item in names:
        if process_name in item['process_names']:
            item['enabled']=True
            return names
    names.append({'id':uuid.uuid4().hex,'name':(name or Path(process_name).stem).strip()[:100],'enabled':True,'process_names':[process_name]})
    return validate_games(names)

def match_processes(processes,games):
    protected={name for game in validate_games(games) if game['enabled'] for name in game['process_names']}
    return [item['name'] for item in processes if item['name'].casefold() in protected]
