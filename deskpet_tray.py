"""Windows notification-area agent UI. Server remains alive while the icon runs."""
import ctypes
import json
import os
from pathlib import Path
import queue
import sys
import threading
from urllib.parse import quote, urlsplit

def app_pair_link(url):
    """Native deep link for one-time pairing; old/no-auth URLs stay web-only."""
    if urlsplit(url).fragment.startswith("pair="):
        return "deskpet://pair?url=" + quote(url, safe="")
    return url


def set_console(show):
    if os.name != "nt":
        return
    ctypes.windll.kernel32.GetConsoleWindow.restype=ctypes.c_void_p
    ctypes.windll.user32.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int]
    hwnd=ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd:
        # Never hide another application's terminal (e.g. PowerShell).
        pids=(ctypes.c_ulong*16)()
        count=ctypes.windll.kernel32.GetConsoleProcessList(pids,16)
        if show or count<=2:
            ctypes.windll.user32.ShowWindow(hwnd,5 if show else 0)

def run_tray(data_dir, stop, server, pair_urls, original_args, health_file=None, sampler=None, *, hidden=False, instance=None, connection_urls=(), paired_count=lambda:0):
    import tkinter as tk
    from tkinter import ttk, messagebox
    import pystray
    from PIL import ImageTk
    from deskpet_icon import make_icon
    from deskpet_startup import get_startup, set_startup, initialize_startup
    import qrcode
    from deskpet_window import build_dashboard, BG, PANEL, TEXT, MUTED, FONT
    from deskpet_desktop import LOG
    from deskpet_update import VERSION, SIGNER_SHA256, fetch_update, launch_update

    root=tk.Tk()
    root.withdraw()
    root_photo=ImageTk.PhotoImage(make_icon(44), master=root)
    events=queue.Queue()
    settings=Path(data_dir)/"agent-settings.json"
    settings.parent.mkdir(parents=True,exist_ok=True)
    try:
        auto=json.loads(settings.read_text(encoding="utf-8")).get("auto_update",True) is not False
    except (OSError,ValueError,AttributeError):
        auto=True
    can_update=bool(getattr(sys,"frozen",False) and SIGNER_SHA256)
    # Test/custom data directories must never register a runner or dev copy at login.
    can_startup=bool(getattr(sys,"frozen",False) and not any(a=="--data-dir" or a.startswith("--data-dir=") for a in original_args))
    startup=False
    if can_startup:
        try:
            startup=initialize_startup(sys.executable,data_dir)
        except OSError as exc:
            print("Startup registration failed:",exc,flush=True)
    busy=False
    driver_busy=False
    bridge_busy=False
    permission_marker=Path(data_dir)/'sensor-permission-prompted-v1'
    driver_marker=Path(data_dir)/'sensor-driver-prompted'
    qr_window=None
    log_window=None
    exiting=False

    def post(fn):
        events.put(fn)

    def notify(text):
        try: icon.notify(text,"DeskPet Agent")
        except Exception: pass

    def toggle():
        nonlocal auto
        auto=not auto
        tmp=settings.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps({"auto_update":auto}),encoding="utf-8")
            os.replace(tmp,settings)
        except OSError:
            auto=not auto
            notify("설정을 저장할 수 없습니다.")
        icon.update_menu()

    def toggle_startup():
        nonlocal startup
        try:
            next_state=get_startup() is None
            set_startup(next_state,sys.executable)
            (Path(data_dir)/"startup-configured").write_text("1",encoding="ascii")
            startup=get_startup() is not None
            notify("Windows 로그인 자동 실행 " + ("ON" if startup else "OFF"))
        except OSError:
            try: startup=get_startup() is not None
            except OSError: pass
            notify("자동 실행 설정을 변경할 수 없습니다.")
        icon.update_menu()

    def quit_agent():
        nonlocal exiting
        if exiting: return
        exiting=True
        stop.set()
        icon.stop()
        root.quit()

    def show_dashboard():
        root.deiconify()
        root.lift()
        root.focus_force()

    def hide_dashboard():
        if qr_window is not None and qr_window.winfo_exists(): qr_window.destroy()
        if log_window is not None and log_window.winfo_exists(): log_window.destroy()
        root.withdraw()

    def show_logs():
        nonlocal log_window
        if log_window is not None and log_window.winfo_exists():
            log_window.lift()
            return
        log_window=tk.Toplevel(root)
        log_window.title("DeskPet · 진단 로그")
        log_window.geometry("720x400")
        output=tk.Text(log_window,bg=BG,fg=TEXT,font=("Consolas",10),wrap="word")
        output.pack(fill="both",expand=True,padx=8,pady=8)
        def refresh_log():
            output.configure(state="normal")
            output.delete("1.0","end")
            output.insert("1.0",LOG.snapshot() or "아직 기록된 로그가 없습니다.")
            output.configure(state="disabled")
            output.see("end")
        ttk.Button(log_window,text="새로 고침",command=refresh_log).pack(pady=(0,8))
        refresh_log()

    def show_pair():
        nonlocal qr_window
        if qr_window is not None and qr_window.winfo_exists():
            qr_window.lift(); return
        urls=pair_urls()
        if not urls: return
        win=tk.Toplevel(root)
        qr_window=win
        win.title("DeskPet · PC 연결")
        win.transient(root)
        win.configure(bg=BG)
        win.iconphoto(True,root_photo)
        win.resizable(False,False)
        tk.Label(win,text="DeskPet 앱 → PC 연결 설정 → QR 스캔",bg=BG,fg=TEXT,font=(FONT,11,"bold")).pack(padx=16,pady=(12,4))
        tk.Label(win,text="일회용 페어링 코드는 발급 후 5분간 유효합니다.",bg=BG,fg=MUTED,font=(FONT,10)).pack(padx=16,pady=4)
        selected=tk.StringVar(value=urls[0])
        picker=ttk.Combobox(win,textvariable=selected,values=urls,state="readonly",width=48)
        picker.pack(padx=16,pady=6)
        mode=tk.StringVar(value="app")
        modes=ttk.Frame(win)
        modes.pack(padx=16,pady=4)
        ttk.Radiobutton(modes,text="앱 연결",variable=mode,value="app").pack(side="left",padx=8)
        ttk.Radiobutton(modes,text="브라우저 연결",variable=mode,value="web").pack(side="left",padx=8)
        image=tk.Label(win)
        image.pack(padx=16,pady=8)
        def redraw(*_):
            qr=qrcode.QRCode(box_size=5,border=4)
            qr.add_data(app_pair_link(selected.get()) if mode.get()=="app" else selected.get())
            qr.make(fit=True)
            im=qr.make_image().convert("RGB")
            image.photo=ImageTk.PhotoImage(im)
            image.configure(image=image.photo)
        picker.bind("<<ComboboxSelected>>",redraw)
        mode.trace_add("write",redraw)
        redraw()
        def copy():
            win.clipboard_clear(); win.clipboard_append(selected.get())
        ttk.Button(win,text="웹 주소 복사",command=copy).pack(pady=6)
        def refresh():
            new=pair_urls()
            picker.configure(values=new)
            selected.set(new[0])
            redraw()
        ttk.Button(win,text="새 페어링 코드",command=refresh).pack(pady=(0,12))
        win.lift()

    def check(manual=False):
        nonlocal busy
        if not can_update:
            if manual: messagebox.showinfo("DeskPet","배포용 서명된 EXE에서 자동 업데이트를 사용할 수 있습니다.")
            return
        if busy:
            if manual: notify("업데이트 확인 중입니다.")
            return
        busy=True
        def task():
            try:
                blocked=None
                if not manual:
                    try: blocked=(Path(data_dir)/"update-blocked.txt").read_text(encoding="utf-8").strip()
                    except OSError: pass
                result=fetch_update(data_dir,blocked)
                post(lambda: complete(result,manual,None))
            except Exception as exc:
                error=str(exc)
                post(lambda: complete(None,manual,error))
        threading.Thread(target=task,daemon=True).start()

    def complete(result,manual,error):
        nonlocal busy
        busy=False
        if exiting: return
        if error:
            if manual: messagebox.showerror("DeskPet 업데이트",error)
            else: print("Update check failed:",error,flush=True)
            return
        if not result:
            if manual: messagebox.showinfo("DeskPet",f"현재 버전 {VERSION} · 업데이트 없음")
            return
        if not auto and not manual: return
        staged,envelope=result
        if manual and not messagebox.askyesno("DeskPet 업데이트",f"{envelope['manifest']['version']} 설치 후 자동 재실행할까요?"):
            return
        try:
            launch_update(staged,envelope,data_dir,original_args)
            notify("업데이트 후 자동으로 다시 실행됩니다.")
            quit_agent()
        except Exception as exc:
            if manual: messagebox.showerror("DeskPet 업데이트",str(exc))
            else: print("Update start failed:",exc,flush=True)

    def setup_driver(manual=False):
        nonlocal driver_busy
        if not can_startup or sampler is None or not sampler.cpu_driver_needed():
            if manual:
                from deskpet_sensors import driver_installed
                state = driver_installed()
                messagebox.showinfo("CPU 온도", ("PawnIO 드라이버가 이미 등록되어 있습니다. 중복 설치하지 않습니다." if state is True else "추가 드라이버 설치가 필요하지 않거나 아직 센서를 확인 중입니다.") + "\n센서 상태: " + (str(sampler.sensor_status) if sampler else "unknown"))
            return
        if driver_busy: return
        if not manual and driver_marker.exists(): return
        try: driver_marker.write_text("1", encoding="ascii")
        except OSError:
            if not manual: return
        if not messagebox.askyesno("CPU 온도 센서",
                "CPU 온도 센서 접근에 공식 PawnIO 드라이버가 필요합니다.\n"
                "공식 설치 파일을 다운로드하고 Windows 관리자 승인 화면을 표시할까요?\n"
                "설치하지 않아도 PC 모니터는 계속 작동합니다."):
            return
        driver_busy=True
        def task():
            try:
                from deskpet_sensors import install_driver
                install_driver()
                sampler.sensor_reader.restart()
                post(lambda: driver_done(None))
            except Exception as exc:
                error=str(exc)
                post(lambda: driver_done(error))
        threading.Thread(target=task,daemon=True).start()

    def driver_done(error):
        nonlocal driver_busy
        driver_busy=False
        if exiting: return
        if error: messagebox.showerror("CPU 온도 드라이버", error)
        else: notify("드라이버 설치 완료. CPU 온도를 다시 확인합니다.")

    def setup_permission(manual=False, remove=False):
        nonlocal bridge_busy
        if not can_startup or sampler is None or bridge_busy:
            return
        from deskpet_sensors import driver_installed
        if not remove and driver_installed() is not True:
            if manual: setup_driver(True)
            return
        if not manual and (sampler.sensor_status != "permission_required" or sampler.cpu_temp_source == "lhm" or permission_marker.exists()):
            return
        try: permission_marker.write_text("1",encoding="ascii")
        except OSError:
            if not manual: return
        msg = ("자동 CPU 온도 수집 작업을 제거할까요? 관리자 승인이 필요합니다." if remove else
               "CPU 온도 수집 전용 모듈을 Program Files에 설치하고 로그인 시 자동 실행합니다.\n"
               "최초 1회 관리자 승인이 필요하며 DeskPet 네트워크 서버는 일반 권한으로 유지됩니다.\n"
               "현재 로그인한 관리자 계정으로 승인해 주세요. 진행할까요?")
        if not messagebox.askyesno("CPU 온도 권한",msg): return
        bridge_busy=True
        def task():
            try:
                from deskpet_sensor_bridge import setup_bridge
                setup_bridge(remove)
                sampler.sensor_reader.restart()
                post(lambda: bridge_done(None, remove))
            except Exception as exc:
                error=str(exc)
                post(lambda: bridge_done(error, remove))
        threading.Thread(target=task,daemon=True).start()

    def bridge_done(error, remove):
        nonlocal bridge_busy
        bridge_busy=False
        if exiting: return
        if error: messagebox.showerror("CPU 온도 권한", error)
        else: notify("CPU 온도 자동 수집 해제" if remove else "CPU 온도 권한 설정 완료. 센서를 확인합니다.")

    def check_driver():
        if exiting: return
        if can_startup:
            if not driver_marker.exists():
                setup_driver()
            setup_permission()
            root.after(15000,check_driver)

    def show_sensor_licenses():
        p=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))/"sensors"/"licenses"
        if p.is_dir():
            os.startfile(str(p))
        else:
            messagebox.showinfo("DeskPet", "라이선스는 GitHub 저장소 sensor/licenses에서 확인하세요.")

    connection = "\n".join(f"{label}  {url}" for label,url in connection_urls if label in ("Tailscale","LAN")) or "\n".join(url for _,url in connection_urls[:1])
    # Limit the dashboard to two addresses; the QR selector lists all adapters.
    connection="\n".join(connection.splitlines()[:2])
    dashboard=build_dashboard(root,VERSION,root_photo,show_pair=show_pair,check_update=lambda:check(True),
        toggle_auto=toggle,toggle_startup=toggle_startup,setup_permission=lambda:setup_permission(True),
        setup_driver=lambda:setup_driver(True),remove_permission=lambda:setup_permission(True,True),
        show_logs=show_logs,quit_agent=quit_agent,hide=hide_dashboard,can_update=can_update,can_startup=can_startup)
    def refresh_dashboard():
        if exiting: return
        if root.state()!="withdrawn":
            source=getattr(sampler,"cpu_temp_source","unavailable")
            state=getattr(sampler,"sensor_status","waiting")
            if source=="embedded_lhm": detail="내장 CPU 센서 · 정상 측정 중"
            elif source in ("lhm","wmi","psutil"): detail=f"{source.upper()} · 측정 중"
            elif state=="permission_required": detail="최초 1회 CPU 온도 권한 설정 필요"
            elif state=="driver_missing": detail="PawnIO 드라이버 설치 필요"
            else: detail="측정 대기 / 사용 불가"
            dashboard(sampler.snapshot() if sampler else None,connection=connection,paired=paired_count(),
                      auto=auto,startup=startup,sensor=detail,busy=busy)
        root.after(1000,refresh_dashboard)

    img=make_icon(64)
    def item(label,fn,**kw):
        return pystray.MenuItem(label,lambda *_:post(fn),**kw)
    icon=pystray.Icon("DeskPetAgent",img,f"DeskPet Agent {VERSION}",
        pystray.Menu(item("관리 화면 열기",show_dashboard,default=True),
                     item("PC 연결 / QR",lambda:(show_dashboard(),show_pair())),
                     item("지금 업데이트 확인",lambda:check(True),enabled=can_update),
                     item("자동 업데이트",toggle,checked=lambda _: auto,enabled=can_update),
                     item("Windows 로그인 시 자동 실행",toggle_startup,checked=lambda _: startup,enabled=can_startup),
                     item("CPU 온도 드라이버 설정",lambda:setup_driver(True),enabled=can_startup),
                     item("CPU 온도 권한 설정",lambda:setup_permission(True),enabled=can_startup),
                     item("CPU 온도 자동 수집 해제",lambda:setup_permission(True,True),enabled=can_startup),
                     item("센서 오픈소스 라이선스",show_sensor_licenses),
                     item("진단 로그",lambda:(show_dashboard(),show_logs())),
                     item("종료",quit_agent)))
    def drain():
        if exiting:return
        try:
            while True:
                fn=events.get_nowait()
                try: fn()
                except Exception as exc: notify(str(exc))
        except queue.Empty: pass
        if instance and instance.requested():
            show_dashboard()
        if not exiting: root.after(120,drain)
    def scheduled():
        if exiting:return
        if auto: check()
        root.after(24*60*60*1000,scheduled)
    def ready(tray):
        tray.visible=True
        def finish():
            if not hidden: show_dashboard()
            else: root.withdraw()
            refresh_dashboard()
            if health_file: Path(health_file).write_text("ready",encoding="utf-8")
            root.after(15000,scheduled)
            root.after(15000,check_driver)
        post(finish)
    try:
        icon.run_detached(setup=ready)
        root.after(100,drain)
        root.mainloop()
    finally:
        icon.stop()
        root.destroy()


