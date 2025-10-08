# Awakelion Feishu BOTs

this repository includes several feishu bots for better management, which like `attendance-handler` is for calculating the stats of month attendance, `publicity-handler` is for set-and-send publicity content to specific chats.

## Prerequisites

**please make sure your PC has been installed  `python3` and `uv`.**

> [!NOTE]
>
> `uv` is a light-weighted and flexible python env manager, you can manage different python env easily instead of anaconda. you can download [here](https://uv.doczh.com/getting-started/installation/).

## HOW-TO-USE

### For Code Users

#### Modification

this repository is based on `lark-oapi`, this module is built by feishu, you can get started with [introduction](https://open.feishu.cn/document/client-docs/intro), also you can check API from [API call guide](https://open.feishu.cn/document/server-docs/api-call-guide/calling-process/overview).

#### Installation

```bash
git clone https://github.com/AwakeLion-Robot-Lab/awakelion-feishu-bots.git
cd awakelion-feishu-bots
cd packages/<package-you-want-to-modify>
uv sync
```

> [!IMPORTANT]
>
> It's important that you should **modify your own parameters from parameter template `.env.exmaple`, don't forget to rename to `.env`**, so the final structure is like:
>
> ```bash
> .
> │  .env (no more .env.example)
> │  .python-version
> │  pyproject.toml
> │
> └─src
>  └─publicity_handler
>         │  publicity_handler.py
>         └─ __init__.py
>    ```

after modifying, you can just run by command:
```bash
uv run <package-you-want-to-modify>
```
or you can run via `pycharm` if you install pycharm IDE.

### For Direct Deploy Users

you can just download `*.whl` file from [release](https://github.com/AwakeLion-Robot-Lab/awakelion-feishu-bots/releases) and copy scripts inside `scripts` folder to run and install it with command below:
```bash
uv venv
uv pip install <specific-whl-file>
```

we provide batch file `.bat` and shell file `.sh` here, they are same, you can use shell file if your PC has been installed `git`; if you prefer `cmd` or `powershell`, just use batch file.

> [!IMPORTANT]
>
> just remember that the `.env.example` should be replaced to `.env` and its location should be same as script files which structure is like:
>
> ```bash
> .
> │  .venv
> │  .env
> │  run_attendance_handler.bat
> └─ run_attendance_handler.sh
> ```

