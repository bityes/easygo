# easygo

集群环境准备与安装辅助工具。

## 使用方法

以 **root** 操作：

```bash
# 1. 解压（包内顶层目录为 easygo/）
tar xzf easygo.tar.gz
cd easygo

# 2. 编辑集群配置
vim sys.conf

# 3. 复制为默认配置路径
cp sys.conf /tmp/sys.conf

# 4. 构建 Python 并部署（首次）
bash build.sh -make
# 或指定版本：bash build.sh -make -v 3.14.8

# 5. 预检 / 建用户等（见下文）
env/python3/bin/python3 pre.py -t
env/python3/bin/python3 pre.py -x
env/python3/bin/python3 pre.py -u abc -p 'YourPassword'
```

说明：`pre.py -u` 会再读上一级的 `../easygo.tar.gz` 并分发到业务用户家目录解压，请保证 `/root/easygo.tar.gz`（或当前 easygo 上一级）仍保留该包。

---

## `sys.conf` 示例

不要写注释。key 为主机名；`[DISK]` 的 key 须与 `[HOSTS]` 一致。

```ini
[HOSTS]
bogon = {'IP': '192.168.0.104', 'PORT': '22', 'USER': 'root', 'PASSWD': 'your_password'}

[DISK]
bogon = {}
```

多机 / 有数据盘：

```ini
[HOSTS]
node1 = {'IP': '192.168.0.104', 'PORT': '22', 'USER': 'root', 'PASSWD': 'pass1'}
node2 = {'IP': '192.168.0.105', 'PORT': '22', 'USER': 'root', 'PASSWD': 'pass2'}

[DISK]
node1 = {}
node2 = {'data': 'vdb'}
```

- `[HOSTS]`：`IP` / `PORT` / `USER` / `PASSWD` 用于密码登录（`-t`、`-u`、`-s` 等）
- `[DISK]`：`{挂载名: 设备名}`，不含 `/dev/`；系统盘 `/` 默认按 `vda` 检查；无数据盘写 `{}`

---

## 目录结构

```text
easygo/
├── build.sh
├── build-python.sh
├── pre.py
├── install.py
├── sys.conf
├── bin/                  # 命令入口（PATH 需含 $ARGO_GO/bin）
│   ├── argo
│   ├── upgrader
│   ├── spanner
│   ├── epython3 -> ../env/python3/bin/python3
│   └── python3  -> ../env/python3/bin/python3
├── tools/                # bin 调用的 Python 工具
│   ├── kits.py           # argo → kits.py
│   ├── upgrader.py       # upgrader → upgrader.py
│   └── pre.py
├── utils/
└── files/
    ├── scatter/
    └── key/
```

| 路径 | 说明 |
|------|------|
| `/root/easygo` | 解压后的工作目录 |
| `/root/easygo/env/python3` | 自编译 Python（`build.sh` 默认装到当前用户家目录下） |
| `/root/easygo/bin` | `argo` / `upgrader` / `spanner` / `epython3` |
| `/root/easygo/tools` | `kits.py` / `upgrader.py` 等 |
| `/tmp/sys.conf` | `pre.py` / `install.py` 默认配置 |

`build.sh` 会部署 `bin/`、`tools/`，并重建 `epython3`、`python3` 软链。建用户后 `.bashrc` 已追加 `$HOME/easygo/bin` 到 `PATH`，并设置 `ARGO_GO=$HOME/easygo`。

---

## `build.sh`

```bash
bash build.sh -make
bash build.sh -make -v 3.14.8
bash build.sh -make -run_user dream
bash build.sh -make -skip_pip
```

行为概要：

1. 已存在对应 `pythonX.Y` 则跳过编译
2. 安装 pip：`paramiko`、`colorama`、`prettytable`、`pexpect`、`psutil`
3. 部署脚本到 `$HOME/easygo`，并创建 `files/scatter`、`files/key`

---

## `pre.py`

```bash
PY=env/python3/bin/python3   # 在 easygo 目录下

$PY pre.py -h
$PY pre.py -t              # 登录 / 网络测试
$PY pre.py -s              # 设 hostname、写 /etc/hosts
$PY pre.py -x              # 环境检查（需 HOSTS + DISK）
$PY pre.py -md             # 挂数据盘（谨慎）
$PY pre.py -u abc          # 建用户；密码可用 -p
$PY pre.py -u abc -p 'pwd'
$PY pre.py -init
$PY pre.py -du abc
$PY pre.py -c /tmp/sys.conf
```

### `-u` 流程要点

1. 各机创建用户（sudo）并设密码（未 `-p` 则写入 `/tmp/argo_random`）
2. 生成密钥，公钥收到 `files/key/`
3. **追加** easygo 环境到 `.bashrc`（`$HOME/easygo`）
4. 分发互信 `authorized_keys`
5. 上传 `../easygo.tar.gz`，解压为用户家目录下的 `easygo/`

### SSH 差异

| 场景 | 认证 |
|------|------|
| `-t` / `-u` / `-s` 等 | 配置里的 `USER` + `PASSWD` |
| `-x`、`install.py` 的 `cluster_cmd` | 当前用户 `~/.ssh/id_rsa`，主机名为配置 key |

---

## `install.py`

```bash
$PY install.py -reset
$PY install.py
$PY install.py -i install_pgsql
$PY install.py -status
```

步骤：`prepare` → `ssh_test` → `install_pgsql` → `check_env` → `install_demo` → `verify`。

`install_pgsql` 在各机执行 `sudo sh $ARGO_GO/postgresql/auto.sh -install`（未设 `ARGO_GO` 时用 `install.py` 所在目录）。安装包需自带 `postgresql/`，且执行用户具备免密 sudo。

---

## 推荐顺序

1. root 下 `tar xzf easygo.tar.gz && cd easygo`
2. `vim sys.conf`，再 `cp sys.conf /tmp/sys.conf`
3. `bash build.sh -make`
4. 确认上一级仍有 `easygo.tar.gz`
5. `$PY pre.py -t` → `-x` →（可选 `-s` / `-md`）→ `-u <user>`
6. `$PY install.py -reset && $PY install.py`

---

## 日志

| 文件 | 来源 |
|------|------|
| `/tmp/pre.log` | `pre.py` |
| `/tmp/install_dev.log` | `install.py` |
| `/tmp/argo_random` | `-u` 未指定 `-p` 时的随机密码 |
