# This is a sample Python script.

# Press Shift+F10 to execute it or replace it with your code.
# Press Double Shift to search everywhere for classes, files, tool windows, actions, and settings.

import serial
import os
import hashlib
import os
import sys

# import xlrd
import time
import datetime

# from past.builtins import unicode

from xls_dict import *
import tkinter as tk
from tkinter import filedialog
from tkinter import *
import tkinter.messagebox
import json
import _thread
import glob
from subprocess import run
from tkinter import ttk
# import rich
# from rich.progress import track
# from rich.progress import Progress

# 程序所在目录：保证 com_tool 只在“外面”一层（与 dist 同级）
# - 打包成 exe 且 exe 在 dist 目录内时，用 dist 的上一级；复制 exe 到别处时用 exe 所在目录
# - 用 Python 运行时用 main.py 所在目录
if getattr(sys, 'frozen', False):
    _exe_dir = os.path.dirname(sys.executable)
    if os.path.basename(_exe_dir) == 'dist':
        _BASE_DIR = os.path.dirname(_exe_dir)  # 与 dist 同级
    else:
        _BASE_DIR = _exe_dir
else:
    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))

COM_TOOL_DIR = os.path.join(_BASE_DIR, "com_tool")
Rev_history_file = os.path.join(COM_TOOL_DIR, "Rev_history.txt")
REMARK_FILE = os.path.join(COM_TOOL_DIR, "device_remark.txt")
MAX_FW_LOG_FILES = 2  # 最多保留的 fw_log 文件数量
# 当前本次抓取使用的日志文件路径（由 start_capture_thread 在每次 start 时设置）
current_log_filename = ""
# 兼容旧逻辑（如 select_fw_log_file、increment 等）
filename = os.path.join(COM_TOOL_DIR, "fw_log.txt")

portx = "COM3"
bps = 921600
timex = 2
stop_capture_var = 0
capture_threading_running = 0
fw_parse_threading_running = 0
window = tk.Tk()
window.title("fw log capture")
window.geometry('600x600')


# start_stop_button

def print_hi(name):
    # Use a breakpoint in the code line below to debug your script.
    print(f'Hi, {name}')  # Press Ctrl+F8 to toggle the breakpoint.


def convert_byte_to_String(bytes_array, count_k):
    k = 0
    str_arr = ''
    while k < count_k:
        str_arr = str_arr + '{:02x}'.format(bytes_array[k]) + ' '
        k = k + 1
    return str_arr


g_timestamp = ''
del_time = 0
parse_done = 0


def get_time():
    now1 = time.time_ns()
    time_int = now1 / (10 ** 9)
    time_tail = time_int - int(time_int)
    time_tail_str = '{0:.6f}'.format(time_tail)
    Date = datetime.datetime.fromtimestamp(time_int)
    ret_time = '{}'.format(Date.strftime('%Y-%m-%d %H:%M:%S')) + time_tail_str[1:] + ' '
    print(ret_time)
    text.insert(END, ret_time)
    return ret_time


def sanitize_for_filename(s):
    """将设备名称中不适合做文件名的字符替换为下划线。"""
    if not s or not str(s).strip():
        return ""
    invalid = r'\/:*?"<>|'
    out = str(s).strip()
    for c in invalid:
        out = out.replace(c, '_')
    return out


def get_log_filename_by_time(device_name=""):
    """生成以开始抓取时间（到分钟）+ 设备名称命名的日志文件名，例如 20260317_14_38_#312_BT_fw_log.txt"""
    now = datetime.datetime.now()
    time_part = now.strftime("%Y%m%d_%H_%M")
    safe_name = sanitize_for_filename(device_name)
    if safe_name:
        return "{}_{}_BT_fw_log.txt".format(time_part, safe_name)
    return "{}_BT_fw_log.txt".format(time_part)


def ensure_com_tool_and_rotate_logs():
    """确保 com_tool 目录存在，并清理日志文件：
    - 删除旧格式 fw_log.txt
    - 只保留最新的 MAX_FW_LOG_FILES 个 *_BT_fw_log.txt
    """
    os.makedirs(COM_TOOL_DIR, exist_ok=True)

    # 1）如果还遗留旧格式 fw_log.txt，直接删掉，避免混淆
    legacy_fw_log = os.path.join(COM_TOOL_DIR, "fw_log.txt")
    if os.path.exists(legacy_fw_log):
        try:
            os.remove(legacy_fw_log)
        except OSError:
            pass

    # 2）只把新格式 *_BT_fw_log.txt 当作“真正的日志文件”
    pattern = "*_BT_fw_log.txt"
    log_files = glob.glob(os.path.join(COM_TOOL_DIR, pattern))

    if len(log_files) > MAX_FW_LOG_FILES:
        # 按修改时间排序，最先修改的在前
        log_files.sort(key=lambda p: os.path.getmtime(p))
        # 删除最旧的，直到只剩 MAX_FW_LOG_FILES 个
        to_remove = len(log_files) - MAX_FW_LOG_FILES
        for i in range(to_remove):
            try:
                os.remove(log_files[i])
            except OSError:
                pass


