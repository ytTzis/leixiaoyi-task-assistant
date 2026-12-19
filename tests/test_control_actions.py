import sys
from pathlib import Path
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import control_actions as actions

class ControlTests(unittest.TestCase):
    def test_posts_button_action_without_system_input(self):
        control=Mock(handle=123)
        control.is_visible.return_value=True
        control.is_enabled.return_value=True
        with patch.object(actions.win32gui,'PostMessage') as post:
            actions.invoke_button(control)
            post.assert_called_once_with(123,actions.win32con.BM_CLICK,0,0)
        control.set_focus.assert_not_called()
        control.click.assert_not_called()

    def test_unavailable_button_is_not_invoked(self):
        control=Mock()
        control.is_visible.return_value=True
        control.is_enabled.return_value=False
        with patch.object(actions.win32gui,'PostMessage') as post,self.assertRaises(RuntimeError):
            actions.invoke_button(control)
        post.assert_not_called()

    def test_account_selection_uses_combo_api(self):
        control=Mock()
        control.item_count.return_value=1
        control.selected_index.return_value=0
        actions.select_first_account(control)
        control.select.assert_called_once_with(0)
        control.set_focus.assert_not_called()
        control.click_input.assert_not_called()

    def test_empty_accounts_are_rejected(self):
        control=Mock()
        control.item_count.return_value=0
        with self.assertRaises(RuntimeError): actions.select_first_account(control)
        control.select.assert_not_called()

if __name__=='__main__': unittest.main()
