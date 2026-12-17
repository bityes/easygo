# install.py — 集群安装流水线（进度可续跑）
import argparse
import configparser
import logging
import os
import sys
import time

try:
    from colorama import Fore, Style
except ImportError:
    class _C:
        LIGHTGREEN_EX = ''
        LIGHTRED_EX = ''
        RESET_ALL = ''

    class Fore(_C):
        pass

    class Style(_C):
        pass

try:
    from utils import base
except ImportError:
    base = None

try:
    from utils import cluster
except ImportError:
    cluster = None

logger = logging.getLogger('argo_logger')

SUCCEED = Fore.LIGHTGREEN_EX + 'Succeed' + Style.RESET_ALL
FAILED = Fore.LIGHTRED_EX + 'Failed' + Style.RESET_ALL


def _setup_logger():
    logger.setLevel(logging.DEBUG)
    if logger.handlers:
        return
    fmt = logging.Formatter('%(asctime)s-%(levelname)s:%(message)s')
    fh = logging.FileHandler('/tmp/install_dev.log')
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(ch)


def align_end(source):
    if base is not None:
        return base.align_end(source)
    length = 100 if len(source) < 100 else (120 if len(source) < 120 else 150)
    if len(source) >= 150:
        return source + ' '
    return source + (length - len(source)) * ' '


def config_set_items(conf_file, section, options):
    if base is not None:
        return base.config_set_items(conf_file, section, options)
    config = configparser.ConfigParser()
    config.read(conf_file)
    if not config.has_section(section):
        config.add_section(section)
    for key, value in options:
        config.set(section, key, value)
    with open(conf_file, 'w') as fd:
        config.write(fd)


def config_get_items(conf_file, section=None, option=None):
    if base is not None:
        return base.config_get_items(conf_file, section, option)
    config = configparser.ConfigParser()
    config.read(conf_file)
    if section is None:
        return config.sections()
    if section not in config.sections():
        raise Exception('config file error')
    if option is None:
        return config.options(section)
    if option not in config.options(section):
        raise Exception('config file error')
    return config[section][option]


def get_hostname():
    if base is not None:
        return base.get_hostname() or 'localhost'
    return os.environ.get('HOSTNAME') or 'localhost'


def load_hosts_from_conf(conf_file='/tmp/sys.conf'):
    """从 sys.conf [HOSTS] 读取主机列表与端口。"""
    if base is None:
        raise RuntimeError('utils.base unavailable')
    if not os.path.isfile(conf_file):
        raise RuntimeError('config not found: %s' % conf_file)
    hosts = base.config_get_items(conf_file, 'HOSTS')
    if not hosts:
        raise RuntimeError('no hosts in [HOSTS]: %s' % conf_file)
    host_infos = base.config_get_items(conf_file, 'HOSTS', hosts[0])
    port = int(host_infos.get('PORT', 22))
    return hosts, port


