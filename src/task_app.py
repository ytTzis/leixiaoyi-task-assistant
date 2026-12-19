"""Desktop manager for the existing local LeiXiaoYi scheduled task."""
import ctypes
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
from datetime import datetime
from game_guard import running_games
from app_config import load_executable, save_executable
from version import VERSION, REPOSITORY
from update_client import check_update, download_update, start_installer
from powershell_runner import task_call

ROOT = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
BG = '#F4F5FA'
INK = '#202338'
MUTED = '#72788E'
ACCENT = '#6657D9'
GREEN = '#168565'
GAME_LABELS = [('三角洲行动', ('deltaforce',)), ('英雄联盟', ('league',)), ('无畏契约', ('valorant', '无畏契约'))]

def valid_time(value):
    return bool(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value))

def backend(action='status', daily_time=None):
    script = ROOT / 'task_manager.ps1'
    if not script.is_file():
        raise RuntimeError('找不到任务管理文件，请将 App 保留在原文件夹内。')
    if daily_time is not None:
        if not valid_time(daily_time):
            raise ValueError('请按 00:10 的格式填写北京时间。')
    command,env=task_call(script,action,daily_time or '00:10')
    result = subprocess.run(command, capture_output=True, encoding='utf-8-sig', errors='replace',
                            creationflags=subprocess.CREATE_NO_WINDOW, timeout=40,env=env)
    try:
        data = json.loads(result.stdout.strip())
    except (ValueError, TypeError):
        error=(result.stderr or result.stdout or '无法读取任务状态。').strip()
        if 'about_Execution_Policies' in error or 'PSSecurityException' in error:
            raise RuntimeError('Windows 策略阻止运行任务助手的辅助脚本。请由设备管理员允许该应用；本程序不会修改全局策略。')
        raise RuntimeError(error[:700])
    if result.returncode or not data.get('ok'):
        error = data.get('error', '操作失败')
        translations = {
            'The task is already running or waiting.': '本次任务正在运行或等待游戏退出，无需重复启动。',
            'Enable the schedule before running it.': '请先启用定时任务，再点击立即运行。',
            'LeiXiaoYi is already open. Close it before starting another run.': '雷小伊已经打开。请先关闭它，再运行新的任务。',
            'Configure the software location first.': '请先在“软件位置”窗口选择雷小伊程序。',
            'The configured EXE cannot be found. Update the software location.': '找不到已保存的雷小伊程序，请在“软件位置”窗口重新选择。',
        }
        raise RuntimeError(translations.get(error, error))
    data['games'] = running_games()
    data['executable_path'] = str(load_executable())
    return data

def log_tail():
    path = ROOT/'daily.log'
    if not path.exists():
        return '还没有运行记录。'
    with path.open('rb') as stream:
        stream.seek(max(0, path.stat().st_size-60000))
        return stream.read().decode('utf-8', errors='replace')

class TaskApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('雷小伊任务助手 '+VERSION)
        self.geometry('1060x790')
        self.minsize(980, 740)
        self.configure(bg=BG)
        self.option_add('*Font', ('Microsoft YaHei UI', 10))
        icon = ROOT/'app.ico'
        if icon.exists():
            self.iconbitmap(str(icon))
        self.events = queue.Queue()
        self.busy = False
        self.data = {}
        self.page_name = 'overview'
        self.time_touched = False
        self.time_var = tk.StringVar(value='00:10')
        self.notice = tk.StringVar(value='正在读取 Windows 任务…')
        self._style()
        self._layout()
        self.after(80, self.refresh)
        self.after(100, self._drain)
        self.after(10000, self._auto_refresh)

    def _style(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('Accent.TButton', background=ACCENT, foreground='white', padding=(20, 11), borderwidth=0, font=('Microsoft YaHei UI', 10, 'bold'))
        style.map('Accent.TButton', background=[('active', '#5546C1'), ('disabled', '#B7B2D9')])
        style.configure('Soft.TButton', background='#ECEAF9', foreground=ACCENT, padding=(17, 10), borderwidth=0)
        style.map('Soft.TButton', background=[('active', '#E0DDF5')])
        style.configure('Time.TEntry', padding=8, fieldbackground='#FAFAFE', bordercolor='#E0E3ED', font=('Microsoft YaHei UI', 15))

    def label(self, parent, text='', size=10, fg=INK, bg='white', bold=False, **kw):
        return tk.Label(parent, text=text, fg=fg, bg=bg, font=('Microsoft YaHei UI', size, 'bold' if bold else 'normal'), **kw)

    def _layout(self):
        sidebar = tk.Frame(self, bg='#24273D', width=205)
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)
        self.label(sidebar, '小伊', size=28, bg='#24273D', fg='white', bold=True).pack(anchor='w', padx=27, pady=(36, 0))
        self.label(sidebar, '本地任务助手', size=10, bg='#24273D', fg='#B6BBD1').pack(anchor='w', padx=29, pady=(1, 40))
        self.nav = {}
        for key, title in [('overview', '任务概览'), ('logs', '运行日志'), ('help', '使用说明')]:
            b = tk.Button(sidebar, text=title, anchor='w', padx=24, pady=14, bd=0, relief='flat',
                          fg='#CDD0E0', bg='#24273D', activebackground='#363952', activeforeground='white',
                          cursor='hand2', command=lambda key=key: self.show_page(key))
            b.pack(fill='x', padx=12, pady=3)
            self.nav[key] = b
        tk.Button(sidebar, text='软件位置', anchor='w', padx=24, pady=14, bd=0, relief='flat', fg='#CDD0E0', bg='#24273D', activebackground='#363952', activeforeground='white', cursor='hand2', command=self.open_location).pack(fill='x', padx=12, pady=3)
        tk.Button(sidebar, text='检查更新', anchor='w', padx=24, pady=14, bd=0, relief='flat', fg='#CDD0E0', bg='#24273D', activebackground='#363952', activeforeground='white', cursor='hand2', command=self.open_updates).pack(fill='x', padx=12, pady=3)
        bottom = tk.Frame(sidebar, bg='#24273D')
        bottom.pack(side='bottom', fill='x', padx=25, pady=26)
        self.label(bottom, 'WINDOWS 本地运行', size=9, bg='#24273D', fg='#959CB9').pack(anchor='w')
        self.label(bottom, '关闭助手也会按时执行', size=9, bg='#24273D', fg='#B6BBD1').pack(anchor='w', pady=(6, 0))
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(side='left', fill='both', expand=True, padx=30, pady=(26, 18))
        header = tk.Frame(self.body, bg=BG)
        header.pack(fill='x')
        self.heading = self.label(header, '任务概览', size=22, bold=True, bg=BG)
        self.heading.pack(side='left')
        ttk.Button(header, text='刷新', style='Soft.TButton', command=self.refresh).pack(side='right')
        self.label(self.body, '按北京时间安排运行，让小伊自行完成日常。', bg=BG, fg=MUTED).pack(anchor='w', pady=(5, 20))
        self.pages = {}
        self._overview()
        self._logs()
        self._help()
        self.label(self.body, textvariable=self.notice, size=9, bg=BG, fg=MUTED, anchor='w', wraplength=740, justify='left').pack(side='bottom', fill='x', pady=(12, 0))
        self.show_page('overview')

    def card(self, parent):
        return tk.Frame(parent, bg='white', highlightbackground='#E5E7F0', highlightthickness=1)

    def _overview(self):
        page = tk.Frame(self.body, bg=BG)
        self.pages['overview'] = page
        row = tk.Frame(page, bg=BG)
        row.pack(fill='x')
        self.metrics = {}
        for column, (key, title) in enumerate([('state','任务状态'), ('next','下次运行 · 北京时间'), ('last','最近结果')]):
            row.columnconfigure(column, weight=1, uniform='cards')
            card = self.card(row)
            card.grid(row=0, column=column, sticky='nsew', padx=(0 if column==0 else 6, 0 if column==2 else 6))
            self.label(card, title, size=9, fg=MUTED).pack(anchor='w', padx=16, pady=(16, 9))
            value = self.label(card, '读取中', size=14, bold=True, anchor='w')
            value.pack(fill='x', padx=16, pady=(0, 17))
            self.metrics[key] = value
        schedule = self.card(page)
        schedule.pack(fill='x', pady=(18, 0))
        title_row = tk.Frame(schedule, bg='white')
        title_row.pack(fill='x', padx=20, pady=(17, 12))
        self.label(title_row, '每日定时', size=13, bold=True).pack(side='left')
        self.enabled_badge = self.label(title_row, '读取中', size=9, fg=GREEN)
        self.enabled_badge.pack(side='right')
        time_row = tk.Frame(schedule, bg='white')
        time_row.pack(fill='x', padx=20)
        self.label(time_row, '北京时间', fg=MUTED).pack(side='left', padx=(0, 14))
        entry = ttk.Entry(time_row, textvariable=self.time_var, width=7, style='Time.TEntry', font=('Microsoft YaHei UI', 15))
        entry.pack(side='left')
        entry.bind('<KeyRelease>', lambda event: setattr(self, 'time_touched', True))
        self.save_btn = ttk.Button(time_row, text='保存时间', style='Soft.TButton', command=self.save_time)
        self.save_btn.pack(side='left', padx=12)
        self.local_hint = self.label(schedule, '时间保存后会同步到 Windows 定时任务。', size=9, fg=MUTED)
        self.local_hint.pack(anchor='w', padx=20, pady=(10, 16))
        actions = tk.Frame(schedule, bg='white')
        actions.pack(fill='x', padx=20, pady=(0, 18))
        self.run_btn = ttk.Button(actions, text='立即运行', style='Accent.TButton', command=self.run_now)
        self.run_btn.pack(side='left')
        self.toggle_btn = ttk.Button(actions, text='暂停定时', style='Soft.TButton', command=self.toggle)
        self.toggle_btn.pack(side='left', padx=12)
        guard = self.card(page)
        guard.pack(fill='x', pady=(18, 0))
        self.label(guard, '游戏保护', size=13, bold=True).pack(anchor='w', padx=20, pady=(17, 5))
        self.label(guard, '任意一款游戏或其客户端仍在运行，就暂缓启动。', size=9, fg=MUTED).pack(anchor='w', padx=20)
        self.game_labels = {}
        game_row = tk.Frame(guard, bg='white')
        game_row.pack(fill='x', padx=20, pady=(15, 12))
        for title, prefixes in GAME_LABELS:
            item = self.label(game_row, f'{title}  ·  检测中', size=9, bg='#F1F3F8', padx=12, pady=8)
            item.pack(side='left', padx=(0, 8))
            self.game_labels[title] = item
        self.label(guard, '全部退出 30 秒后继续；点击“开始”后脚本退出，小伊自行运行。', size=9, fg=MUTED, wraplength=690, justify='left').pack(anchor='w', padx=20, pady=(0, 17))
        self.label(page, '显示位置：优先显示器 2，不可用时使用显示器 1。', bg=BG, fg=MUTED, size=9).pack(anchor='w', pady=(16, 0))

    def _logs(self):
        page = tk.Frame(self.body, bg=BG)
        self.pages['logs'] = page
        self.label(page, '这里显示启动、游戏等待、登录和开始操作的最近记录。', bg=BG, fg=MUTED, size=10).pack(anchor='w', pady=(0, 12))
        self.log_widget = scrolledtext.ScrolledText(page, font=('Consolas', 10), bg='white', fg=INK, relief='flat', wrap='word', padx=14, pady=14)
        self.log_widget.pack(fill='both', expand=True)
        self.log_widget.configure(state='disabled')
        ttk.Button(page, text='打开日志文件', style='Soft.TButton', command=self.open_log).pack(anchor='w', pady=(12, 0))

    def _help(self):
        page = self.card(self.body)
        self.pages['help'] = page
        sections = [
            ('无需常驻', '助手只管理现有的 Windows 任务。关闭本窗口后，定时运行仍然有效。'),
            ('运行前', '保持电脑开机、未休眠，Windows 已登录且桌面解锁。网络应正常；提前关闭已有的雷小伊窗口。'),
            ('自动执行流程', '处理启动提示 → 等待数据更新完成或无需更新 → 选择首个账号 → 登录成功 → 点击开始 → 脚本退出。雷小伊不会被自动关闭。'),
            ('保护范围', '三角洲行动、英雄联盟客户端及对局、无畏契约登录器及游戏。全部退出 30 秒后继续。脚本退出后不再监控游戏。'),
            ('暂停的含义', '暂停只阻止之后的定时触发，不会终止已经运行的任务，也不会关闭雷小伊。'),
            ('保留文件', '请将助手保留在原自动化文件夹中，不要单独移动 EXE。首次打开时的管理员确认用于修改 Windows 任务。'),
        ]
        for title, body in sections:
            self.label(page, title, size=12, bold=True).pack(anchor='w', padx=24, pady=(18, 5))
            self.label(page, body, size=10, fg=MUTED, wraplength=670, justify='left').pack(anchor='w', padx=24)
        ttk.Button(page,text='安装 / 修复定时任务',style='Soft.TButton',command=lambda:self._start('install')).pack(anchor='w',padx=24,pady=18)

    def show_page(self, key):
        self.page_name = key
        for name, page in self.pages.items():
            page.pack_forget()
            self.nav[name].configure(bg='#3B3A60' if name==key else '#24273D', fg='white' if name==key else '#CDD0E0')
        self.pages[key].pack(fill='both', expand=True, before=self.body.winfo_children()[-1])
        self.heading.configure(text={'overview':'任务概览','logs':'运行日志','help':'使用说明'}[key])
        if key=='logs':
            self.update_logs()

    def update_logs(self):
        previous = self.log_widget.yview()
        self.log_widget.configure(state='normal')
        self.log_widget.delete('1.0','end')
        self.log_widget.insert('1.0',log_tail())
        self.log_widget.configure(state='disabled')
        if not previous or previous[1] >= .95:
            self.log_widget.see('end')

    def _start(self, action='status', value=None):
        if self.busy:
            return False
        self.busy = True
        for button in (self.save_btn, self.toggle_btn, self.run_btn):
            button.configure(state='disabled')
        self.notice.set('正在读取任务…' if action=='status' else '正在保存操作…')
        def work():
            try:
                self.events.put(('ok', action, backend(action,value)))
            except Exception as exc:
                self.events.put(('error',action,str(exc)))
        threading.Thread(target=work,daemon=True).start()
        return True

    def refresh(self):
        self._start()

    def _auto_refresh(self):
        if not self.busy:
            self.refresh()
        self.after(10000,self._auto_refresh)

    def _drain(self):
        try:
            while True:
                kind, action, payload = self.events.get_nowait()
                self.busy = False
                for button in (self.save_btn,self.toggle_btn,self.run_btn):
                    button.configure(state='normal')
                if kind=='ok':
                    self.data = payload
                    if action=='save-time':
                        self.time_touched=False
                    self.render()
                    note = {'status':'状态已更新' if payload.get('exists') else '请到“使用说明”点击“安装 / 修复定时任务”','install':'定时任务已安装或修复','save-time':'北京时间已保存','enable':'定时任务已启用','disable':'定时任务已暂停，当前已开始的运行不会中止','run':'已提交运行；游戏开启时会先等待'}.get(action,'已完成')
                    self.notice.set(f'{note}  ·  {datetime.now():%H:%M:%S}')
                else:
                    if action=='status':
                        self.metrics['state'].configure(text='读取失败',fg='#B05050')
                        self.metrics['next'].configure(text='—')
                        self.metrics['last'].configure(text='—')
                        self.enabled_badge.configure(text='状态暂不可用',fg=MUTED)
                        for button in (self.save_btn,self.toggle_btn,self.run_btn):
                            button.configure(state='disabled')
                    self.notice.set('操作未完成：'+payload)
                    if action!='status':
                        messagebox.showerror('操作未完成',payload,parent=self)
        except queue.Empty:
            pass
        self.after(100,self._drain)

    def render(self):
        d = self.data
        if not d.get('exists'):
            self.metrics['state'].configure(text='尚未安装',fg=MUTED)
            self.metrics['next'].configure(text='尚未安排')
            self.metrics['last'].configure(text='尚未运行')
            for button in (self.save_btn,self.toggle_btn,self.run_btn):
                button.configure(state='disabled')
            self.notice.set('请到“使用说明”点击“安装 / 修复定时任务”。')
            return
        games = d.get('games',[])
        running = d.get('state')=='Running'
        state = '等待游戏退出' if running and games else '正在运行' if running else '已启用' if d['enabled'] else '已暂停'
        self.metrics['state'].configure(text=state,fg=ACCENT if d['enabled'] else MUTED)
        next_value=d.get('nextChina','')
        self.metrics['next'].configure(text=(next_value[5:] if next_value else '暂无安排') if d['enabled'] else '定时已暂停',fg=INK)
        result=d.get('result',0)
        result_text='执行成功' if result==0 else '正在执行' if result==267009 else '尚未运行' if result==267011 else '需要查看日志'
        self.metrics['last'].configure(text=result_text,fg=GREEN if result==0 else MUTED)
        self.enabled_badge.configure(text='● 定时已启用' if d['enabled'] else '○ 定时已暂停',fg=GREEN if d['enabled'] else MUTED)
        self.toggle_btn.configure(text='暂停定时' if d['enabled'] else '启用定时')
        if not self.time_touched:
            self.time_var.set(d.get('time','00:10'))
        self.local_hint.configure(text='电脑本地的下次时间：'+(d.get('nextLocal') or '暂无')+'  ·  北京时间每日 '+d.get('time','00:10'))
        for title,prefixes in GAME_LABELS:
            active=any(any(prefix in name.casefold() for prefix in prefixes) for name in games)
            self.game_labels[title].configure(text=title+('  ·  运行中' if active else '  ·  未运行'),fg='#B06C17' if active else GREEN,bg='#FFF3DC' if active else '#EDF7F3')
        self.update_logs()

    def save_time(self):
        value=self.time_var.get().strip()
        if not valid_time(value):
            messagebox.showerror('时间格式不正确','请填写 24 小时制的北京时间，例如 00:10 或 14:05。',parent=self)
            return
        self._start('save-time',value)

    def toggle(self):
        if not self.data.get('exists'):
            return
        self._start('disable' if self.data.get('enabled') else 'enable')

    def run_now(self):
        if messagebox.askyesno('立即运行','现在执行一次启动流程吗？\n\n检测到游戏运行时会等待。登录成功并点击开始后，脚本退出，雷小伊继续运行。',parent=self):
            self._start('run')

    def open_log(self):
        path=ROOT/'daily.log'
        if path.exists():
            os.startfile(str(path))

    def open_location(self, show=True):
        existing = getattr(self, '_location_window', None)
        if existing is not None and existing.winfo_exists():
            if show:
                existing.deiconify()
                existing.lift()
            return existing
        dialog = tk.Toplevel(self)
        self._location_window = dialog
        dialog.title('软件位置 · 雷小伊任务助手')
        dialog.geometry('700x335')
        dialog.minsize(620,335)
        dialog.configure(bg=BG)
        dialog.transient(self)
        if not show:
            dialog.withdraw()
        self.label(dialog, '选择本机的雷小伊程序', size=17, bold=True, bg=BG).pack(anchor='w', padx=25, pady=(25,8))
        self.label(dialog, '请选择雷小伊脱机日常的 EXE 文件，不要选择任务助手。', fg=MUTED, bg=BG, wraplength=640, justify='left').pack(anchor='w', padx=25)
        try:
            current = str(load_executable())
        except (ValueError,OSError):
            current = ''
        value = tk.StringVar(dialog, value=current)
        row = tk.Frame(dialog,bg=BG)
        row.pack(fill='x',padx=25,pady=(20,8))
        entry = ttk.Entry(row,textvariable=value)
        entry.pack(side='left',fill='x',expand=True,ipady=8)
        status = self.label(dialog, '保存后，定时运行和立即运行都会使用此位置。',fg=MUTED,bg=BG,wraplength=640,justify='left')
        def browse():
            candidate = Path(value.get()) if value.get() else ROOT
            directory = candidate.parent if candidate.is_file() else ROOT
            selected = filedialog.askopenfilename(parent=dialog,title='选择雷小伊脱机日常程序',initialdir=str(directory),filetypes=[('Windows 程序','*.exe'),('所有文件','*.*')])
            if selected:
                value.set(selected)
                status.configure(text='已选择，点击“保存位置”后生效。',fg=ACCENT)
        ttk.Button(row,text='浏览…',style='Soft.TButton',command=browse).pack(side='left',padx=(10,0))
        status.pack(anchor='w',padx=25,pady=(5,6))
        self.label(dialog, '更换程序位置不会修改你的账号、日常配置或定时时间。\n请使用具有相同登录按钮与日志提示的雷小伊脱机版本。',fg=MUTED,bg=BG,size=9,justify='left').pack(anchor='w',padx=25,pady=(5,15))
        buttons = tk.Frame(dialog,bg=BG)
        buttons.pack(fill='x',padx=25,pady=(0,20))
        def save():
            try:
                path = save_executable(value.get())
            except (ValueError,OSError) as exc:
                messagebox.showerror('无法保存软件位置',str(exc),parent=dialog)
                return
            self.notice.set('软件位置已保存，下一次运行生效：'+str(path))
            dialog.destroy()
        ttk.Button(buttons,text='保存位置',style='Accent.TButton',command=save).pack(side='left')
        ttk.Button(buttons,text='取消',style='Soft.TButton',command=dialog.destroy).pack(side='left',padx=10)
        return dialog

    def open_updates(self):
        old=getattr(self,'_updates_window',None)
        if old is not None and old.winfo_exists():
            old.lift()
            return
        dialog=tk.Toplevel(self)
        self._updates_window=dialog
        dialog.title('检查更新')
        dialog.geometry('660x420')
        dialog.configure(bg=BG)
        self.label(dialog,'应用更新',size=18,bold=True,bg=BG).pack(anchor='w',padx=24,pady=(24,8))
        self.label(dialog,'当前版本 '+VERSION+'  ·  '+REPOSITORY,fg=MUTED,bg=BG).pack(anchor='w',padx=24)
        status=self.label(dialog,'点击检查，读取项目正式发布的最新版本。',bg=BG,wraplength=600,justify='left')
        status.pack(anchor='w',padx=24,pady=15)
        notes=scrolledtext.ScrolledText(dialog,height=8,wrap='word',font=('Microsoft YaHei UI',10),relief='flat')
        notes.pack(fill='both',expand=True,padx=24)
        notes.configure(state='disabled')
        row=tk.Frame(dialog,bg=BG)
        row.pack(fill='x',padx=24,pady=18)
        events=queue.Queue()
        latest={}
        def work(action):
            check_button.configure(state='disabled')
            install_button.configure(state='disabled')
            status.configure(text='正在检查更新…' if action=='check' else '正在下载并校验更新，配置和日志会保留…')
            def run():
                try:
                    if action=='check':
                        result=check_update()
                    else:
                        state=backend()
                        if state.get('state')=='Running':
                            raise RuntimeError('自动化正在运行或等待游戏退出，请结束本次任务后再更新。')
                        result=download_update(latest)
                    events.put(('ok',action,result))
                except Exception as exc:
                    events.put(('error',action,str(exc)))
            threading.Thread(target=run,daemon=True).start()
        def poll():
            if not dialog.winfo_exists():
                return
            try:
                kind,action,result=events.get_nowait()
                check_button.configure(state='normal')
                if kind=='error':
                    status.configure(text='更新未完成：'+result)
                elif action=='check':
                    latest.clear()
                    latest.update(result)
                    status.configure(text='发现新版本 '+result['version'] if result['available'] else '当前已是最新版本。')
                    notes.configure(state='normal')
                    notes.delete('1.0','end')
                    notes.insert('1.0',result.get('notes',''))
                    notes.configure(state='disabled')
                    if result['available']:
                        install_button.configure(state='normal')
                else:
                    try:
                        start_installer(result)
                        self.destroy()
                        return
                    except Exception as exc:
                        status.configure(text='无法启动安装：'+str(exc))
            except queue.Empty:
                pass
            self.after(100,poll)
        check_button=ttk.Button(row,text='检查更新',style='Soft.TButton',command=lambda:work('check'))
        check_button.pack(side='left')
        install_button=ttk.Button(row,text='更新并重启',style='Accent.TButton',state='disabled',command=lambda:work('install'))
        install_button.pack(side='left',padx=12)
        self.after(100,poll)

if __name__=='__main__':
    if '--self-test' in sys.argv or '--verify-app' in sys.argv:
        result=backend()
        report={'task_found':result.get('exists'), 'time_beijing':result.get('time'), 'enabled':result.get('enabled'), 'state':result.get('state'), 'unlimited_wait':result.get('unlimitedWait'), 'games':result.get('games'), 'executable_path':result.get('executable_path'), 'valid_time_checks':all(valid_time(t) for t in ['00:10','14:05','23:59']) and not any(valid_time(t) for t in ['24:00','12:60','1:10'])}
        (ROOT/'app_self_test.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False))
        if '--verify-app' in sys.argv:
            app=TaskApp()
            app.withdraw()
            location = app.open_location(show=False)
            def finish_check():
                report['ui_constructed']=bool(app.winfo_exists())
                report['ui_status_loaded']=bool(app.data.get('exists'))
                report['location_window_constructed']=bool(location.winfo_exists())
                (ROOT/'app_self_test.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
                app.destroy()
            app.after(3500,finish_check)
            app.mainloop()
    else:
        app=TaskApp()
        if '--ui-smoke-test' in sys.argv:
            app.withdraw()
            app.after(3000,app.destroy)
        app.mainloop()
