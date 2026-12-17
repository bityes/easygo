#!/usr/bin/python3
# -*- coding: utf-8 -*-
import os
import sys
import re
import argparse
import logging
from subprocess import run, PIPE
import time
from prettytable import PrettyTable
from colorama import Fore, Back, Style
current_file_path = os.path.split(os.path.realpath(__file__))[0]
sys.path.append(os.path.abspath(os.path.join(current_file_path, '..', 'common/pycommon')))
from utils import base
from utils import cluster

# 日志控制
user = os.environ.get('LOGNAME')
if user == 'argo':
    run('sudo chown argo:argo /tmp/pre.log', shell=True, stdin=PIPE, stdout=PIPE, stderr=PIPE, cwd=None,
        universal_newlines=True)
logger = logging.getLogger('argo_logger')  #
formatter = logging.Formatter('%(asctime)s-%(levelname)s:%(message)s') #格式
logger.setLevel(logging.DEBUG) # 级别设置
user = os.environ.get('LOGNAME')

fh = logging.FileHandler('/tmp/pre.log') #日志控制符
fh.setLevel(logging.DEBUG)
ch = logging.StreamHandler() #流控制符
ch.setLevel(logging.INFO)
fh.setFormatter(formatter)
ch.setFormatter(formatter)
logger.addHandler(ch)
logger.addHandler(fh)

parser = argparse.ArgumentParser(
    prog='升级',
    usage='预安装',
    description='安装准备')
parser.add_argument('-i', action='store_const', const=True,help='Interactive')
parser.add_argument('-t', action='store_const', const=True,help='System test')
parser.add_argument('-s', action='store_const', const=True,help='System config 创建argo 之前选择执行')
parser.add_argument('-u', help='创建用户')
parser.add_argument('-p', help='指定 argo 密码')
parser.add_argument('-du', help='删除用户')
parser.add_argument('-x', action='store_const', const=True,help='argo 用户下执行')
parser.add_argument('-md', action='store_const', const=True,help='argo 挂盘')
parser.add_argument('-init', action='store_const', const=True,help='argo 用户下执行 初始化系统')
parser.add_argument('-test', action='store_const', const=True,help='test')
parser.add_argument('-c', help='指定配置文件')
args = parser.parse_args()

# 默认路径
if args.c is None:
    args.c ="/tmp/sys.conf"

# 网络权限测试
if args.t is not None:
    if args.c is None:
        logger.info(Fore.RED+'Plese use -c sys.conf!'+Style.RESET_ALL)
        exit()

    infos = {}
    table = PrettyTable()
    options = base.config_get_items(args.c, 'HOSTS')
    table.field_names = ['Item'] + [option for option in options] + ['State']

    # login test
    infos['IP'] = []
    state = base.PASS
    hosts = base.config_get_items(args.c, 'HOSTS')

    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        response = base.login_passwd(host_infos['USER'], host_infos['IP'], host_infos['PASSWD'], [[base.CMD_END, 'echo login........']],host_infos['PORT'])
        if response.find('login') < 0:
            logger.debug('login %s failed' % host)
            infos['IP'].append(Fore.RED+host_infos['IP'] + Style.RESET_ALL)
            state = base.FAIL
        else:
            logger.debug('login %s seccessed' % host)
            base.login_passwd(host_infos['USER'], host_infos['IP'], host_infos['PASSWD'],[[base.CMD_END, 'localectl set-locale LANG=en_US.UTF-8']],host_infos['PORT'])
            infos['IP'].append(host_infos['IP'])
    infos['IP'].append(state)

    for item, info in infos.items():
        table.add_row([item] + info)
    logger.info('ssh permision test\r\n'+str(table))

# 创建 argo 之前选择是否执行要执行
elif args.s is not None:

    hosts = base.config_get_items(args.c, 'HOSTS')
    hosts_file_string = '''127.0.0.1   localhost localhost.localdomain localhost4 localhost4.localdomain4
::1         localhost localhost.localdomain localhost6 localhost6.localdomain6
'''
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        hosts_file_string += '%s %s %s\\n' % (host_infos['IP'], host, host.split('.')[0])
    for host in hosts:
        logger.info('%s : modify hostname->%s and append hosts to /etc/hosts' % (host, host))
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        base.run_cmd('''sudo su -c "hostnamectl set-hostname %s && echo -e '%s' > /etc/hosts  "''' % (host.split('.')[0], hosts_file_string),
                     host_infos['IP'], host_infos['PORT'], host_infos['USER'], host_infos['PASSWD'])