class InstallDev:
    def __init__(self, progress_file=None, hosts=None, ssh_port=22):
        self._progress_file = progress_file or '/tmp/install_dev_progress.conf'
        # 模拟集群：默认空列表 → 本地 sleep；有远程可填真实 hostname（需 utils.cluster）
        self._hosts = hosts or []
        self._ssh_port = ssh_port
        self._this_host = get_hostname()

    def _progress(*dargs):
        def wrapper(func):
            def _wrapper(*args, **kwargs):
                step = dargs[0]
                info = dargs[1]
                self = args[0]
                step_i = args[1] if len(args) > 1 else 'None'

                if step_i != 'None' and step != step_i:
                    return

                if not os.path.isfile(self._progress_file):
                    config_set_items(self._progress_file, 'PROGRESS', [[step, 'none']])
                else:
                    sections = config_get_items(self._progress_file)
                    if 'PROGRESS' not in sections:
                        config_set_items(self._progress_file, 'PROGRESS', [[step, 'none']])

                exist_steps = config_get_items(self._progress_file, 'PROGRESS')
                if step not in exist_steps:
                    config_set_items(self._progress_file, 'PROGRESS', [[step, 'none']])

                if config_get_items(self._progress_file, 'PROGRESS', step) in ['pass']:
                    logger.debug('%s already done' % step)
                    res = None
                else:
                    logger.info(Fore.LIGHTGREEN_EX + info + Style.RESET_ALL)
                    res = func(*args, **kwargs)
                    config_set_items(self._progress_file, 'PROGRESS', [[step, 'pass']])

                if step_i != 'None' and step == step_i:
                    sys.exit(0)
                return res
            return _wrapper
        return wrapper

    @_progress('prepare', 'Prepare ...')
    def prepare(self, i):
        time.sleep(0.5)
        logger.info(align_end('local : prepare : ') + SUCCEED)

    @_progress('ssh_test', 'SSH test (cluster_cmd) ...')
    def ssh_test(self, i):
        if cluster is None:
            raise RuntimeError('utils.cluster unavailable; cannot run cluster_cmd')
        if not self._hosts:
            raise RuntimeError('no hosts; use -c sys.conf with [HOSTS]')
        # 通过 paramiko SSH 在集群上执行，验证 cluster.cluster_cmd
        cluster.cluster_cmd(self._hosts, self._ssh_port, 'hostname', 'ssh test')

    @_progress('install_pgsql', 'Install PostgreSQL ...')
    def install_pgsql(self, i):
        """调用安装包内 postgresql/auto.sh -install（需各机已有该目录且 sudo 可用）。"""
        if cluster is None:
            raise RuntimeError('utils.cluster unavailable; cannot run cluster_cmd')
        if not self._hosts:
            raise RuntimeError('no hosts; use -c sys.conf with [HOSTS]')
        argo_go = os.environ.get('ARGO_GO') or os.path.dirname(os.path.abspath(__file__))
        script = os.path.join(argo_go, 'postgresql', 'auto.sh')
        cmd = 'sudo sh %s -install' % script
        cluster.cluster_cmd(self._hosts, self._ssh_port, cmd, 'install pgsql')

    @_progress('check_env', 'Check env ...')
    def check_env(self, i):
        if self._hosts:
            if cluster is None:
                raise RuntimeError('utils.cluster unavailable; cannot run remote hosts')
            cluster.cluster_cmd(self._hosts, self._ssh_port, 'uname -a', 'check env')
        else:
            time.sleep(0.3)
            logger.info(align_end('%s : check env : ' % self._this_host) + SUCCEED)

    @_progress('install_demo', 'Install demo ...')
    def install_demo(self, i):
        if self._hosts:
            if cluster is None:
                raise RuntimeError('utils.cluster unavailable; cannot run remote hosts')
            cluster.cluster_cmd(self._hosts, self._ssh_port, 'echo install_demo_ok', 'install demo')
        else:
            time.sleep(0.8)
            logger.info(align_end('%s : install demo : ' % self._this_host) + SUCCEED)

    @_progress('verify', 'Verify ...')
    def verify(self, i):
        time.sleep(0.3)
        logger.info(align_end('local : verify : ') + SUCCEED)

    def reset_progress(self):
        if os.path.isfile(self._progress_file):
            os.remove(self._progress_file)
            logger.info('removed %s' % self._progress_file)

    def show_status(self):
        if not os.path.isfile(self._progress_file):
            logger.info('no progress file')
            return
        steps = config_get_items(self._progress_file, 'PROGRESS')
        for s in steps:
            st = config_get_items(self._progress_file, 'PROGRESS', s)
            logger.info('%s = %s' % (s, st))


def run(i='None', conf='/tmp/sys.conf'):
    logger.info(Fore.LIGHTGREEN_EX + 'Start Install ...' + Style.RESET_ALL)
    hosts, port = load_hosts_from_conf(conf)
    logger.info('hosts=%s port=%s conf=%s' % (hosts, port, conf))
    installer = InstallDev(hosts=hosts, ssh_port=port)
    installer.prepare(i)
    installer.ssh_test(i)
    installer.install_pgsql(i)
    installer.check_env(i)
    installer.install_demo(i)
    installer.verify(i)
    logger.info(Fore.LIGHTGREEN_EX + 'Install succeed' + Style.RESET_ALL)


if __name__ == '__main__':
    _setup_logger()
    parser = argparse.ArgumentParser(description='install pipeline')
    parser.add_argument(
        '-i', default='None',
        help='单步执行，如 prepare / ssh_test / install_pgsql / check_env / install_demo / verify')
    parser.add_argument('-c', default='/tmp/sys.conf', help='集群配置文件 (default: /tmp/sys.conf)')
    parser.add_argument('-reset', action='store_true', help='清除进度文件')
    parser.add_argument('-status', action='store_true', help='查看进度')
    args = parser.parse_args()

    if args.reset:
        InstallDev().reset_progress()
    elif args.status:
        InstallDev().show_status()
    else:
        run(args.i, args.c)
