"""Native Tk desktop dashboard, backed by the existing tray agent."""
import math
import tkinter as tk
from tkinter import ttk

BG = "#101c21"
PANEL = "#17282e"
EDGE = "#29424a"
TEXT = "#eaf6f4"
MUTED = "#9eb7ba"
ACCENT = "#80e7cc"
FONT = "Segoe UI"


def fmt(value, unit=""):
    if type(value) not in (int, float) or not math.isfinite(value):
        return "—"
    return f"{value:.0f}{unit}"


def build_dashboard(root, version, image, *, show_pair, check_update, toggle_auto,
                    toggle_startup, setup_permission, setup_driver, remove_permission,
                    show_logs, quit_agent, hide, can_update, can_startup):
    root.title("DeskPet Agent")
    root.configure(bg=BG)
    root.geometry("800x560")
    root.minsize(760, 540)
    root.iconphoto(True, image)
    root.protocol("WM_DELETE_WINDOW", hide)
    root.columnconfigure(0, weight=1)
    root.rowconfigure(1, weight=1)

    def label(parent, text="", size=10, color=TEXT, bg=PANEL, bold=False, **kw):
        return tk.Label(parent, text=text, fg=color, bg=bg, font=(FONT, size, "bold" if bold else "normal"), **kw)

    def button(parent, text, command, primary=False, enabled=True):
        return tk.Button(parent, text=text, command=command, fg=BG if primary else TEXT,
                         bg=ACCENT if primary else "#243b42", activebackground="#b1f3e1" if primary else "#38545b",
                         activeforeground=BG if primary else TEXT, disabledforeground="#829397",
                         font=(FONT, 10, "bold" if primary else "normal"), relief="flat", borderwidth=0,
                         padx=12, pady=7, cursor="hand2", state="normal" if enabled else "disabled")

    header=tk.Frame(root,bg=BG)
    header.grid(row=0,column=0,sticky="ew",padx=22,pady=(18,12))
    label(header,image=image,bg=BG).pack(side="left",padx=(0,10))
    brand=tk.Frame(header,bg=BG); brand.pack(side="left")
    label(brand,"DeskPet Agent",22,bg=BG,bold=True).pack(anchor="w")
    label(brand,f"PC 상태 모니터  ·  {version}",10,MUTED,BG).pack(anchor="w")
    status=label(header,"●  서버 실행 중",11,ACCENT,BG,bold=True)
    status.pack(side="right")

    body=tk.Frame(root,bg=BG)
    body.grid(row=1,column=0,sticky="nsew",padx=22)
    for c in range(3): body.columnconfigure(c,weight=1,uniform="metrics")
    body.rowconfigure(1,weight=1)
    metric=[]
    for col,name in enumerate(("CPU","GPU","RAM")):
        frame=tk.Frame(body,bg=PANEL,highlightthickness=1,highlightbackground=EDGE)
        frame.grid(row=0,column=col,sticky="nsew",padx=((0,5) if col==0 else (5,0) if col==2 else (5,5)),pady=(0,12))
        label(frame,name,11,MUTED,bold=True).pack(anchor="w",padx=14,pady=(10,0))
        value=label(frame,"—",27,bold=True);value.pack(anchor="w",padx=14)
        strip=tk.Canvas(frame,bg=PANEL,height=5,highlightthickness=0)
        strip.pack(fill="x",padx=14,pady=(3,5))
        sub=label(frame,"측정 대기",10,MUTED);sub.pack(anchor="w",padx=14,pady=(0,9))
        metric.append((value,sub,strip))

    left=tk.Frame(body,bg=PANEL,highlightthickness=1,highlightbackground=EDGE)
    left.grid(row=1,column=0,columnspan=2,sticky="nsew",padx=(0,5))
    right=tk.Frame(body,bg=PANEL,highlightthickness=1,highlightbackground=EDGE)
    right.grid(row=1,column=2,sticky="nsew",padx=(5,0))
    label(left,"PC 연결",13,bold=True).pack(anchor="w",padx=15,pady=(12,3))
    address=label(left,"",11,ACCENT,justify="left",anchor="w")
    address.pack(fill="x",padx=15,pady=(3,0))
    peers=label(left,"등록된 기기 —",10,MUTED)
    peers.pack(anchor="w",padx=15,pady=(5,8))
    button(left,"QR 연결 / 주소 복사",show_pair,True).pack(anchor="w",padx=15)
    label(left,"기존 연결은 유지됩니다.",10,MUTED).pack(anchor="w",padx=15,pady=(8,6))
    ttk.Separator(left).pack(fill="x",padx=15,pady=4)
    label(left,"CPU 온도 센서",12,bold=True).pack(anchor="w",padx=15,pady=(4,2))
    sensor_status=label(left,"센서 확인 중",10,MUTED,wraplength=450,justify="left")
    sensor_status.pack(anchor="w",padx=15,pady=(0,5))
    sensor_actions=tk.Frame(left,bg=PANEL);sensor_actions.pack(anchor="w",padx=15,pady=(0,10))
    button(sensor_actions,"권한 설정",setup_permission,enabled=can_startup).pack(side="left",padx=(0,5))
    button(sensor_actions,"드라이버",setup_driver,enabled=can_startup).pack(side="left",padx=(0,5))
    button(sensor_actions,"자동 수집 해제",remove_permission,enabled=can_startup).pack(side="left")

    label(right,"설정",13,bold=True).pack(anchor="w",padx=13,pady=(12,6))
    av=tk.BooleanVar(root); sv=tk.BooleanVar(root)
    def checkbox(text,var,command,enabled):
        return tk.Checkbutton(right,text=text,variable=var,command=command,state="normal" if enabled else "disabled",
                              bg=PANEL,fg=TEXT,selectcolor="#233d43",activebackground=PANEL,activeforeground=ACCENT,
                              disabledforeground=MUTED,font=(FONT,10),anchor="w",highlightthickness=0)
    checkbox("자동 업데이트",av,toggle_auto,can_update).pack(fill="x",padx=9,pady=2)
    checkbox("Windows 자동 실행",sv,toggle_startup,can_startup).pack(fill="x",padx=9,pady=2)
    button(right,"업데이트 확인",check_update,enabled=can_update).pack(fill="x",padx=13,pady=(10,5))
    update_status=label(right,"",9,MUTED,wraplength=178,justify="left")
    update_status.pack(fill="x",padx=13)
    button(right,"진단 로그",show_logs).pack(fill="x",padx=13,pady=(9,9))

    bottom=tk.Frame(root,bg=BG);bottom.grid(row=2,column=0,sticky="ew",padx=22,pady=12)
    label(bottom,"창을 닫아도 트레이에서 계속 실행됩니다.",10,MUTED,BG).pack(side="left")
    button(bottom,"트레이로 숨기기",hide).pack(side="right")
    button(bottom,"종료",quit_agent).pack(side="right",padx=(0,7))

    def update(snapshot, *, connection, paired, auto, startup, sensor, busy):
        av.set(auto);sv.set(startup)
        address.configure(text=connection)
        peers.configure(text=f"등록된 기기  {paired}대")
        sensor_status.configure(text=sensor)
        update_status.configure(text="업데이트 확인 / 다운로드 중…" if busy else f"현재 버전 {version}")
        data=snapshot or {}
        cpu=data.get("cpu") or {};ram=data.get("memory") or {}
        gpus=data.get("gpus") or []
        def maximum(key):
            values=[g.get(key) for g in gpus if type(g.get(key)) in (int,float) and math.isfinite(g[key])]
            return max(values,default=None)
        vals=(cpu.get("usage_pct"),maximum("usage_pct"),ram.get("usage_pct"))
        temps=(cpu.get("temp_c"),maximum("temp_c"),None)
        for i,(value,desc,strip) in enumerate(metric):
            pct=vals[i];temp=temps[i]
            color="#ff817c" if (temp is not None and temp>=85) or (pct is not None and pct>=90) else "#ffd080" if (temp is not None and temp>=75) or (pct is not None and pct>=75) else ACCENT
            value.configure(text=fmt(pct,"%"),fg=TEXT if pct is None else color)
            desc.configure(text=("온도 "+fmt(temp,"°C")) if i<2 else "메모리 사용률")
            strip.delete("all")
            w=max(1,strip.winfo_width())
            strip.create_rectangle(0,0,w,5,fill=EDGE,width=0)
            if pct is not None: strip.create_rectangle(0,0,w*max(0,min(100,pct))/100,5,fill=color,width=0)
    root.update_idletasks()
    # Respect the actual system font/DPI request instead of clipping controls.
    width=max(800,root.winfo_reqwidth()+12)
    height=max(560,root.winfo_reqheight()+12)
    root.minsize(min(width,root.winfo_screenwidth()-48),min(height,root.winfo_screenheight()-80))
    root.geometry(f"{min(width,root.winfo_screenwidth()-48)}x{min(height,root.winfo_screenheight()-80)}")
    return update
