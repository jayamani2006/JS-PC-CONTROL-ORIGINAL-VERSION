import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
import threading, asyncio, os, socket, datetime, json, sys, subprocess, re
import psutil, pygetwindow as gw, nest_asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes
import pygame, pystray, winreg
from pystray import MenuItem as item
from PIL import Image as PILImage

nest_asyncio.apply()

# ================= PATHS =================
BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
RESOURCES = os.path.join(BASE_DIR, "Resources")
LOGO_PATH = os.path.join(RESOURCES, "Images", "logo.png")
ICON_PATH = os.path.join(RESOURCES, "Images", "icon.ico")
CONNECT_SOUND = os.path.join(RESOURCES, "Audio", "Connected.mp3")
DISCONNECT_SOUND = os.path.join(RESOURCES, "Audio", "Disconnected.mp3")
GUIDE_PATH = os.path.join(BASE_DIR, "guide.pdf")
SETTINGS_FILE = os.path.join(BASE_DIR, "bot_settings.json")
DEVICE_NAME = socket.gethostname()
APP_NAME = "JSPCCONTROL"

# ================= STARTUP & INTERNET UTILS =================
def set_startup(state=True):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        if state: winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, sys.executable)
        else:
            try: winreg.DeleteValue(key, APP_NAME)
            except: pass
        winreg.CloseKey(key)
    except: pass

def is_connected():
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=3)
        return True
    except OSError: return False

# ================= JSON STORAGE =================
def load_bots():
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("bots", [])
    except: pass
    return []

def save_bot(token, chat_id):
    # Only keep the last valid connection for auto-reconnect
    bots = [{"token": token, "chat_id": str(chat_id)}]
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump({"bots": bots}, f, indent=2)

def wipe_json():
    """Wipes settings so bot won't auto-connect on next boot after manual disconnect."""
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"bots": []}, f, indent=2)
    except: pass

# ================= SYSTEM UTILITIES =================
def play_audio(file_path):
    try:
        if os.path.exists(file_path):
            pygame.mixer.init()
            pygame.mixer.music.load(file_path)
            pygame.mixer.music.play()
    except: pass

def now_time(): return datetime.datetime.now().strftime("%H:%M:%S")

def battery_status():
    b = psutil.sensors_battery()
    status = "🔌 Charging" if (b and b.power_plugged) else "🔋 Disconnected"
    pct = b.percent if b else "0"
    return f"Battery: {pct}%\nStatus: {status}\n\n🕒 {now_time()}"

def wifi_status():
    try:
        out = subprocess.check_output("netsh wlan show interfaces", shell=True).decode(errors="ignore")
        ssid = re.search(r"SSID\s*:\s*(.*)", out)
        return f"📶 WiFi: {ssid.group(1).strip()}\n\n🕒 {now_time()}" if ssid else "📶 WiFi: Disconnected"
    except: return "📶 WiFi: Error"

def bluetooth_status():
    try:
        svc = subprocess.check_output(['powershell', 'Get-Service bthserv | Select -Expand Status'], shell=True).decode().strip()
        state = "🟢 ON" if "Running" in svc else "🔴 OFF"
        return f"🔵 Bluetooth: {state}\n\n🕒 {now_time()}"
    except: return "🔵 Bluetooth: Error"