#创建用户
elif args.u is not None:
    # 追加到已有 .bashrc，不覆盖；用标记避免重复追加
    bashrc_append_cmd = r'''grep -q '>>> easygo >>>' ~/.bashrc 2>/dev/null || cat >> ~/.bashrc << 'EOF'

# >>> easygo >>>
export PATH=$PATH:$HOME/easygo/bin
export ARGO_GO=$HOME/easygo
export XDG_RUNTIME_DIR=/run/user/$(id -u)
# <<< easygo <<<
EOF'''
    new_user = args.u
    if args.p is not None:
        new_user_passwd = args.p
    else:
        new_user_passwd = base.get_random_password(16)
    with open('/tmp/argo_random', 'w') as fp:
        fp.write(new_user_passwd)

    hosts = base.config_get_items(args.c, 'HOSTS')
    # 遍历集群机器
    for host in hosts:
        host_infos=base.config_get_items(args.c, 'HOSTS',host)
        # 创建用户 with sudo
        logger.info('%s : useradd %s with sudo permission ' % (host, args.u))
        base.creat_user(host_infos['USER'], host_infos['IP'], host_infos['PASSWD'],new_user,new_user_passwd,True,host_infos['PORT'])
        # 生成密钥对
        logger.info('%s : %s gen_key' % (host, args.u))
        base.login_passwd_gen_key(new_user,host_infos['IP'],new_user_passwd,False,host_infos['PORT'])
        # copy共钥到本机
        logger.info('%s : copy pub_key form %s to local:' % (host, args.u))
        base.run_copy(host_infos['IP'],'files/key/key_%s'% host,'.ssh/id_rsa.pub',False,new_user,new_user_passwd,None,host_infos['PORT'],False)
        # 追加 easygo 环境变量到 .bashrc
        logger.info('%s : append easygo env to %s .bashrc' % (host, args.u))
        base.run_cmd(bashrc_append_cmd, host_infos['IP'], host_infos['PORT'], new_user, new_user_passwd)
    # 收集集群公钥
    base.run_cmd('cat files/key/key_* > files/key/keys')

    # 分发集群公钥到集群机器
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        logger.info('%s : copy keys form local to %s .ssh/authorized_keys' % (host, args.u))
        base.run_copy(host_infos['IP'], 'files/key/keys', '.ssh/authorized_keys', True, new_user, new_user_passwd, None,host_infos['PORT'],False)

        logger.info('%s : chmod 600 %s .ssh/authorized_keys' % (host, args.u))
        base.run_cmd('chmod 600 .ssh/authorized_keys',host_infos['IP'],host_infos['PORT'],new_user,new_user_passwd)

    #分发 easygo
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        # 分发 easygo.tar.gz 到集群
        logger.info('%s : copy easygo.tar.gz form local to %s ' % (host, args.u))
        base.run_copy(host_infos['IP'], '../easygo.tar.gz', 'easygo.tar.gz', True, new_user, new_user_passwd, None,host_infos['PORT'],False)
        # 解压缩 easygo.tar.gz
        logger.info('%s : extract easygo.tar.gz %s ' % (host, args.u))
        base.run_cmd('tar xzf easygo.tar.gz',host_infos['IP'],host_infos['PORT'],new_user,new_user_passwd)
    #这里有个坑  单机情况这个解压过程还未完全结束就执行后续的操作会导致失败 集群有序会有一个时间间隔所以没有问题
    if len(hosts)==1:
        time.sleep(3)
    #保存集群之间的信任主机公钥 用于后续免密操作
    hosts_string = ''
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        hosts_string += new_user + ':'
        hosts_string += host_infos['IP'] + ':'
        hosts_string += host_infos['PORT'] + ' '

        hosts_string += new_user + ':'
        hosts_string += host.split('.')[0] + ':'
        hosts_string += host_infos['PORT'] + ' '

        hosts_string += new_user + ':'
        hosts_string += host + ':'
        hosts_string += host_infos['PORT'] + ' '

    hosts_string = hosts_string[:-1]
    # 遍历集群机器 调用misc.py 中的脚本
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        logger.info('%s : save cluster kown_host_key to %s' % (host, new_user))
        base.run_cmd('epython3 easygo/common/pycommon/utils/misc.py -a "%s"' % hosts_string, host_infos['IP'],host_infos['PORT'], new_user,new_user_passwd)
    # 遍历集群机器 删除掉 easygo.tar.gz
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        logger.info('%s : delete easygo.tar.gz %s ' % (host, args.u))
        base.run_cmd('rm easygo.tar.gz', host_infos['IP'], host_infos['PORT'], new_user, new_user_passwd)
    #
    # for host in hosts:
    #     host_infos = base.config_get_items(args.c, 'HOSTS', host)
    #     logger.info('%s : enable-linger %s ' % (host, args.u))
    #     base.run_cmd('sudo loginctl enable-linger argo', host_infos['IP'], host_infos['PORT'], new_user, new_user_passwd)

    logger.info('Create %s succeed' % args.u)


