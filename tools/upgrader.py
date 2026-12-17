try:
    import argparse
    from colorama import Fore, Back, Style
    import os
    import sys
    import re
    import logging
    import json
    import time
    argo_go = os.environ.get('ARGO_GO')
    sys.path.append(os.path.join(argo_go, 'common/pycommon'))
    from utils import base
    from utils import amb
    from utils import cluster
except:
    raise Exception('ENV ERROR')

logger = logging.getLogger('argo_logger')  #
formatter = logging.Formatter('%(asctime)s-%(levelname)s:%(message)s') #格式
logger.setLevel(logging.DEBUG) # 级别设置
fh = logging.FileHandler('/tmp/upgrade.log') #日志控制符
fh.setLevel(logging.DEBUG)
ch = logging.StreamHandler() #流控制符
ch.setFormatter('%(asctime)s-%(levelname)s:%(message)s')
ch.setLevel(logging.INFO)
fh.setFormatter(formatter)
ch.setFormatter(formatter)
logger.addHandler(ch)
logger.addHandler(fh)

parser = argparse.ArgumentParser(
    prog='升级安装',
    usage='升级安装系统',
    description='Upgrade ARGO version.')
parser.add_argument('-mi', action='store_const', const=True, help='小版本升级')
parser.add_argument('-ma', action='store_const', const=True, help='大版本升级')
parser.add_argument('-mo', help='单个模块升级')
parser.add_argument('-ea', action='store_const', const=True, help='ea升级')
parser.add_argument('-eami', action='store_const', const=True, help='ea小版本升级')
parser.add_argument('-eama', action='store_const', const=True, help='ea大版本升级')
parser.add_argument('-install', action='store_const', const=True, help='系统安装')
parser.add_argument('-cb', action='store_const', const=True, help='检测 bluprint')
parser.add_argument('-mm', action='store_const', const=True, help='mysql mm mode')
parser.add_argument('-ssh_port', help='ssh 端口')
parser.add_argument('-pa', help='ambari admin password')
parser.add_argument('-pm', help='mysql admin password')
parser.add_argument('-l', help='升级包')
parser.add_argument('-lea', help='ea升级包')
parser.add_argument('-lmo', help='模块升级包')
parser.add_argument('-f', action='store_const', const=True, help='强制升级')
parser.add_argument('-d', action='store_const', const=True, help='debug模式')
args = parser.parse_args()


def upgrade_run():
    upgrader = Upgrader()
    upgrader.check_sys_conf(args.pa, args.pm, args.ssh_port)
    upgrader.check_version()
    upgrader.check_ea_version()
    if args.mi is None and args.ma is None and args.install is None and args.eami is None and args.eama is None \
            and args.mo is None:
        upgrader.upgrade()
        exit()
    if args.mi is not None:
        upgrader.check_upgrade_mode('mi', args.f, args.d)
        upgrader.minor_upgrade(args.l)
        exit()
    if args.ma is not None:
        upgrader.check_upgrade_mode('ma', args.f, args.d)
        upgrader.major_upgrade(args.l)
        exit()
    if args.install is not None:
        upgrader.check_upgrade_mode('install', args.f, args.d)
        upgrader.install(args.l, args.lea)
        exit()
    if args.eami is not None:
        upgrader.check_ea_version()
        upgrader.check_upgrade_mode('eami', args.f, args.d)
        upgrader.ea_minor_upgrade(args.lea)
        exit()
    if args.eama is not None:
        upgrader.check_ea_version()
        upgrader.check_upgrade_mode('eama', args.f, args.d)
        upgrader.ea_major_upgrade(args.lea)
        exit()
    if args.mo is not None:
        upgrader.check_upgrade_mode('mo', args.f, args.d)
        upgrader.module_upgrade(args.lmo)
        exit()
    else:
        print('unknown parameter')



