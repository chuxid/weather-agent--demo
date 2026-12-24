import subprocess
import sys
import os

VENV_PYTHON = r"C:\Users\s2044\PycharmProjects\PyCharmHome\.venv\Scripts\python.exe"

def get_python():
    if os.path.exists(VENV_PYTHON):
        return VENV_PYTHON
    return sys.executable

def main():
    if len(sys.argv) < 2:
        print("用法：python run.py [handwritten|langgraph]")
        return
    mode = sys.argv[1].lower()
    python = get_python()
    if mode == "handwritten":
        script = "weather_agent.py"
    elif mode == "langgraph":
        script = "langgraph_demo.py"
    else:
        print(f"未知模式：{mode}，可�?handwritten �?langgraph")
        return
    print(f"使用 Python：{python}")
    print(f"运行脚本：{script}")
    subprocess.run([python, script])

if __name__ == "__main__":
    main()