# ================= BOT ENGINE =================
class BotEngine:
    def __init__(self):
        self.application = None
        self.is_running = False

    async def start(self, token, chat_id):
        self.is_running = True
        while self.is_running:
            if not is_connected():
                await asyncio.sleep(5)
                continue
            try:
                self.application = ApplicationBuilder().token(token).build()
                self.application.add_handler(CommandHandler("start", self.cmd_start))
                self.application.add_handler(CallbackQueryHandler(self.buttons))
                await self.application.initialize()
                await self.application.start()
                await self.application.updater.start_polling()

                play_audio(CONNECT_SOUND)
                await self.application.bot.send_message(chat_id=chat_id, text=f"🚀 JS PC CONTROL Online\nDevice: {DEVICE_NAME}")

                while self.is_running and is_connected():
                    await asyncio.sleep(1)

                if not self.is_running: # Manual disconnect logic
                    try: await self.application.bot.send_message(chat_id=chat_id, text="❌ JS PC CONTROL Offline")
                    except: pass
                    play_audio(DISCONNECT_SOUND)

                await self.application.updater.stop()
                await self.application.stop()
                await self.application.shutdown()
                if not self.is_running: break
            except: await asyncio.sleep(5)

    async def cmd_start(self, update, context):
        await update.message.reply_text("🏠 Main Menu", reply_markup=self.main_menu())

    async def buttons(self, update, context):
        q = update.callback_query
        try: await q.answer()
        except: pass 
        d = q.data
        if d == "connection": await q.edit_message_text("🔌 Connection Status", reply_markup=self.connection_menu())
        elif d == "system": await q.edit_message_text("🖥 System Control", reply_markup=self.system_menu())
        elif d == "battery": await q.edit_message_text(battery_status(), reply_markup=self.connection_menu())
        elif d == "wifi": await q.edit_message_text(wifi_status(), reply_markup=self.connection_menu())
        elif d == "bluetooth": await q.edit_message_text(bluetooth_status(), reply_markup=self.connection_menu())
        elif d == "back": await q.edit_message_text("🏠 Main Menu", reply_markup=self.main_menu())
        elif d in ["lock", "shutdown", "sleep", "restart", "signout", "tabs"]:
            await q.edit_message_text(f"⚠️ Confirm {d}?", reply_markup=self.confirm_menu(d))
        elif d.endswith("_yes"):
            action = d.replace("_yes", "")
            if action == "tabs":
                for w in gw.getAllWindows():
                    if w.title and w.title not in ["", "Program Manager"]:
                        try: w.close()
                        except: pass
                await q.edit_message_text("✅ Tabs closed.", reply_markup=self.system_menu())
            else:
                cmds = {"lock": "rundll32 user32.dll,LockWorkStation", "shutdown": "shutdown /s /t 1", 
                        "restart": "shutdown /r /t 1", "sleep": "rundll32 powrprof.dll,SetSuspendState 0,1,0", "signout": "shutdown /l"}
                await q.edit_message_text(f"🔴 Executing {action}...")
                os.system(cmds[action])
        elif d.endswith("_no"): await q.edit_message_text("❌ Cancelled.", reply_markup=self.system_menu())

    def main_menu(self): return InlineKeyboardMarkup([[InlineKeyboardButton("🔌 Connection", callback_data="connection")], [InlineKeyboardButton("🖥 System", callback_data="system")]])
    def connection_menu(self): return InlineKeyboardMarkup([[InlineKeyboardButton("Battery", callback_data="battery")], [InlineKeyboardButton("WiFi", callback_data="wifi")], [InlineKeyboardButton("Bluetooth", callback_data="bluetooth")], [InlineKeyboardButton("⬅ Back", callback_data="back")]])
    def system_menu(self):
        btns = ["lock", "shutdown", "sleep", "restart", "signout", "tabs"]
        return InlineKeyboardMarkup([[InlineKeyboardButton(b.capitalize(), callback_data=b)] for b in btns] + [[InlineKeyboardButton("⬅ Back", callback_data="back")]])
    def confirm_menu(self, a): return InlineKeyboardMarkup([[InlineKeyboardButton("✅ Yes", callback_data=f"{a}_yes"), InlineKeyboardButton("❌ No", callback_data=f"{a}_no")], [InlineKeyboardButton("⬅ Back", callback_data="system")]])

bot_engine = BotEngine()

# ================= GUI LOGIC =================
def connect_bot(token, chat_id):
    if not token or not chat_id:
        messagebox.showwarning("Error", "Token & Chat ID required")
        return
    if bot_engine.is_running: return
    def run():
        try:
            save_bot(token, chat_id) # Save to allow auto-reconnect on boot
            root.after(0, lambda: update_ui_state(True))
            asyncio.run(bot_engine.start(token, chat_id))
        except Exception as e:
            bot_engine.is_running = False
            root.after(0, lambda: update_ui_state(False))
    threading.Thread(target=run, daemon=True).start()

