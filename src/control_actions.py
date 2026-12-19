"""Target native controls without moving the system cursor or sending input."""
import win32gui
import win32con

def invoke_button(control):
    if not control.is_visible() or not control.is_enabled():
        raise RuntimeError('The requested button is not available')
    # Post instead of Send: modal dialogs can open another modal dialog in their handler.
    win32gui.PostMessage(control.handle,win32con.BM_CLICK,0,0)

def select_first_account(control):
    if control.item_count()<1:
        raise RuntimeError('No saved account is available')
    control.select(0)
    if control.selected_index()!=0:
        raise RuntimeError('The first saved account could not be selected')
