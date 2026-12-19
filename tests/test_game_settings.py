import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import game_settings as settings
import game_guard
from app_config import load_executable,save_executable,DEFAULT_EXECUTABLE

class GameSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.file=Path(self.temp.name)/'app_settings.json'

    def test_legacy_config_retains_default_three_games_and_path(self):
        self.file.write_text(json.dumps({'executable_path':'C:\\Games\\app.exe'}),encoding='utf-8')
        games=settings.load_games(self.file)
        self.assertEqual([g['name'] for g in games],['三角洲行动','英雄联盟','无畏契约'])
        games[0]['enabled']=False
        settings.save_games(games,self.file)
        self.assertEqual(str(load_executable(self.file)),'C:\\Games\\app.exe')
        self.assertFalse(settings.load_games(self.file)[0]['enabled'])

    def test_added_game_matches_case_insensitively_and_disabled_does_not_match(self):
        games=settings.add_process(settings.load_games(self.file),'MyGame-Win64-Shipping.EXE','我的游戏')
        processes=[{'name':'MYGAME-WIN64-SHIPPING.exe','pid':123}]
        self.assertEqual(settings.match_processes(processes,games),['MYGAME-WIN64-SHIPPING.exe'])
        games[-1]['enabled']=False
        self.assertEqual(settings.match_processes(processes,games),[])

    def test_delete_all_is_persistent_and_does_not_restore_defaults(self):
        settings.save_games([],self.file)
        self.assertEqual(settings.load_games(self.file),[])
        self.assertEqual(settings.match_processes([{'name':'DeltaForceClient.exe','pid':1}],settings.load_games(self.file)),[])
        self.assertEqual(load_executable(self.file),DEFAULT_EXECUTABLE)

    def test_duplicate_process_reenables_existing_rule(self):
        games=settings.load_games(self.file)
        games[0]['enabled']=False
        result=settings.add_process(games,'DeltaForceClient.EXE')
        self.assertEqual(len(result),3)
        self.assertTrue(result[0]['enabled'])

    def test_invalid_rule_does_not_overwrite_settings(self):
        games=settings.load_games(self.file)
        settings.save_games(games,self.file)
        original=self.file.read_bytes()
        for name in ('../app.exe','C:\\app.exe','automation.exe','LeiXiaoYiAssistant.exe'):
            invalid=copy.deepcopy(games)
            invalid[0]['process_names']=[name]
            with self.subTest(name=name),self.assertRaises(ValueError): settings.save_games(invalid,self.file)
            self.assertEqual(self.file.read_bytes(),original)

    def test_software_path_change_preserves_rules(self):
        games=settings.load_games(self.file)
        games[1]['enabled']=False
        settings.save_games(games,self.file)
        exe=Path(self.temp.name)/'雷小伊.exe'
        exe.write_bytes(b'MZ')
        save_executable(str(exe),self.file)
        self.assertEqual(settings.load_games(self.file),games)

    def test_running_guard_reloads_rules_and_honors_deleted_entries(self):
        games=settings.add_process([], 'ExampleGame.exe','自选游戏')
        settings.save_games(games,self.file)
        with patch.object(settings,'SETTINGS_FILE',self.file),patch.object(game_guard,'list_processes',return_value=[{'name':'ExampleGame.exe','pid':1}]):
            self.assertEqual(game_guard.running_games(),['ExampleGame.exe'])
            games[0]['enabled']=False
            settings.save_games(games,self.file)
            self.assertEqual(game_guard.running_games(),[])
            settings.save_games([],self.file)
            self.assertEqual(game_guard.running_games(),[])

    def test_malformed_config_fails_closed(self):
        self.file.write_text('{broken',encoding='utf-8')
        with patch.object(settings,'SETTINGS_FILE',self.file),self.assertRaises(ValueError): game_guard.running_games()

if __name__=='__main__':unittest.main()
