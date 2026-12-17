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
    bash_file = '''
if [ -f /etc/bashrc ]; then
    . /etc/bashrc
fi
export PATH=$PATH:/home/%s/go/bin
export ARGO_GO=/home/%s/go
''' % (args.u, args.u)
    with open('files/scatter/%s_bashrc' % args.u, 'w') as fp:
        fp.write(bash_file)
    new_user = args.u
    if args.p is not None:
        new_user_passwd = args.p
    else:
        new_user_passwd = base.get_random_password(8)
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
        # 添加 argo 用户环境变量
        logger.info('%s : copy %s_bashrc form local to %s .bashrc:' % (host, args.u,args.u))
        base.run_copy(host_infos['IP'], 'files/scatter/%s_bashrc'%args.u, '.bashrc', True, new_user, new_user_passwd, None,host_infos['PORT'],False)
    # 收集集群公钥
    base.run_cmd('cat files/key/key_* > files/key/keys')

    # 分发集群公钥到集群机器
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        logger.info('%s : copy keys form local to %s .ssh/authorized_keys' % (host, args.u))
        base.run_copy(host_infos['IP'], 'files/key/keys', '.ssh/authorized_keys', True, new_user, new_user_passwd, None,host_infos['PORT'],False)

        logger.info('%s : chmod 600 %s .ssh/authorized_keys' % (host, args.u))
        base.run_cmd('chmod 600 .ssh/authorized_keys',host_infos['IP'],host_infos['PORT'],new_user,new_user_passwd)

    #分发go
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        # 分发go.tar.gz到集群
        logger.info('%s : copy go.tar.gz form local to %s ' % (host, args.u))
        base.run_copy(host_infos['IP'], '../go.tar.gz', 'go.tar.gz', True, new_user, new_user_passwd, None,host_infos['PORT'],False)
        # 解压缩go.tar.gz
        logger.info('%s : extract go.tar.gz %s ' % (host, args.u))
        base.run_cmd('tar xzf go.tar.gz',host_infos['IP'],host_infos['PORT'],new_user,new_user_passwd)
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
        base.run_cmd('epython3 go\/common\/pycommon\/utils\/misc.py -a "%s"' % hosts_string, host_infos['IP'],host_infos['PORT'], new_user,new_user_passwd)
    # 遍历集群机器 删除掉 go.tar.gz
    for host in hosts:
        host_infos = base.config_get_items(args.c, 'HOSTS', host)
        logger.info('%s : delete go.tar.gz %s ' % (host, args.u))
        base.run_cmd('rm go.tar.gz', host_infos['IP'], host_infos['PORT'], new_user, new_user_passwd)
    logger.info('Create %s succeed'%args.u)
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
        system_release = re.findall('(\S+)\D+(\d+.\d+)', res[host]['stdout'])[0]
        os_distribution = system_release[0]
        os_version = system_release[1]
        if os_distribution == 'CentOS':
            if os_version not in ['7.4', '7.6', '7.7', '7.8', '7.9']:
                state = base.FAIL
        elif os_distribution == 'openEuler':
            if os_version not in ['20.03']:
                state = base.FAIL
        else:
            os_distribution = 'unknown'
            os_version = 'x.x'
            state = base.FAIL
        items.append(os_distribution + ' ' + os_version)
    items.append(state)
    table.add_row(items)

    '''check core'''
    res = cluster.cluster_cmd(hosts, port,  'cat /proc/cpuinfo| grep "physical id"| sort| uniq| wc -l', 'check core', True)
    res1 = cluster.cluster_cmd(hosts, port, 'cat /proc/cpuinfo| grep "cpu cores"| uniq', 'check core', True)
    res2 = cluster.cluster_cmd(hosts, port, 'cat /proc/cpuinfo| grep "processor"| wc -l', 'check core', True)
    items = ['core (4/8)']
    state = base.PASS
    for host in hosts:
        num = re.findall('\d+', res[host]['stdout'])[0]
        core = re.findall('\d+', res1[host]['stdout'])[0]
        processor = re.findall('\d+', res2[host]['stdout'])[0]
        if int(num) * int(core) < 4 or int(processor) < 8:
            state = base.FAIL
        items.append(num+'x'+core+'/'+processor)
    items.append(state)
    table.add_row(items)

    '''mem'''
    res = cluster.cluster_cmd(hosts, port, 'free -m |grep Mem', 'check core', True)
    items = ['mem (16G)']
    state = base.PASS
    for host in hosts:
        mem = re.findall('\d+', res[host]['stdout'])[0]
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
                size = re.findall('\d+', res_capacity[host]['stdout'])[0]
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
        avx=re.findall('avx\S*',res[host]['stdout'])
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
        glibc = re.findall('\d+.\d+', res[host]['stdout'])[0]
        if glibc not in ['2.17']:
            state = base.FAIL
        items.append(glibc)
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
                              True, 'ls: cannot access /home/argo/go/files/upgrade/nerver_match: No such file or directory\n')
    items = ['spanner']
    state = base.PASS
    for host in hosts:
        if res[host]['stderr'].find("ls: cannot access /home/argo/go/files/upgrade/nerver_match: No such file or directory") >= 0:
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

    '''buckup sys conf'''
    install_buckup_path = base.get_date(None,"buckup_sys_conf_%Y_%m_%d_%H_%M_%S")
    logger.info(install_buckup_path)
    res = cluster.cluster_cmd(hosts, port, 'sudo su - -c "mkdir /tmp/%s && '
                                           'cd /tmp/%s && '
                                           'cp -R /etc/yum.repos.d/ ./ && '
                                           'cp -R /etc/resolv.conf ./ && '
                                           'cp -R /etc/sysctl.conf ./"'
                              %(install_buckup_path,install_buckup_path), 'buckup sys conf')
    '''install tools'''
    logger.info('install tools')
    tools=['nc','net-tools', 'sysstat', 'wget', 'dstat', 'screen', 'mariadb-libs', 'vim', 'rsync perf']
    for tool in tools:
        result = cluster.cluster_cmd(hosts, port, 'sudo yum install -y %s'%tool, '', True)
        for host in hosts:
            if result[host]['stdout'].find('Nothing to do')>=0 or result[host]['stdout'].find('Complete!')>=0:
                logger.info(base.align_end('%s : install %s : ' % (host, tool)) + base.SUCCEEED)
            else:
                logger.info(base.align_end('%s : install %s : ' % (host, tool)) + base.FAILED)
                exit()

    '''soft/log'''
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "mkdir -p /opt/soft/log && chmod -R 777 /opt/soft/log/"','/opt/soft/log')
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "mkdir -p /metadata && chmod -R 777 /metadata"','/metadata')

    '''history format'''
    cluster.cluster_cmd(hosts, port, '''sudo su - -c "sed -i '/HISTTIMEFORMAT=/d' /etc/profile && \
                        echo 'export HISTTIMEFORMAT=\\"%Y-%m-%d %H:%M:%S  \`whoami\` \\"' >> /etc/profile && \
                        source /etc/profile"''','history format')
    '''en_US.UTF-8'''
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "echo LANG=\\"en_US.UTF-8\\" > /etc/locale.conf"','en_US.UTF-8')

    '''timezone'''
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "rm /etc/localtime && ln -s /usr/share/zoneinfo/Asia/Shanghai /etc/localtime"', 'timezone')

    '''crond'''
    crond_string = '''cat > /etc/cron.d/fangzhou <<EOF
30 1 * * * root find /tmp/ -mtime +7 -name "hadoop-unjar*" -exec rm -rf {} \;
30 1 * * * root find /opt/soft/log/ -mtime +7 -name "*" -type f -exec rm -rf {} \;
30 1 * * * root find /data/micro-services/ -mtime +7 -name "*.log" -type f -exec rm -rf {} \;
30 1 * * * root find /data/micro-services/ -mtime +7 -name "*.out" -type f -exec rm -rf {} \;
30 1 * * * root /bin/cp -rf /var/log/analysys-mysql/mysql.log /var/log/analysys-mysql/bak_mysql.log && echo "backup" > /var/log/analysys-mysql/mysql.log
30 1 * * * root /bin/cp -rf /var/log/analysys-mysql/slow.log /var/log/analysys-mysql/bak_slow.log && echo "backup" > /var/log/analysys-mysql/slow.log
30 1 * * * root /bin/cp -rf /var/log/ambari-server/ambari-server.log /var/log/ambari-server/bak_ambari-server.log && echo "clean" > /var/log/ambari-server/ambari-server.log
EOF'''
    crond_string = crond_string.replace('"', '\\"')
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "%s"'%crond_string, 'crond fangzhou')

    '''disable selinux'''
    res = cluster.cluster_cmd(hosts, port, 'sudo su - -c "getenforce"', 'getenforce', True)
    for host in hosts:
        if res[host]['stdout'].find('Disabled') < 0 and res[host]['stdout'].find('Permissive') < 0:
            cluster.cluster_cmd(hosts, port, 'sudo su - -c "setenforce 0"', 'disable selinux')

    '''disable firewall selinux'''
    '''第1变，静默执行'''
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "systemctl stop firewalld.service && '
                                     'systemctl disable firewalld.service && systemctl stop postfix.service && '
                                     'systemctl disable postfix.service && systemctl stop irqbalance && '
                                     'systemctl disable irqbalance && systemctl enable rc-local.service && '
                                     'systemctl start rc-local.service"', 'disable firewall', True)
    '''第2变，正常执行'''
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "systemctl stop firewalld.service && '
                                     'systemctl disable firewalld.service && systemctl stop postfix.service && '
                                     'systemctl disable postfix.service && systemctl stop irqbalance && '
                                     'systemctl disable irqbalance && systemctl enable rc-local.service && '
                                     'systemctl start rc-local.service"', 'disable firewall')

    '''remove ctrl-alt-del'''
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "rm -rf /usr/lib/systemd/system/ctrl-alt-del.target"',
                        'remove ctrl-alt-del')
    '''security/limits.conf'''
    limits_string = '''* soft nofile 100000
* hard nofile 100000
* soft nproc 100000
* hard nproc 100000'''
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "echo -e \\"%s\\" >/etc/security/limits.conf"' % limits_string,
                        'security/limits.conf')

    '''system.conf'''
    cluster.cluster_cmd(hosts, port,'''sudo su - -c "sed -i 's/4096/100000/g' /etc/security/limits.d/20-nproc.conf && \
    sed -i 's/#DefaultLimitCORE=/DefaultLimitCORE=infinity/g' /etc/systemd/system.conf && \
    sed -i 's/#DefaultLimitNOFILE=/DefaultLimitNOFILE=100000/g' /etc/systemd/system.conf && \
    sed -i 's/#DefaultLimitNPROC=/DefaultLimitNPROC=100000/g' /etc/systemd/system.conf && \
    sed -i 's/#DefaultLimitCORE=/DefaultLimitCORE=infinity/g' /etc/systemd/user.conf && \
    sed -i 's/#DefaultLimitNOFILE=/DefaultLimitNOFILE=100000/g' /etc/systemd/user.conf && \
    sed -i 's/#DefaultLimitNPROC=/DefaultLimitNPROC=100000/g' /etc/systemd/user.conf"''',
                        'system.conf')
    'daemon-reload'
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "systemctl daemon-reload"','daemon-reload')

    '''pam.d/login'''
    cluster.cluster_cmd(hosts, port, '''sudo su - -c "sed -i '/session required pam_limits.so/d' /etc/pam.d/login && \
    echo 'session required pam_limits.so' >> /etc/pam.d/login"''','pam.d/login')

    '''system.conf'''
    sysctl_string = '''cat > /etc/sysctl.conf <<EOF
net.ipv4.tcp_sack = 1
net.ipv4.tcp_window_scaling = 1
net.ipv4.tcp_timestamps = 0
net.ipv4.tcp_syncookies = 1
net.ipv4.tcp_fin_timeout = 1
net.ipv4.tcp_tw_reuse = 1
net.ipv4.tcp_tw_recycle = 0
net.ipv4.tcp_synack_retries = 1
net.ipv4.tcp_syn_retries = 1
net.ipv4.tcp_keepalive_time = 30
net.ipv4.ip_local_port_range = 20000 65000
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_max_tw_buckets = 30000
net.ipv4.tcp_max_orphans = 3276800
net.ipv4.tcp_max_syn_backlog = 262144
net.ipv4.tcp_rmem = 4096 87380 4194304
net.ipv4.tcp_wmem = 4096 16384 4194304
net.ipv4.tcp_mem = 94500000 915000000 927000000
net.ipv4.icmp_echo_ignore_broadcasts = 1
net.core.wmem_default = 8388608
net.core.rmem_default = 8388608
net.core.rmem_max = 16777216
net.core.wmem_max = 16777216
net.core.somaxconn = 16384
net.core.netdev_max_backlog = 16384
vm.swappiness = 10
fs.inotify.max_user_watches = 524288
fs.inotify.max_user_instances = 256
fs.inotify.max_queued_events = 32768
EOF'''
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "%s"' % sysctl_string, 'sysctl.conf')
    cluster.cluster_cmd(hosts, port, 'sudo su - -c "sysctl -p"', 'sysctl -p')

elif args.test is not None:
    hosts = base.config_get_items(args.c, 'HOSTS')
    host_infos = base.config_get_items(args.c, 'HOSTS', hosts[0])
    port = host_infos['PORT']


else:
    logger.info(Fore.RED+'Plese use -h for help!'+Style.RESET_ALL)


if __name__ == '__main__':
    pass







