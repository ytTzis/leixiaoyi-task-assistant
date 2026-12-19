"""User-facing notes shared by the app and GitHub release publication."""
from pathlib import Path
from version import VERSION

NOTES = {
    '1.0.7': '''新增更新日志

• 检查更新时，可先阅读本次更新内容，再决定是否更新。
• 升级后第一次打开助手，会自动显示当前版本的更新日志；关闭后不再重复提醒。
• 左侧新增“更新日志”，可随时查看当前版本的变化，无需联网。
• 后续发布统一使用中文更新说明，App 与 GitHub 发布页内容保持一致。

本次更新保留软件位置、游戏保护名单和定时设置。''',
}


def current_notes():
    notes = NOTES.get(VERSION, '').strip()
    if not notes:
        raise ValueError('请先为当前版本填写中文更新日志，再发布。')
    return '雷小伊任务助手 v' + VERSION + '\n\n' + notes


def should_show(path):
    try:
        return Path(path).read_text(encoding='utf-8').strip() != VERSION
    except OSError:
        return True


def mark_seen(path):
    Path(path).write_text(VERSION, encoding='utf-8')


if __name__ == '__main__':
    print(current_notes())