elif args.du is not None:
    hosts = base.config_get_items(args.c, 'HOSTS')
    for host in hosts:
        logger.info('%s : delete user %s '%(host,args.du))
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        base.delete_user(host_infos['USER'], host_infos['IP'], host_infos['PASSWD'], args.du,True,host_infos['PORT'])

elif args.x is not None:
    hosts = base.config_get_items(args.c, 'HOSTS')
    host_infos = base.config_get_items(args.c, 'HOSTS', hosts[0])
    port = host_infos['PORT']

    table = PrettyTable()
    table.field_names = ['Item'] + [host for host in hosts] + ['State']

    '''check os'''
    res = cluster.cluster_cmd(hosts, port, 'cat /etc/system-release', 'check os', True)
    items = ['os']
    state = base.PASS
    for host in hosts:
        if res[host]['stdout'].find('CentOS') >= 0:
            system_release = re.findall(r'(\S+)\D+(\d+.\d+)', res[host]['stdout'])[0]
            os_distribution = system_release[0]
            os_version = system_release[1]
            if os_version not in ['7.4', '7.6', '7.7', '7.8', '7.9', '8.2', '8.4', '8.5']:
                state = base.FAIL
        elif res[host]['stdout'].find('Oracle') >= 0:
            system_release = re.findall(r'(\S+)\D+(\d+.\d+)', res[host]['stdout'])[0]
            os_distribution = system_release[0]
            os_version = system_release[1]
            if os_version not in ['7.4', '7.6', '7.7', '7.8', '7.9', '8.2', '8.4', '8.5']:
                state = base.FAIL
        elif res[host]['stdout'].find('openEuler') >= 0:
            system_release = re.findall(r'(\S+)\D+(\d+.\d+)', res[host]['stdout'])[0]
            os_distribution = system_release[0]
            os_version = system_release[1]
            if os_version not in ['20.03']:
                state = base.FAIL
        elif res[host]['stdout'].find('Kylin') >= 0:
            os_distribution = 'Kylin'
            if res[host]['stdout'].find('V10') >= 0:
                os_version = 'V10'
            if os_version not in ['V10']:
                state = base.FAIL
        else:
            os_distribution = 'unknown'
            os_version = 'x.x'
            state = base.FAIL
        items.append(os_distribution + ' ' + os_version)
    items.append(state)
    table.add_row(items)

    '''check kernel'''
    res = cluster.cluster_cmd(hosts, port, 'uname -a', 'check kernel', True)
    items = ['kernel']
    state = base.PASS
    for host in hosts:
        kernel = re.findall(r'(\d+\.\d+\.\d+)', res[host]['stdout'])[0]
        # state = base.FAIL
        items.append(kernel)
    items.append(state)
    table.add_row(items)

    '''check arch'''
    the_arch ='x86_64'
    res = cluster.cluster_cmd(hosts, port, 'uname -i', 'check arch', True)
    items = ['arch']
    state = base.PASS
    for host in hosts:
        arch = res[host]['stdout'].replace('\n', '')
        the_arch=arch
        if arch not in ['x86_64', 'aarch64']:
            state = base.FAIL
        items.append(arch)
    items.append(state)
    table.add_row(items)

    '''check core'''
    if the_arch in ['x86_64']:
        res = cluster.cluster_cmd(hosts, port,  'cat /proc/cpuinfo| grep "physical id"| sort| uniq| wc -l', 'check core', True)
        res1 = cluster.cluster_cmd(hosts, port, 'cat /proc/cpuinfo| grep "cpu cores"| uniq', 'check core', True)
        res2 = cluster.cluster_cmd(hosts, port, 'cat /proc/cpuinfo| grep "processor"| wc -l', 'check core', True)
        items = ['core (4/8)']
        state = base.PASS
        for host in hosts:
            num = re.findall(r'\d+', res[host]['stdout'])[0]
            core = re.findall(r'\d+', res1[host]['stdout'])[0]
            processor = re.findall(r'\d+', res2[host]['stdout'])[0]
            if int(num) * int(core) < 4 or int(processor) < 8:
                state = base.FAIL
            items.append(num+'x'+core+'/'+processor)
        items.append(state)
        table.add_row(items)
    if the_arch in ['aarch64']:
        # res = cluster.cluster_cmd(hosts, port, 'cat /proc/cpuinfo| grep "physical id"| sort| uniq| wc -l', 'check core',
        #                           True)
        # res1 = cluster.cluster_cmd(hosts, port, 'cat /proc/cpuinfo| grep "cpu cores"| uniq', 'check core', True)
        res2 = cluster.cluster_cmd(hosts, port, 'cat /proc/cpuinfo| grep "processor"| wc -l', 'check core', True)
        items = ['core (4/8)']
        state = base.PASS
        for host in hosts:
            # num = re.findall(r'\d+', res[host]['stdout'])[0]
            # core = re.findall(r'\d+', res1[host]['stdout'])[0]
            processor = re.findall(r'\d+', res2[host]['stdout'])[0]
            if int(processor) < 8:
                state = base.FAIL
            items.append(processor)
        items.append(state)
        table.add_row(items)

    '''mem'''
    res = cluster.cluster_cmd(hosts, port, 'free -m |grep Mem', 'check core', True)
    items = ['mem (16G)']
    state = base.PASS
    for host in hosts:
        mem = re.findall(r'\d+', res[host]['stdout'])[0]
        if int(mem) < 15000:
            state = base.FAIL
        items.append(mem)
    items.append(state)
    table.add_row(items)

    '''disk'''
    disks = {'': 'vda'}   # system disk
    for k, v in base.config_get_items(args.c, 'DISK', hosts[0]).items():
        disks[k] = v

    for disk, dev in disks.items():
        # check mount poin
        res_dev = cluster.cluster_cmd(hosts, port, "df  /%s  | grep / | awk '{print $1}'" % disk, 'disk /%s' % disk,
                                      True)
        res_capacity = cluster.cluster_cmd(hosts, port, "df  /%s  | grep / | awk '{print $2}'" % disk, 'disk /%s' % disk, True)
        min_disk_capacity = 0
        if disk == '':
            min_disk_capacity = 100
        else:
            min_disk_capacity = 500

        items = ['/%s %s (%dG)' % (disk, dev, min_disk_capacity)]

        state = base.PASS
        for host in hosts:
            try:
                size = re.findall(r'\d+', res_capacity[host]['stdout'])[0]
                dev_real = res_dev[host]['stdout'][5:-1]  # /dev/{xxx} \n
            except:
                size = "0000000"
                dev_real = '???'
            if int(size) < min_disk_capacity * 1000000:
                state = base.FAIL
            if dev_real != dev:
                if disk != '':
                    state = base.FAIL

            items.append("%sG %s" % (size[:-6], dev_real))
        items.append(state)
        table.add_row(items)


    '''check avx'''
    res = cluster.cluster_cmd(hosts, port, 'cat /proc/cpuinfo |grep -m1 avx','check avx', True)
    items = ['avx']
    state=base.PASS
    for host in hosts:
        avx=re.findall(r'avx\S*',res[host]['stdout'])
        if len(avx) == 0:
            state = base.FAIL
        items.append(str(avx[-1:]))
    items.append(state)
    table.add_row(items)

    '''check glibc'''
    res = cluster.cluster_cmd(hosts, port, 'ldd --version | grep libc', 'check glibc', True)
    items = ['glibc']
    state = base.PASS
    for host in hosts:
        glibc = re.findall(r'\d+.\d+', res[host]['stdout'])[0]
        if os_distribution in ['centos']:
            if os_version in ['7.4', '7.6', '7.7', '7.8', '7.9']:
                if glibc not in ['2.17']:
                    state = base.FAIL
        if os_distribution in ['Kylin']:
            if os_version in ['V10']:
                if glibc not in ['2.28']:
                    state = base.FAIL

        items.append(glibc)
    items.append(state)
    table.add_row(items)

    '''check openssl'''
    res = cluster.cluster_cmd(hosts, port, 'openssl version', 'check openssl', True)
    items = ['openssl']
    state = base.PASS
    for host in hosts:
        version = re.findall(r'(\d+\.\d+\.\S*)', res[host]['stdout'])[0]
        if version not in ['1.1.1f', '1.1.1g', '1.1.1k']:
            state = base.FAIL
        items.append(version)
    items.append(state)
    table.add_row(items)


    '''check ulimit open files'''
    res = cluster.cluster_cmd(hosts, port, 'ulimit -n', 'check open files', True)
    items = ['open files']
    state = base.PASS
    for host in hosts:
        num = res[host]['stdout'].replace('\n', '')
        if int(num) < 100000:
            state = base.FAIL
        items.append(num)
    items.append(state)
    table.add_row(items)

    '''check max user processes'''
    res = cluster.cluster_cmd(hosts, port, 'ulimit -u', 'check max user processes', True)
    items = ['max user processes']
    state = base.PASS
    for host in hosts:
        num = res[host]['stdout'].replace('\n', '')
        if int(num) < 100000:
            state = base.FAIL
        items.append(num)
    items.append(state)
    table.add_row(items)

    '''check root umask'''
    res = cluster.cluster_cmd(hosts, port, 'sudo umask', 'check umask', True)
    items = ['root umask']
    state = base.PASS
    for host in hosts:
        mask = res[host]['stdout'].replace('\n', '')
        if mask not in ['0022']:
            state = base.FAIL
        items.append(mask)
    items.append(state)
    table.add_row(items)

    '''check argo umask'''
    res = cluster.cluster_cmd(hosts, port, 'umask', 'check umask', True)
    items = ['argo umask']
    state = base.PASS
    for host in hosts:
        mask = res[host]['stdout'].replace('\n', '')
        if mask not in ['0002']:
            state = base.FAIL
        items.append(mask)
    items.append(state)
    table.add_row(items)

    '''check firewall'''
    res = cluster.cluster_cmd(hosts, port, 'systemctl status firewalld.service  | grep Active:', 'check firewall', True)
    items = ['firewall']
    state = base.PASS
    for host in hosts:
        value = res[host]['stdout'].replace('\n', '')
        if value == '':
            value = 'Not installed'
        elif value.find('inactive') <= 0:
            value = 'active'
            state = base.FAIL
        else:
            value = 'inactive'
        items.append(value)
    items.append(state)
    table.add_row(items)
    '''check selinux'''
    res = cluster.cluster_cmd(hosts, port, 'getenforce', 'check selinux', True)
    items = ['selinux']
    state = base.PASS
    for host in hosts:
        mask = res[host]['stdout'].replace('\n', '')
        if mask not in ['Disabled', 'Permissive']:
            state = base.FAIL
        items.append(mask)
    items.append(state)
    table.add_row(items)

    '''check sudo'''
    res = cluster.cluster_cmd(hosts, port, 'sudo su - -c "ls -l"', 'check sudo', True)
    items = ['sudo']
    state = base.PASS
    for host in hosts:
        if res[host]['flag']:
            state = base.FAIL
            items.append('fail')
        else:
            items.append('pass')
    items.append(state)
    table.add_row(items)

    '''check spanner'''
    res = cluster.cluster_cmd(hosts, port, 'spanner -prefix nerver_match -get "nerver_match"', 'check spanner',
                              True, 'ls: cannot access /home/argo/easygo/files/upgrade/nerver_match: No such file or directory\n')
    items = ['spanner']
    state = base.PASS
    for host in hosts:
        if res[host]['stderr'].find("ls: cannot access /home/argo/easygo/files/upgrade/nerver_match: No such file or directory") >= 0:
            items.append('pass')
        elif res[host]['stderr'].find(
                "ls: cannot access '/home/argo/easygo/files/upgrade/nerver_match': No such file or directory") >= 0:
            items.append('pass')
        else:
            state = base.FAIL
            items.append('fail')
    items.append(state)
    table.add_row(items)


    print(table)