def get_last_dir():
    try:
        with open("last_dir.json") as dir_fp:
            last_dir = json.load(dir_fp)
            print("load last_dir = {}".format(last_dir))
            return last_dir
    except FileNotFoundError:
        '''just a Format, there are no FileNotFoundError '''
        print('last_dir.json FileNotFoundError return C ')
        return 'C:'
    except json.decoder.JSONDecodeError:
        print('jason is empty')
        return 'C:'


def store_dir(last_dir):
    try:
        with open("last_dir.json", 'w') as dir_fp:
            json.dump(last_dir, dir_fp)
    except FileNotFoundError:
        '''just a Format, there are no FileNotFoundError '''
        print('there are no FileNotFoundError')
    else:
        print("{} store success".format(last_dir))


def get_last_serial():
    try:
        with open("last_serial.json") as dir_fp:
            last_dir = json.load(dir_fp)
            print("load last_serial = {}".format(last_dir))
            return last_dir
    except FileNotFoundError:
        '''just a Format, there are no FileNotFoundError '''
        print('last_dir.json FileNotFoundError return C ')
        return 'COM3'
    except json.decoder.JSONDecodeError:
        print('jason is empty')
        return 'COM3'


def store_serial(last_dir):
    try:
        with open("last_serial.json", 'w') as dir_fp:
            json.dump(last_dir, dir_fp)
    except FileNotFoundError:
        '''just a Format, there are no FileNotFoundError '''
        print('there are no FileNotFoundError')
    else:
        print("{} store success".format(last_dir))


def get_last_rate():
    try:
        with open("last_rate.json") as rate_fp:
            last_rate = json.load(rate_fp)
            print("load last_rate = {}".format(last_rate))
            return last_rate
    except FileNotFoundError:
        '''just a Format, there are no FileNotFoundError '''
        print('last_rate.json FileNotFoundError return C ')
        return '600'
    except json.decoder.JSONDecodeError:
        print('jason is empty')
        return '600'


def store_rate(last_rate):
    try:
        with open("last_rate.json", 'w') as rate_fp:
            json.dump(last_rate, rate_fp)
    except FileNotFoundError:
        '''just a Format, there are no FileNotFoundError '''
        print('there are no FileNotFoundError')
    else:
        print("{} store success".format(last_rate))

def load_remark():
    if os.path.exists(REMARK_FILE):
        with open(REMARK_FILE, 'r', encoding='utf-8') as f:
            return f.read().strip()
    return ""

def save_remark(*args):
    with open(REMARK_FILE, 'w', encoding='utf-8') as f:
        f.write(var_device_remark.get())

# 初始化设备备注变量
var_device_remark = tk.StringVar()
var_device_remark.set(load_remark())
var_device_remark.trace_add("write", save_remark)


def select_fw_log_file():
    global filename
    filenames11 = filename
    print("open a fw log file")
    print(filename)
    # print(get_last_dir())
    # last_dir = get_last_dir()
    filename = tk.filedialog.askopenfilename(initialdir='', title="请选择fw log 文件",
                                             filetypes=(("文本文件", "*.txt"), ("所有文件", "*.*")))
    print("filename = {}".format(filename))
    if filename == '':
        filename = filenames11

    local_dir = os.path.dirname(os.path.abspath(filename))
    # store_dir(local_dir)
    print("local_dir = {}".format(local_dir))


def showMessage(info):
    tkinter.messagebox.showinfo(title='Amlogic', message=info)


def start_capture():
    global portx
    global stop_capture_var
    global capture_threading_running
    global current_log_filename
    stop_capture_var = 0
    dev_name = var_device_remark.get().strip() if var_device_remark.get() else ""
    log_path = current_log_filename if current_log_filename else os.path.join(COM_TOOL_DIR, get_log_filename_by_time(dev_name))
    print_hi('PyCharm start_capture')
    text.insert(END, 'PyCharm start_capture\n')
    text.insert(END, 'log file: {}\n'.format(log_path))
    text.yview_moveto(1)
    fw_log = open(log_path, "w", encoding="utf-8")
    portx = var_serial_name.get()
    print(portx)
    store_serial(portx)
    # 使用 timeout 避免 read 长时间阻塞，以便能响应 stop，从而 stop 后可以再次 start
    ser = serial.Serial(portx, bps, timeout=1)

    print("------------")
    try:
        while True:
            if stop_capture_var == 1:
                print('stop capture')
                text.insert(END, 'stop capture\n')
                text.yview_moveto(1)
                break
            count = ser.in_waiting
            if count:
                print('count = {}'.format(count))
                text.insert(END, 'count = {}\n'.format(count))
                text.yview_moveto(1)
                out = ser.read(count)
                fw_log.write(get_time())
                str_to_write = convert_byte_to_String(out, count)
                fw_log.write(str_to_write)
            else:
                time.sleep(0.05)
    finally:
        capture_threading_running = 0
        fw_log.close()
        try:
            ser.close()
        except Exception:
            pass
        time.sleep(0.3)

    print("end")


