import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import run_daily as daily

class LoginReadinessTests(unittest.TestCase):
    def test_both_confirmed_ready_messages_allow_login(self):
        for message in ('[01:10:11] 游戏数据已全部更新完毕', '[01:10:11] 数据无需更新'):
            with self.subTest(message=message):
                log = Mock()
                log.window_text.return_value = message
                with patch.object(daily, 'log_control', return_value=log), patch.object(daily, 'button'), patch.object(daily.win32gui, 'SendMessageTimeout'):
                    self.assertIs(daily.login_ready(SimpleNamespace(handle=1)), log)

    def test_partial_update_is_not_ready(self):
        log = Mock()
        log.window_text.return_value = '[01:10:11] 游戏数据正在更新\n部分数据更新完毕'
        with patch.object(daily, 'log_control', return_value=log), patch.object(daily, 'button') as button:
            self.assertIsNone(daily.login_ready(SimpleNamespace(handle=1)))
            button.assert_not_called()

    def test_unresponsive_window_is_not_ready(self):
        log = Mock()
        log.window_text.return_value = '游戏数据已全部更新完毕'
        with patch.object(daily, 'log_control', return_value=log), patch.object(daily, 'button'), patch.object(daily.win32gui, 'SendMessageTimeout', side_effect=daily.win32gui.error(1460, 'SendMessageTimeout', 'timeout')):
            self.assertIsNone(daily.login_ready(SimpleNamespace(handle=1)))

    def test_waits_for_update_and_enabled_login_button(self):
        clock = [0]
        def sleep(seconds):
            clock[0] += seconds
        log = Mock()
        log.window_text.side_effect = lambda: '正在更新' if clock[0] < 2 else '游戏数据已全部更新完毕'
        with patch.object(daily, 'log_control', return_value=log), patch.object(daily, 'button', side_effect=[RuntimeError('disabled'), Mock()]), patch.object(daily.win32gui, 'SendMessageTimeout'), patch.object(daily, 'wait_until_game_exits', return_value=0), patch.object(daily.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(daily.time, 'sleep', side_effect=sleep):
            self.assertIs(daily.wait_for_login_ready(SimpleNamespace(handle=1)), log)
            self.assertEqual(clock[0], 4)

if __name__ == '__main__':
    unittest.main()
