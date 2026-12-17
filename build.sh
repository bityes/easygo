#!/usr/bin/env bash
# 调用 build-python.sh 编译安装 Python，并安装依赖包（默认安装到当前用户家目录）

set -e

if [ "$(whoami)" != "root" ];then
    echo "root permission need"
    exit 1
fi

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
MAKE=""
VERSION=3.12.9
RUN_USER="${SUDO_USER:-$(whoami)}"
INSTALL_PATH=""
SKIP_PIP=""

while [[ $# -ge 1 ]]; do
    case $1 in
        -make )
            MAKE=true
            shift
            ;;
        -v )
            VERSION=$2
            shift 2
            ;;
        -run_user )
            RUN_USER=$2
            shift 2
            ;;
        -install_path )
            INSTALL_PATH=$2
            shift 2
            ;;
        -skip_pip )
            SKIP_PIP=true
            shift
            ;;
        -h )
            echo "-make             build python + install pip packages"
            echo "-v                python version (default: 3.12.9)"
            echo "-install_path     install_path (default: \$HOME/easygo/env/python3)"
            echo "-run_user         run_user (default: current user)"
            echo "-skip_pip         only build python, skip pip packages"
            echo "-h                help info"
            exit 0
            ;;
        * )
            echo "undefined:$1"
            exit 1
            ;;
    esac
done

if ! id "$RUN_USER" &>/dev/null;then
    echo "user not found: $RUN_USER"
    exit 1
fi

USER_HOME=$(getent passwd "$RUN_USER" | awk -F: '{print $6}')
if [ -z "$USER_HOME" ];then
    echo "home not found for user: $RUN_USER"
    exit 1
fi

if [ "$INSTALL_PATH" == "" ];then
    INSTALL_PATH="${USER_HOME}/easygo/env/python3"
fi

VERSION_MAJOR=$(echo "$VERSION" | awk -F '.' '{print $1}')
VERSION_MINOR=$(echo "$VERSION" | awk -F '.' '{print $2}')
PY_BIN="${INSTALL_PATH}/bin/python${VERSION_MAJOR}.${VERSION_MINOR}"
PIP_BIN="${INSTALL_PATH}/bin/pip3"

if [ "$MAKE" != "true" ];then
    echo "usage: $0 -make [-v 3.12.9] [-run_user USER] [-install_path PATH]"
    exit 1
fi

# 已编译安装过则跳过编译
if [ -x "$PY_BIN" ];then
    PY_VER=$("$PY_BIN" --version 2>&1)
    echo "python already installed: $PY_BIN ($PY_VER), skip compile"
else
    # 在脚本所在目录查找/下载源码包，本地已有则跳过
    cd "$SCRIPT_DIR"
    pkg="Python-${VERSION}.tgz"
    if [ -f "$pkg" ];then
        echo "use local: $SCRIPT_DIR/$pkg"
    else
        wget "https://www.python.org/ftp/python/${VERSION}/${pkg}"
    fi

    mkdir -p "$(dirname "$INSTALL_PATH")"
    chown "$RUN_USER":"$RUN_USER" "$(dirname "$INSTALL_PATH")"

    # 调用 build-python.sh 完成编译安装
    bash "$SCRIPT_DIR/build-python.sh" \
        -make \
        -v "$VERSION" \
        -run_user "$RUN_USER" \
        -install_path "$INSTALL_PATH"
fi

if [ ! -x "$PY_BIN" ];then
    echo "python not found: $PY_BIN"
    exit 1
fi

if [ "$SKIP_PIP" != "true" ];then
    # 当前用户下升级 pip 并安装依赖
    sudo -u "$RUN_USER" -H "$PY_BIN" -m pip install --upgrade pip
    sudo -u "$RUN_USER" -H "$PIP_BIN" install \
        paramiko \
        colorama \
        prettytable \
        pexpect \
        psutil
else
    echo "skip pip"
fi

# 部署脚本到用户 easygo 目录，并创建运行所需目录
DEPLOY_DIR="${USER_HOME}/easygo"
mkdir -p "$SCRIPT_DIR/files/scatter" "$SCRIPT_DIR/files/key" "$SCRIPT_DIR/bin" "$SCRIPT_DIR/tools"
mkdir -p "$DEPLOY_DIR/files/scatter" "$DEPLOY_DIR/files/key" "$DEPLOY_DIR/bin" "$DEPLOY_DIR/tools"
if [ "$SCRIPT_DIR" != "$DEPLOY_DIR" ];then
    for f in pre.py install.py sys.conf; do
        if [ -f "$SCRIPT_DIR/$f" ];then
            cp -a "$SCRIPT_DIR/$f" "$DEPLOY_DIR/"
        fi
    done
    if [ -d "$SCRIPT_DIR/utils" ];then
        rm -rf "$DEPLOY_DIR/utils"
        cp -a "$SCRIPT_DIR/utils" "$DEPLOY_DIR/"
    fi
    if [ -d "$SCRIPT_DIR/files" ];then
        cp -a "$SCRIPT_DIR/files/." "$DEPLOY_DIR/files/"
    fi
    if [ -d "$SCRIPT_DIR/bin" ];then
        for f in argo upgrader spanner; do
            if [ -f "$SCRIPT_DIR/bin/$f" ];then
                cp -a "$SCRIPT_DIR/bin/$f" "$DEPLOY_DIR/bin/"
            fi
        done
    fi
    if [ -d "$SCRIPT_DIR/tools" ];then
        rm -rf "$DEPLOY_DIR/tools"
        cp -a "$SCRIPT_DIR/tools" "$DEPLOY_DIR/"
    fi
fi
# epython3 / python3 指向本机编译的 Python
ln -sfn ../env/python3/bin/python3 "$DEPLOY_DIR/bin/epython3"
ln -sfn ../env/python3/bin/python3 "$DEPLOY_DIR/bin/python3"
# 若安装前缀不是默认 env/python3，再链到实际 PY_BIN
if [ "$INSTALL_PATH" != "${DEPLOY_DIR}/env/python3" ] && [ -x "$PY_BIN" ];then
    ln -sfn "$PY_BIN" "$DEPLOY_DIR/bin/epython3"
    ln -sfn "$PY_BIN" "$DEPLOY_DIR/bin/python3"
fi
chown -R "$RUN_USER":"$RUN_USER" "$DEPLOY_DIR"
echo "deploy: $DEPLOY_DIR (bin/ tools/ files/scatter files/key ready)"


echo "build succeed"
echo "python: $PY_BIN"
"$PY_BIN" --version
