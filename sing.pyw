import os, sys, time, json, traceback
from pathlib import Path
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
cache = ROOT/'runtime'
cache.mkdir(exist_ok=True)
for name in ['TEMP','TMP','TMPDIR','TORCH_HOME','XDG_CACHE_HOME','NUMBA_CACHE_DIR','PIP_CACHE_DIR']:
    os.environ[name] = str(cache)
sys.dont_write_bytecode = True
import winreg

def register_app():
    path = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\SingAM7420'
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,path) as key:
            values = {'DisplayName':'唱歌 AM','DisplayVersion':'1.1','InstallLocation':str(ROOT),
                      'UninstallString':f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{ROOT / "setup.ps1"}" -Remove'}
            for name,value in values.items():
                winreg.SetValueEx(key,name,0,winreg.REG_SZ,value)
    except OSError:
        pass
register_app()

import tkinter as tk
from tkinter import ttk, messagebox
root = tk.Tk()
root.withdraw()
try:
    import audio_win
    from engine import Player
except Exception:
    (cache/'error.log').write_text(traceback.format_exc(),encoding='utf8')
    messagebox.showerror('唱歌 AM','组件加载失败，请运行安装.cmd。详情见 runtime/error.log。')
    sys.exit(1)

root.title('唱歌 AM  ·  人声消除 1.1')
root.configure(bg='#f5f5f8')
root.resizable(False,False)
root.option_add('*Font','{Microsoft YaHei UI} 10')
config = ROOT/'preferences.json'
try:
    prefs = json.loads(config.read_text(encoding='utf8'))
except (OSError,ValueError):
    prefs = {}
player = None
devices = {}
accent = '#d72552'
panel = tk.Frame(root,bg='white',padx=24,pady=18)
panel.pack(padx=16,pady=16,fill='both')
def label(text,size=10,color='#232330',bold=False):
    w = tk.Label(panel,text=text,bg='white',fg=color,justify='left',anchor='w',
        font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'),wraplength=405)
    w.pack(fill='x',pady=3)
    return w

label('消除人声',20,bold=True)
hint = label('正在查找虚拟音频线…',color='#555566')
def row(parent=panel):
    f = tk.Frame(parent,bg='white')
    f.pack(fill='x',pady=5)
    return f
def button(parent,title,cmd):
    b = tk.Button(parent,text=title,command=cmd,relief='flat',bg='#f0eff5',fg='#342f48',padx=11,pady=5,cursor='hand2')
    b.pack(side='left',padx=(0,8))
    return b
def toggle_settings():
    if settings.winfo_manager():
        settings.pack_forget()
    else:
        settings.pack(fill='x',after=controls)
controls = row()
button(controls,'音量混合器',lambda: os.startfile('ms-settings:apps-volume'))
button(controls,'高级设置',toggle_settings)
reload_button = button(controls,'刷新设备',lambda:refresh())
settings = tk.Frame(panel,bg='white')
def combo(title):
    f = row(settings)
    tk.Label(f,bg='white',text=title,width=10,anchor='w').pack(side='left')
    box = ttk.Combobox(f,width=34,state='readonly')
    box.pack(side='right',fill='x',expand=True)
    return box
source = combo('读取音乐')
target = combo('播放到')
mode = combo('处理方式')
mode['values'] = ('轻量  ·  低延迟','AI  ·  MDX 约延迟 10–11 秒')
mode.current(int(bool(prefs.get('ai',True))))
def refresh():
    global devices
    try:
        outputs = audio_win.devices()
        cable = [n for n in outputs if 'vb-audio' in n.lower() and 'cable' in n.lower() and '16ch' not in n.lower()]
        inputs = {n:k for n,k in audio_win.devices(1).items() if 'vb-audio' in n.lower() and 'cable' in n.lower()}
        devices = {**outputs,**inputs}
        sources = list(inputs)+cable
        targets = [n for n in outputs if 'vb-audio' not in n.lower()]
        source['values'] = sources
        target['values'] = targets
        source.set(next((n for n in sources if devices[n]==prefs.get('source')),next(iter(sources),'')))
        default = next((n for n in targets if any(t in n.lower() for t in ('耳机','headphone','headset'))),next(iter(targets),''))
        target.set(next((n for n in targets if devices[n]==prefs.get('target')),default))
        if not sources:
            hint.config(text='首次使用请安装 VB-CABLE，完成后重启电脑。')
            action.config(text='安装虚拟音频线')
            status.config(text='安装时选择 Install Driver')
        else:
            hint.config(text='系统输出保持耳机或扬声器。只需在音量混合器里把 Apple Music 的输出设为 CABLE Input。')
            action.config(text='开启消人声')
            status.config(text='播放到 '+target.get() if targets else '请连接耳机或扬声器。')
    except Exception as exc:
        status.config(text=str(exc))
meter = ttk.Progressbar(panel,maximum=100)
meter.pack(fill='x',pady=7)
amount = label('原唱音量',13,bold=True)
level = tk.IntVar(value=prefs.get('level',0))
def volume(*args):
    amount.config(text=f'原唱音量   {level.get()}%')
    if player:
        player.level = level.get()/100
level.trace_add('write',volume)
tk.Scale(panel,variable=level,from_=0,to=100,orient='horizontal',showvalue=False,
    bg='white',highlightthickness=0,troughcolor='#ecebf0',activebackground=accent,sliderlength=22).pack(fill='x')
volume()
f = row()
for title,value in [('去人声',0),('留一点原唱',15),('恢复原唱',100)]:
    button(f,title,lambda v=value: level.set(v))
status = label('',10,'#6b677c')
def save():
    prefs.update(source=devices.get(source.get()),target=devices.get(target.get()),ai=mode.current()==1,level=level.get())
    config.write_text(json.dumps(prefs),encoding='utf8')
def toggle():
    global player
    if player:
        player.stop.set()
        action.config(state='disabled',text='正在停止…')
        return
    if not source.get():
        os.startfile(str(ROOT/'Install-Cable.cmd'))
        return
    if not source.get() or not target.get() or source.get()==target.get():
        status.config(text='音源和输出需要选择两个不同的设备。')
        return
    save()
    player = Player(prefs['source'],prefs['target'],prefs['ai'],level.get()/100)
    for w in (source,target,mode,reload_button):
        w.config(state='disabled')
    action.config(text='停止处理')
    player.start()
action = tk.Button(panel,text='开启消人声',bg=accent,fg='white',activebackground='#b11c43',
    activeforeground='white',relief='flat',pady=10,command=toggle,cursor='hand2',font=('Microsoft YaHei UI',12,'bold'))
action.pack(fill='x',pady=(7,0))
def poll():
    global player
    if player:
        if player.stop.is_set():
            if not any(t.is_alive() for t in player.threads):
                status.config(text=player.error or '已停止。需要时在混合器中把 Apple Music 调回默认输出。')
                player = None
                for w in (source,target,mode):
                    w.config(state='readonly')
                reload_button.config(state='normal')
                action.config(state='normal',text='开启消人声')
                meter['value'] = 0
        else:
            active = time.monotonic()-player.signal<.6
            meter['value'] = min(100,player.peak**.5*110) if active else 0
            status.config(text=player.waiting or (player.status if active or not player.signal else '未收到声音，请检查 Apple Music 的输出设置。'))
    root.after(120,poll)
def close():
    if player:
        player.stop.set()
    save()
    root.destroy()
root.protocol('WM_DELETE_WINDOW',close)
refresh()
poll()
root.deiconify()
root.mainloop()