class Upgrader():
    def __init__(self):
        self._version_file = os.path.join(argo_go, 'sys/version')
        self._ea_version_file = os.path.join(argo_go, 'sys/eaversion')
        self._ea_current_version = None
        self._sys_conf_file = os.path.join(argo_go, 'sys/conf')
        self._upgrade_path = os.path.join(argo_go, 'files/upgrade')
        self._tools_path = os.path.join(argo_go, 'tools')
        self._upgrade_type = None
        self._upgrade_mode = None
        self._progress_file = None
        self._argo_current_version = None
        self._ea_current_version = None
        self._product = None
        self._ssh_port = None
        hostname = base.get_hostname()
        if hostname.find('.analysys.xyz') < 0:
            hostname += '.analysys.xyz'
        self._this_host_name = hostname
        self._remote_info = None
        self._upgrade_url = None
        self._upgrade_token = None
        self._upgrade_username = None
        self._upgrade_password = None
        self._upgrade_package_md5 = None
        self._upgrade_package_pure_name = None
        self._upgrade_package = None
        self._upgrade_package_ea = None

    def check_sys_conf(self, pa=None, pm=None, ssh_port=None):
        sys_conf = [
                ['ssh_port', '22'],
                ['ambari_url', 'http://ark1.analysys.xyz:8080'],
                ['ambari_user', 'admin'],
                ['ambari_password', 'admin'],
                ['mysql_user', 'root'],
                ['mysql_password', 'Eguan@Grafana_123'],
                ['upgrade_url', 'http://ark_install.analysys.cn/version2/data'],
                ['upgrade_username', 'username'],
                ['upgrade_password', 'password'],
                ['product', 'release'],
                ['max_timeout', '180']
        ]

        if os.path.isfile(self._sys_conf_file) is False:
            base.config_set_items(self._sys_conf_file, 'CONFIG', sys_conf)

        exist_sys_conf = base.config_get_items(self._sys_conf_file, 'CONFIG')
        for conf in sys_conf:
            if conf[0] not in exist_sys_conf:
                base.config_set_items(self._sys_conf_file, 'CONFIG', [conf])
        if 'upgrade_token' in exist_sys_conf:
            self._upgrade_token = base.config_get_items(self._sys_conf_file, 'CONFIG', 'upgrade_token')
        if 'upgrade_username' in exist_sys_conf:
            self._upgrade_username = base.config_get_items(self._sys_conf_file, 'CONFIG', 'upgrade_username')
        if 'upgrade_password' in exist_sys_conf:
            self._upgrade_password = base.config_get_items(self._sys_conf_file, 'CONFIG', 'upgrade_password')

        self._upgrade_url = base.config_get_items(self._sys_conf_file, 'CONFIG', 'upgrade_url')
        self._product = base.config_get_items(self._sys_conf_file, 'CONFIG', 'product')
        if pm is not None:
            base.config_set_items(self._sys_conf_file, 'CONFIG', [['mysql_password', pm]])
        if pa is not None:
            base.config_set_items(self._sys_conf_file, 'CONFIG', [['ambari_password', pa]])
        if ssh_port is not None:
            base.config_set_items(self._sys_conf_file, 'CONFIG', [['ssh_port', ssh_port]])
        self._ssh_port = base.config_get_items(self._sys_conf_file, 'CONFIG', 'ssh_port')

    def check_upgrade_mode(self, upgrade_type=None, force=None, debug=None):
        self._upgrade_type = upgrade_type
        if self._upgrade_type == 'mi':
            self._progress_file = os.path.join(argo_go, 'files/upgrade/mi_update_progress.conf')
        elif self._upgrade_type == 'ma':
            self._progress_file = os.path.join(argo_go, 'files/upgrade/ma_update_progress.conf')
        elif self._upgrade_type == 'install':
            self._progress_file = os.path.join(argo_go, 'files/upgrade/install_progress.conf')
        if self._upgrade_type == 'eami':
            self._progress_file = os.path.join(argo_go, 'files/upgrade/eami_update_progress.conf')
        if self._upgrade_type == 'eama':
            self._progress_file = os.path.join(argo_go, 'files/upgrade/eama_update_progress.conf')
        if self._upgrade_type == 'mo':
            self._progress_file = os.path.join(argo_go, 'files/upgrade/mo_update_progress.conf')

        if force is not None:
            self._upgrade_mode = 'force'
        # -d 优先级更高
        if debug is not None:
            self._upgrade_mode = 'debug'

        if force is True:
            if not base.handle_commit(Fore.LIGHTYELLOW_EX + 'Be careful - Please confirm the previous progress information will be cleared and upgrade from the beginning' + Style.RESET_ALL):
                exit()
            base.run_cmd('rm %s' % self._progress_file)

        if debug is None and force is None:
            if os.path.isfile(self._progress_file) is True:
                logger.warning(
                    Fore.LIGHTYELLOW_EX + '%s is exist you can -d (debug mode) or -f (override) if you understand' %
                    self._progress_file + Style.RESET_ALL)
                exit()

    '''进度判断 写入'''
    def _progress(*dargs):
        def wrapper(func):
            def _wrapper(*args, **kwargs):
                step = dargs[0]
                info = dargs[1]
                self = args[0]

                # 如果进度文件不存在则创建
                if os.path.isfile(self._progress_file) is False:
                    logger.debug('create %s' % self._progress_file)
                    base.config_set_items(self._progress_file, 'PROGRESS', [[step,'none']])
                else:
                    exist_section = base.config_get_items(self._progress_file)
                    if 'PROGRESS' not in exist_section:
                        logger.debug('create %s' % self._progress_file)
                        base.config_set_items(self._progress_file, 'PROGRESS', [[step, 'none']])

                # 如果步骤不在进度文件则创建步骤
                exist_steps = base.config_get_items(self._progress_file, 'PROGRESS')
                if step not in exist_steps:
                    logger.debug('create %s' % self._progress_file)
                    base.config_set_items(self._progress_file, 'PROGRESS', [[step, 'none']])

                if base.config_get_items(self._progress_file, 'PROGRESS', step) in ['pass']:
                    logger.debug('%s already done' % step)
                    res = None
                else:
                    logger.info(Fore.LIGHTGREEN_EX + info + Style.RESET_ALL)
                    res = func(*args, **kwargs)
                base.config_set_items(self._progress_file, 'PROGRESS', [[step, 'pass']])
                return res
            return _wrapper
        return wrapper

    def check_version(self):
        try:
            self._argo_current_version = base.config_get_items(self._version_file, 'VERSION', 'argo')
        except:
            logger.warning(Fore.LIGHTYELLOW_EX+'please check argo version number' + Style.RESET_ALL)
            self._argo_current_version = base.handle_exception('Please input argo version x.x.x')
            base.config_set_items(self._version_file, 'VERSION', [['argo', self._argo_current_version]])
            return self._argo_current_version
        else:
            logger.debug('argo_current_version: %s '%self._argo_current_version)
        return self._argo_current_version

    def check_ea_version(self):
        if os.path.isfile(self._ea_version_file) is False:
            return
        try:
            self._ea_current_version = base.config_get_items(self._ea_version_file, 'VERSION', 'ea')
        except:
            logger.warning(Fore.LIGHTYELLOW_EX+'please check ea version number' + Style.RESET_ALL)
            self._ea_current_version = base.handle_exception('Please input ea version x.x.x')
            base.config_set_items(self._ea_version_file, 'VERSION', [['ea', self._ea_current_version]])
            return self._ea_current_version
        else:
            logger.debug('ea_current_version: %s '%self._ea_current_version)
        return self._ea_current_version

    def _get_remote_info(self, line=None):
        if line == 'uba':
            current_version = self._argo_current_version
        elif line == 'ea':
            current_version = self._ea_current_version
        else:
            logger.error('undefine line %s' % line)
            raise Exception('undefine line %s' % line)

        if self._upgrade_type in ['mi', 'eami']:
            upgrade_type = 'mi'
        elif self._upgrade_type in ['ma', 'eama']:
            upgrade_type = 'ma'
        else:
            upgrade_type = None

        request_info = {'action': 'upgrade',
                        'product': self._product,
                        'current_version': current_version,
                        'target_version': None,
                        'token': self._upgrade_token,
                        'type': upgrade_type,
                        'line': line}
        logger.debug('get_remote_info' + str(request_info))

        try:
            version_info = base.post(self._upgrade_url, request_info)
        except:
            version_info = base.post(self._upgrade_url, request_info, False)
        return json.loads(version_info)

    @_progress('download_package', 'Download package ...')
    def _download_package(self, line=None):
        if self._upgrade_type in ['mi', 'eami']:
            upgrade_type = 'mi'
        elif self._upgrade_type in ['ma', 'eama']:
            upgrade_type = 'ma'
        else:
            upgrade_type = None
        try:
            self._remote_info = self._get_remote_info(line)
        except Exception as e:
            logger.error(e)
            logger.info(
                Fore.LIGHTRED_EX + 'Please Check Network ! or Use "-l" to assign upgrade package' + Style.RESET_ALL)
            exit()
        else:
            logger.debug(str(self._remote_info))

        try:
            self._upgrade_url = self._remote_info[upgrade_type]['url']
            self._upgrade_package_md5 = self._remote_info[upgrade_type]['md5']
            self._upgrade_package_pure_name = base.get_pure_file_name(self._upgrade_url)
            self._upgrade_package = os.path.join(self._upgrade_path, self._upgrade_package_pure_name)
            all_files = os.listdir(self._upgrade_path)
            if self._upgrade_package_pure_name in all_files:
                if base.md5_get(self._upgrade_package) == self._upgrade_package_md5:
                    logger.info('upgrade package : %s already exist' % self._upgrade_package)
                else:
                    base.download(self._upgrade_url, self._upgrade_package, False, self._upgrade_username, self._upgrade_password)
            else:
                base.download(self._upgrade_url, self._upgrade_package, False, self._upgrade_username, self._upgrade_password)
        except Exception as e:
            logger.error(e)
            logger.info(
                Fore.LIGHTRED_EX + 'Download package filed !  Please retry or  use "-l" to assign upgrade package' + Style.RESET_ALL)
            exit()

            ''' 再次校验MD5 '''
            if base.md5_get(self._upgrade_package) == self._upgrade_package_md5:
                logger.debug('upgrade package : %s md5 check succeed' % self._upgrade_package)
            else:
                logger.error('upgrade package : %s md5 check failed' % self._upgrade_package)
                exit()

    @_progress('prepare_upgrade', 'Prepare upgrade ...')
    def _prepare_upgrade(self):
        # 删掉原有的升级文件
        if self._upgrade_type == 'mi':
            target = os.path.join(self._upgrade_path, 'argomi')
        elif self._upgrade_type == 'ma':
            target = os.path.join(self._upgrade_path, 'argoma')
        elif self._upgrade_type == 'install':
            target = os.path.join(self._upgrade_path, 'argo')
            target_ea = os.path.join(self._upgrade_path, 'ea')
        elif self._upgrade_type == 'eami':
            target = os.path.join(self._upgrade_path, 'eami')
        elif self._upgrade_type == 'eama':
            target = os.path.join(self._upgrade_path, 'eama')
        elif self._upgrade_type == 'mo':
            target = os.path.join(self._upgrade_path, 'mo')

        cluster.delete_package([self._this_host_name], self._ssh_port, target, True)
        if self._upgrade_package_ea is not None:
            cluster.delete_package([self._this_host_name], self._ssh_port, target_ea, True)

        # 解压新的包
        cluster.extract_package([self._this_host_name], self._ssh_port, self._upgrade_package, self._upgrade_path)
        if self._upgrade_package_ea is not None:
            cluster.extract_package([self._this_host_name], self._ssh_port, self._upgrade_package_ea, self._upgrade_path)

        if self._upgrade_type == 'mi':
            base.run_cmd('cp %s %s' % (os.path.join(target, 'mi.py'), self._tools_path))
        elif self._upgrade_type == 'ma':
            base.run_cmd('cp %s %s' % (os.path.join(target, 'ma.py'), self._tools_path))
        elif self._upgrade_type == 'install':
            base.run_cmd('cp %s %s' % (os.path.join(target, 'install.py'), self._tools_path))
        elif self._upgrade_type == 'eami':
            base.run_cmd('cp %s %s' % (os.path.join(target, 'eami.py'), self._tools_path))
        elif self._upgrade_type == 'eama':
            base.run_cmd('cp %s %s' % (os.path.join(target, 'eama.py'), self._tools_path))
        elif self._upgrade_type == 'mo':
            base.run_cmd('cp %s %s' % (os.path.join(target, 'mo.py'), self._tools_path))

    def upgrade(self):
        try:
            remote_info = self._get_remote_info('uba')
        except Exception as e:
            logger.info('Local argo version : %s' % self._argo_current_version)
            logger.info('Please Check Network !')
            logger.error(e)
        else:
            if remote_info.get('info') is not None:
                logger.info(remote_info['info'])
            if remote_info.get('next') is not None:
                if remote_info['next'] == 'exit':
                    exit()
            if remote_info.get('command') is not None:
                try:
                    exec(remote_info['command'])
                except:
                    logger.warning("Error: exec ")
                    logger.debug(remote_info['command'])
                    exit()
            logger.info('UBA : Local version : %s   Remote version : Minor : %s  Major : %s' % (
                self._argo_current_version, remote_info['mi']['version'], remote_info['ma']['version']))

        if self._ea_current_version is not None:
            try:
                remote_info = self._get_remote_info('ea')
            except Exception as e:
                logger.info('Local ea version : %s' % self._argo_current_version)
                logger.info('Please Check Network !')
                logger.error(e)
            else:
                if remote_info.get('info') is not None:
                    logger.info(remote_info['info'])
                if remote_info.get('next') is not None:
                    if remote_info['next'] == 'exit':
                        exit()
                if remote_info.get('command') is not None:
                    try:
                        exec(remote_info['command'])
                    except:
                        logger.warning("Error: exec ")
                        logger.debug(remote_info['command'])
                        exit()
                logger.info(' EA : Local version : %s   Remote version : Minor : %s  Major : %s' % (
                    self._ea_current_version, remote_info['mi']['version'], remote_info['ma']['version']))

    def minor_upgrade(self, local=None):
        if local is None:
            self._download_package('uba')
        else:
            self._upgrade_package = local
        if self._upgrade_package is not None:
            base.config_set_items(self._progress_file, 'FLAG', [['upgrade_package', self._upgrade_package]])
        else:
            self._upgrade_package = base.config_get_items(self._progress_file, 'FLAG', 'upgrade_package')
        self._prepare_upgrade()
        exec('import mi')
        exec('mi.mi_upgrade()')

    def major_upgrade(self, local=None):
        if local is None:
            self._download_package()
        else:
            self._upgrade_package = local
        if self._upgrade_package is not None:
            base.config_set_items(self._progress_file, 'FLAG', [['upgrade_package', self._upgrade_package]])
        else:
            self._upgrade_package = base.config_get_items(self._progress_file, 'FLAG', 'upgrade_package')
        self._prepare_upgrade()
        exec('import ma')
        exec('ma.ma_upgrade()')

    def module_upgrade(self, local=None):
        if local is None:
            self._download_package()
        else:
            self._upgrade_package = local
        if self._upgrade_package is not None:
            base.config_set_items(self._progress_file, 'FLAG', [['upgrade_package', self._upgrade_package]])
        else:
            self._upgrade_package = base.config_get_items(self._progress_file, 'FLAG', 'upgrade_package')
        self._prepare_upgrade()
        exec('import mo')
        exec('mo.mo_upgrade(mo="%s")' % args.mo)

    def install(self, local=None, local_ea=None):
        if local is None:
            self._download_package()
        else:
            self._upgrade_package = local
        if local_ea is None:
            pass
        else:
            self._upgrade_package_ea = local_ea

        if self._upgrade_package is not None:
            base.config_set_items(self._progress_file, 'FLAG', [['upgrade_package', self._upgrade_package]])
        else:
            self._upgrade_package = base.config_get_items(self._progress_file, 'FLAG', 'upgrade_package')

        if self._upgrade_package_ea is not None:
            base.config_set_items(self._progress_file, 'FLAG', [['upgrade_package_ea', self._upgrade_package_ea]])
        else:
            exist_flag = base.config_get_items(self._progress_file, 'FLAG',)
            if 'upgrade_package_ea' in exist_flag:
                self._upgrade_package_ea = base.config_get_items(self._progress_file, 'FLAG', 'upgrade_package_ea')

        self._prepare_upgrade()
        exec('import install')
        if args.cb:
            cb = "True"
        else:
            cb = "False"
        if args.mm:
            mm = "True"
        else:
            mm = "False"
        exec('install.install(cb=%s,mm=%s)' % (cb, mm))

    def ea_minor_upgrade(self, local=None):
        if local is None:
            self._download_package('ea')
        else:
            self._upgrade_package = local
        if self._upgrade_package is not None:
            base.config_set_items(self._progress_file, 'FLAG', [['upgrade_package', self._upgrade_package]])
        else:
            self._upgrade_package = base.config_get_items(self._progress_file, 'FLAG', 'upgrade_package')
        self._prepare_upgrade()
        exec('import eami')
        exec('eami.eami_upgrade()')

    def ea_major_upgrade(self, local=None):
        if local is None:
            self._download_package()
        else:
            self._upgrade_package = local
        if self._upgrade_package is not None:
            base.config_set_items(self._progress_file, 'FLAG', [['upgrade_package', self._upgrade_package]])
        else:
            self._upgrade_package = base.config_get_items(self._progress_file, 'FLAG', 'upgrade_package')
        self._prepare_upgrade()
        exec('import eama')
        exec('eama.eama_upgrade()')


if __name__ == '__main__':
    upgrade_run()