elif args.md is not None:
    hosts = base.config_get_items(args.c, 'HOSTS')
    host_infos = base.config_get_items(args.c, 'HOSTS', hosts[0])
    port = host_infos['PORT']

    hosts = base.config_get_items(args.c, 'DISK')
    for host in hosts:
        disks = base.config_get_items(args.c, 'DISK', host)
        for disk, dev in disks.items():
            cluster.cluster_cmd([host], port, 'sudo su - -c "mkfs.ext4 -F -L %s /dev/%s"'%(disk, dev),
                                'format disk %s-%s' % (disk, dev), False, None, 'done')

            cluster.cluster_cmd([host], port, 'sudo su - -c "rm -rf /%s && mkdir /%s"' % (disk, disk),
                                'make mount node /%s' % disk)

            cluster.cluster_cmd([host], port, '''sudo su - -c "sed -i '/%s/d' /etc/fstab && echo -e 'LABEL=%s             /%s     ext4    defaults,noatime,nodiratime        0 0' >> /etc/fstab"''' % (disk, disk, disk),
                                'update fstab /%s' % disk)

        cluster.cluster_cmd([host], port, 'sudo su - -c "mount -a"', 'mount disk')


# 系统配置
elif args.init is not None:
    hosts = base.config_get_items(args.c, 'HOSTS')
    host_infos = base.config_get_items(args.c, 'HOSTS', hosts[0])
    port = host_infos['PORT']

    # check os
    res = cluster.cluster_cmd([hosts[0]], port, 'cat /etc/system-release', 'check os', True)
    system_release_info = res[hosts[0]]['stdout']
    os_name, os_major, os_minor, os_patch = base.check_os(system_release_info)
    # print(os_name, os_major, os_minor, os_patch)

    cluster.cluster_cmd(hosts, port, 'sudo loginctl enable-linger argo', 'disable-linger argo')
    # limit
    limits_string = '''* soft nofile 100000
* hard nofile 100000
* soft nproc 100000
* hard nproc 100000'''

    cluster.cluster_cmd(hosts, port,
                        'sudo su - -c "echo -e \\"%s\\" >/etc/security/limits.conf"' % limits_string,
                        'security/limits.conf')
    # /etc/security/limits.conf 优先级高于 /etc/security/limits.d/20-nproc.conf  但是 centos8  没有这个文件
    limits_string = '''* soft nofile 100000
* hard nofile 100000
* soft nproc 100000
* hard nproc 100000'''

    if os_name in ['centos'] and os_major in ['7']:
        cluster.cluster_cmd(hosts, port,
                            'sudo su - -c "echo -e \\"%s\\" >/etc/security/limits.d/20-nproc.conf"' % limits_string,
                            'limits.d/20-nproc.conf')

    # set umask
    config_string = '''
if [ $UID -gt 199 ] && [ "`/usr/bin/id -gn`" = "`/usr/bin/id -un`" ]; then
    umask 002
else
    umask 022
fi'''
    # echo -e ''   echo -e ""
    cluster.cluster_cmd(hosts, port,
                            "echo -e '%s' > ark-config.sh && sudo mv ark-config.sh /etc/profile.d" % config_string,
                            'profile.d/ark-config.sh')

    # disable selinux
    cluster.cluster_cmd(hosts, port, 'sudo setenforce 0', 'disable selinux')
    cluster.cluster_cmd(hosts, port,
                        'sudo sed -i "s/SELINUX=enforcing/SELINUX=disabled/" /etc/selinux/config',
                        'permanently disable selinux')

    # disable firewall
    res = cluster.cluster_cmd(hosts, port, 'sudo systemctl stop firewalld  && sudo systemctl disable firewalld', 'disable firewalld', True)
    # in case of  firewalld not install
    name = 'disable firewalld'
    for host in hosts:
        if res[host]['flag'] is True:
            logger.info(base.align_end('%s : %s : ' % (host, name)) + base.FAILED)
        else:
            logger.info(base.align_end('%s : %s : ' % (host, name)) + base.SUCCEEED)

    # enable-linger argo
    cluster.cluster_cmd(hosts, port, 'sudo loginctl enable-linger argo', 'enable-linger argo')

    # '''en_US.UTF-8'''
    # cluster.cluster_cmd(hosts, port, 'sudo su - -c "echo LANG=\\"en_US.UTF-8\\" > /etc/locale.conf"', 'en_US.UTF-8')
    #
    # '''timezone'''
    # cluster.cluster_cmd(hosts, port, 'sudo su - -c "rm /etc/localtime && ln -s /usr/share/zoneinfo/Asia/Shanghai /etc/localtime"', 'timezone')
    #
    #


elif args.test is not None:
    hosts = base.config_get_items(args.c, 'HOSTS')
    host_infos = base.config_get_items(args.c, 'HOSTS', hosts[0])
    port = host_infos['PORT']


else:
    logger.info(Fore.RED+'Plese use -h for help!'+Style.RESET_ALL)


if __name__ == '__main__':
    pass