def disconnect_bot():
    bot_engine.is_running = False
    wipe_json() # User manually stopped, so don't auto-reconnect on next boot
    update_ui_state(False)

def update_ui_state(running):
    conn_btn.config(state=tk.DISABLED if running else tk.NORMAL, bg="grey" if running else "#aaffaa")
    disc_btn.config(state=tk.NORMAL if running else tk.DISABLED, bg="#ffaaaa" if running else "grey")
    status_label.config(text="Status: Connected" if running else "Status: Disconnected", fg="green" if running else "red")

def switch_bot():
    bots = load_bots()
    if not bots: return
    w = tk.Toplevel(root)
    w.title("Switch")
    for b in bots:
        tk.Button(w, text=f"ID: {b['chat_id']}", command=lambda t=b["token"], c=b["chat_id"]: (
            token_e.delete(0, tk.END), token_e.insert(0, t),
            chat_e.delete(0, tk.END), chat_e.insert(0, c),
            connect_bot(t, c), w.destroy())).pack(pady=5)

# ================= WINDOW =================
root = tk.Tk()
root.title("JS PC CONTROL")
root.geometry("450x650")
if os.path.exists(ICON_PATH): root.iconbitmap(ICON_PATH)

# BRANDED TITLE LABEL
tk.Label(root, text="JS PC CONTROL", font=("Verdana", 22, "bold italic"), fg="#A0522D").pack(pady=(10, 0))

try:
    logo_img = Image.open(LOGO_PATH).resize((150, 150))
    logo = ImageTk.PhotoImage(logo_img)
    tk.Label(root, image=logo).pack(pady=5)
except: pass

tk.Label(root, text="Bot Token", font=("Arial", 10, "bold")).pack()
token_e = tk.Entry(root, width=50)
token_e.pack(pady=2)
tk.Label(root, text="Chat ID", font=("Arial", 10, "bold")).pack()
chat_e = tk.Entry(root, width=50)
chat_e.pack(pady=2)

status_label = tk.Label(root, text="Status: Disconnected", fg="red", font=("Arial", 10, "bold"))
status_label.pack(pady=10)

conn_btn = tk.Button(root, text="Connect Bot", width=25, bg="#aaffaa", command=lambda: connect_bot(token_e.get(), chat_e.get()))
conn_btn.pack(pady=5)
disc_btn = tk.Button(root, text="Disconnect Bot", width=25, bg="grey", state=tk.DISABLED, command=disconnect_bot)
disc_btn.pack(pady=5)

tk.Button(root, text="Switch Bot", width=25, command=switch_bot).pack(pady=5)
tk.Button(root, text="Open Guide", width=25, command=lambda: os.startfile(GUIDE_PATH)).pack(pady=5)
tk.Button(root, text="Exit App", width=25, command=lambda: os._exit(0)).pack(pady=10)

def tray():
    try: img = PILImage.open(LOGO_PATH).resize((64, 64))
    except: img = PILImage.new("RGB", (64, 64), color=(255, 255, 255))
    icon = pystray.Icon("JSPCC", img, "JS PC CONTROL", (item("Open GUI", lambda: root.after(0, root.deiconify)), item("Disconnect", disconnect_bot), item("Exit", lambda i, j: os._exit(0))))
    icon.run()

# Initialization Logic
set_startup(True)
saved = load_bots()
if saved:
    # Auto-Connect if a session was active before shutdown
    t_val = saved[-1]["token"]
    c_val = saved[-1]["chat_id"]
    token_e.insert(0, t_val)
    chat_e.insert(0, c_val)
    threading.Thread(target=lambda: asyncio.run(bot_engine.start(t_val, c_val)), daemon=True).start()
    update_ui_state(True)
    if getattr(sys, 'frozen', False): root.withdraw() # Start silent if EXE
else:
    # First time / Manual Disconnect state: Start visible and empty
    root.deiconify()

root.protocol('WM_DELETE_WINDOW', lambda: root.withdraw())
threading.Thread(target=tray, daemon=True).start()
root.mainloop()
