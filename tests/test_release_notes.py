from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import release_notes


class ReleaseNotesTests(unittest.TestCase):
    def test_release_requires_notes_for_matching_version(self):
        self.assertIn(release_notes.VERSION, release_notes.current_notes())
        self.assertIn('更新日志', release_notes.current_notes())
        with patch.object(release_notes, 'VERSION', '99.0.0'):
            with self.assertRaises(ValueError):
                release_notes.current_notes()

    def test_reminder_once_per_acknowledged_version(self):
        with tempfile.TemporaryDirectory() as folder:
            marker = Path(folder)/'.release-notes-seen'
            self.assertTrue(release_notes.should_show(marker))
            release_notes.mark_seen(marker)
            self.assertFalse(release_notes.should_show(marker))
            with patch.object(release_notes, 'VERSION', '99.0.0'):
                self.assertTrue(release_notes.should_show(marker))

    @unittest.skipUnless(sys.platform == 'win32', 'Windows desktop UI')
    def test_changelog_window_and_acknowledgement(self):
        import task_app
        import tkinter as tk
        with tempfile.TemporaryDirectory() as folder, patch.object(task_app, 'ROOT', Path(folder)), patch.object(task_app.TaskApp, 'refresh'):
            app = task_app.TaskApp()
            app.withdraw()
            try:
                dialog = app.open_changelog()
                app.update_idletasks()
                self.assertIs(app.open_changelog(), dialog)
                def children(widget):
                    for child in widget.winfo_children():
                        yield child
                        yield from children(child)
                text = next(w for w in children(dialog) if isinstance(w, tk.Text))
                self.assertIn(release_notes.VERSION, text.get('1.0', 'end'))
                self.assertEqual(text.cget('state'), 'disabled')
                # Closing the window also acknowledges it.
                app.tk.call(dialog.protocol('WM_DELETE_WINDOW'))
                self.assertFalse(release_notes.should_show(Path(folder)/'.release-notes-seen'))
            finally:
                app.destroy()