def open_com_tool_dir():
    """直接打开 com_tool 目录（便于查看 fw_log.txt 等文件）。"""
    dir_path = os.path.abspath(COM_TOOL_DIR)
    if not os.path.isdir(dir_path):
        os.makedirs(dir_path, exist_ok=True)
    if sys.platform == 'win32':
        os.startfile(dir_path)
    elif sys.platform == 'darwin':
        run(['open', dir_path])
    else:
        run(['xdg-open', dir_path])


def start_capture_thread():
    global capture_threading_running
    global fw_parse_threading_running
    global current_log_filename
    if capture_threading_running == 1:
        print('capture threading is already running')
        showMessage("fw log capture is already running\n"
                    "重新抓取请先点击stop，再点击start")
        return
    # 本次 start 使用的日志文件名：开始时间（到分钟）+ 设备名称 + BT_fw_log.txt
    ensure_com_tool_and_rotate_logs()
    device_name = var_device_remark.get().strip() if var_device_remark.get() else ""
    globals()['current_log_filename'] = os.path.join(COM_TOOL_DIR, get_log_filename_by_time(device_name))
    print("begin start capture@@@ log file: {}".format(current_log_filename))
    capture_threading_running = 1
    _thread.start_new_thread(start_capture, ())


def stop_capture_thread():
    global stop_capture_var
    global fw_parse_threading_running
    global capture_threading_running

    if capture_threading_running == 0:
        print('capture_threading is not running ,do nothing')
        showMessage("fw log抓取未开始！")
        return

    if fw_parse_threading_running == 1:
        print('fw_parse_threading is running ,please wait')
        showMessage("fw log解析正在进行，请等待解析完成")
        return
    print("begin stop capture")
    stop_capture_var = 1




def open_file_thread():
    global fw_parse_threading_running
    global capture_threading_running
    if capture_threading_running == 1:
        showMessage("fw log正在抓取，打开的是最近一次的文件！")
    if fw_parse_threading_running == 1:
        showMessage("fw log正在解析，打开的是最近一次的文件！")
    # os.system('fw_log_parsed.txt')
    run('fw_log_parsed.txt', shell=True)


def switch_func():
    global fw_parse_threading_running
    global capture_threading_running
    global start_stop_button
    if fw_parse_threading_running == 1:
        print('fw_parse_threading_running ,please wait')
        showMessage('"fw log解析正在进行，请等待解析完成"')
        return

    if capture_threading_running == 0:
        start_stop_button['text'] = 'stop'
        start_capture_thread()
    else:
        start_stop_button['text'] = 'start'
        stop_capture_thread()


def get_FileSize(filepath):
    # filePath = unicode(filepath, 'utf8')
    files1 = os.path.getsize(filepath)
    files1 = files1 / float(1024)
    print('file size = {}'.format(files1))
    # KB
    return round(files1)


def increment(*args):
    global parse_done
    # get file size
    # cal time need
    # set process Bar
    fw_size = get_FileSize(filename)
    last_rate = get_last_rate()
    print('last rate = {}'.format(last_rate))
    # print('last rate int  = {}'.format(int(last_rate) + 5))
    if int(last_rate) != 0:
        time_to_use = fw_size / int(last_rate)
    else:
        print('No last rate record exist,use 700KB/s in default')
        time_to_use = fw_size / 700

    print('time to use is {}'.format(time_to_use))
    text.insert(END, 'Estimated time to take  {} s\n'.format(round(time_to_use)))
    for i in range(100):
        if i <= 97:
            process_show["value"] = i + 1
        else:
            while parse_done == 0:
                time.sleep(time_to_use / 100)
        window.update()
        if parse_done == 1:
            process_show["value"] = 100
            break
        time.sleep(time_to_use / 100)
    time_in_seconds = round(del_time / 1000000000, 3)
    if time_in_seconds != 0:
        print('fw raw data size = {} KB'.format(fw_size))
        print('time consumed = {} s'.format(time_in_seconds))
        print('the average rate is {} KB/s'.format(round(float(fw_size / time_in_seconds), 2)))
        text.insert(END, 'fw raw data size = {} KB\n'.format(fw_size))
        text.insert(END, 'The actual time spent = {} s\n'.format(time_in_seconds))
        text.insert(END, 'the average rate is {} KB/s\n\n'.format(round(float(fw_size / time_in_seconds), 2)))
        text.yview_moveto(1)
        store_rate(round(float(fw_size / time_in_seconds)))
    else:
        print('time spent is zero ! an error occurs')
        text.insert(END, 'time spent is zero ! an error occurs')
        text.yview_moveto(1)


