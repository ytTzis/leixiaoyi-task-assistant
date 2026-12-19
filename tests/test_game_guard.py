import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import game_guard

class GuardTests(unittest.TestCase):
    def test_no_game_does_not_delay(self):
        with patch.object(game_guard, 'running_games', return_value=[]), patch.object(game_guard.time, 'sleep') as sleep:
            self.assertEqual(game_guard.wait_until_game_exits(), 0)
            sleep.assert_not_called()

    def test_game_restart_resets_exit_confirmation(self):
        clock = [0]
        def sleep(seconds):
            clock[0] += seconds
        states = [['DeltaForceClient.exe'], ['DeltaForceClient-Win64-Shipping.exe'], [],
                  ['DeltaForceClient.exe'], [], [], [], []]
        with patch.object(game_guard, 'running_games', side_effect=states), patch.object(game_guard.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(game_guard.time, 'sleep', side_effect=sleep):
            self.assertEqual(game_guard.wait_until_game_exits(), 70)

    def test_enumeration_failure_never_allows_execution(self):
        with patch.object(game_guard, 'running_games', side_effect=OSError('blocked')):
            with self.assertRaises(OSError):
                game_guard.wait_until_game_exits()

    def test_switching_between_games_keeps_automation_waiting(self):
        clock = [0]
        def sleep(seconds):
            clock[0] += seconds
        states = [['LeagueClient.exe', 'League of Legends.exe'],
                  ['LeagueClient.exe', 'VALORANT-Win64-Shipping.exe'],
                  ['VALORANT-Win64-Shipping.exe'], [], [], [], []]
        with patch.object(game_guard, 'running_games', side_effect=states), patch.object(game_guard.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(game_guard.time, 'sleep', side_effect=sleep):
            self.assertEqual(game_guard.wait_until_game_exits(), 60)

if __name__ == '__main__':
    unittest.main()