'''
    with Progress() as progress:
        task1 = progress.add_task('FW log parsing ...', total=100)

        while not progress.finished:
            progress.update(task1, advance=5)
            print('in progress')
            time.sleep(1)
'''


# Menu related function begin
def user_guide():
    # run('python parse_digit_log.py', shell=True)
    run('user_guide.txt', shell=True)


def bug_report():
    showMessage("Please contact 919359849@qq.com")


history_string = 'version1.0 基本功能\n' \
                 'version2.0 :\n' \
                 '  1.修复了parse fw的时候出现的UI界面无响应的问题。\n' \
                 '  2.解决了button之间的同步的问题。\n' \
                 '  3.为parse fw button加入了进度条。\n' \
                 '  4.去除运行时弹出的dos 窗口。'


def rev_history():
    global history_string
    showMessage(history_string)


# Menu related function end


# layout Y
Y = 0
X = 0
Height = 0

Height = 40
title = tk.Label(window, text='欢迎使用BT FW log抓取解析工具', bg='green', font=('Arial', 12), width=30, height=2)
title.place(x=100, y=Y, width=400, height=Height)
'''
select_fw_button = tk.Button(window, text='select_fw', font=('Arial', 12), width=10, height=1,
                             command=select_fw_log_file)
select_fw_button.place(x=100, y=Height, width=120, height=40)
'''
'''放置一个start_parse button'''
start_stop_button = tk.Button(window, text='start', font=('Arial', 12), width=10, height=1,
                              command=switch_func)
start_stop_button.place(x=100, y=Height, width=120, height=40)

'''放置一个stop_parse button'''
'''
stop_capture_button = tk.Button(window, text='stop_capture', font=('Arial', 12), width=10, height=1,
                                command=stop_capture_thread)
stop_capture_button.place(x=100 + 120 * 1, y=Height, width=120, height=40)
'''
'''放置打开 com_tool 目录按钮（原 parse_fw）'''
open_com_tool_button = tk.Button(window, text='打开com_tool', font=('Arial', 12), width=10, height=1,
                                 command=open_com_tool_dir)
open_com_tool_button.place(x=100 + 120 * 1, y=Height, width=120, height=40)

'''放置一个open file button'''
open_file_button = tk.Button(window, text='打开解析文件', font=('Arial', 12), width=10, height=1,
                             command=open_file_thread)
open_file_button.place(x=100 + 120 * 2, y=Height, width=160, height=40)
process_show = ttk.Progressbar(window, length=200, cursor='spider',
                               mode="determinate",
                               orient=tk.HORIZONTAL)
# process_show.place(x=100, y=80, width=400, height=25)  # 注释掉进度条，节省空间
tk.Label(window, text='串口号', font=('Arial', 14)).place(x=10, y=80)
var_serial_name = tk.StringVar()
var_serial_name.set(get_last_serial())
entry_usr_name = tk.Entry(window, textvariable=var_serial_name, font=('Arial', 14))
entry_usr_name.place(x=80, y=80, width=80)

# 设备名称输入框
tk.Label(window, text='设备名称', font=('Arial', 14)).place(x=210, y=80)
entry_remark = tk.Entry(window, textvariable=var_device_remark, font=('Arial', 14))
entry_remark.place(x=300, y=80, width=200)

scrollbar = Scrollbar(window)
scrollbar.pack(side=RIGHT, fill=BOTH)
text = Text(window, bg='green', yscrollcommand=scrollbar.set)
text.place(x=10, y=115, width=570, height=470)
scrollbar.config(command=text.yview)
text.insert(END, "Welcome to use Amlogic BT FW Tool\n")
text.yview_moveto(1)

# text.see()

# Press the green button in the gutter to run the script.


if __name__ == '__main__':
    print_hi("this is main")
    text.insert(END, "this is main\n")
    menuBar = tk.Menu(window)
    fileMenu = tk.Menu(menuBar, tearoff=0)
    menuBar.add_cascade(label='菜单', menu=fileMenu)
    fileMenu.add_command(label='User Guide', command=user_guide)
    fileMenu.add_command(label='Revision History', command=rev_history)
    fileMenu.add_command(label='Bug report', command=bug_report)
    fileMenu.add_separator()
    fileMenu.add_command(label='Exit', command=window.quit)
    window.config(menu=menuBar)
    window.mainloop()

# See PyCharm help at https://www.jetbrains.com/help/pycharm/
