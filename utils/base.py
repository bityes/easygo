import configparser
import subprocess
import paramiko
import urllib.request
import urllib.parse
import logging
import pexpect
import random
import re
import sys
import os
import time
import json
from colorama import Fore, Back, Style
logger = logging.getLogger('argo_logger')  #记录器
# logger.debug('test')
# logger.info('info')
threads_response={}

PASS = Fore.LIGHTGREEN_EX + 'Pass' + Style.RESET_ALL
FAIL = Fore.LIGHTRED_EX + 'Fail' + Style.RESET_ALL
SUCCEEED=Fore.LIGHTGREEN_EX + 'Succeed' + Style.RESET_ALL
SUCCEED = Fore.LIGHTGREEN_EX + 'Succeed' + Style.RESET_ALL
FAILED = Fore.LIGHTRED_EX + 'Failed' + Style.RESET_ALL


def align_end(source):
    if len(source)<100:
        length=100
    elif len(source)<120:
        length=120
    elif len(source)<150:
        length=150
    else:
        return source + ' '
    return source +(length-len(source))*' '

def start_threads(threads=None):
    for thread in threads:
        thread.start()
def join_threads(threads=None):
    for thread in threads:
        thread.join()

def md5_get(source=None):
    response = run_cmd('md5sum %s' % source)
    return response['stdout'].split()[0].strip()

def md5_check(source=None,target=None):
    response=run_cmd('md5sum %s'%source)
    source_md5=response['stdout'].split()[0]
    response = run_cmd('md5sum %s' % target)
    target_md5 = response['stdout'].split()[0]
    if source_md5 == target_md5:
        return True
    else:
        return False


def get_random_password(number=None):
    if number is None:
        number = 8
    temp = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9',
            'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm',
            'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z',
            'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M',
            'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z',
            '~', '!', '@', '#', '$', '^', '&', '*', '(', ')']
    password = ''
    for i in range(number):
        index = random.randint(0, len(temp) - 1)
        password += temp[index]
    return password
# 去掉文件名的路径
def get_pure_file_name(file=''):
    return file.split('/')[-1]

# 处理一些异常
def handle_exception(infomation=None):
    while True:
        if infomation is None:
            select = input(Fore.LIGHTRED_EX+'Quit(q) or Ignore(i) ?:'+Style.RESET_ALL)
        else:
            select = input(Fore.LIGHTRED_EX + '%s or Quit(q) or Ignore(i) ?:' % infomation + Style.RESET_ALL)
        if select == 'q':
            exit()
        elif select == 'i':
            return None
        else:
            print('Please check input:%s' % select)
            data=select
            while True:
                select = input(Fore.LIGHTRED_EX + 'Yes(y) or No(n)?:' + Style.RESET_ALL)
                if select == 'y':
                    return data
                elif select == 'n':
                    break
                else:
                    print(Fore.LIGHTYELLOW_EX+"Please input 'q' or 'i' and end with Enter "+Style.RESET_ALL)
                    continue
def handle_commit(infomation):
    print('%s' % infomation)
    while True:
        select = input(Fore.LIGHTRED_EX + 'Yes(y) or No(n)?:' + Style.RESET_ALL)
        if select == 'y':
            return True
        elif select == 'n':
            return False
        else:
            print(Fore.LIGHTYELLOW_EX + "Please input 'y' or 'n' and end with Enter " + Style.RESET_ALL)
            continue


# 格式化版本号
def format_version(version='0.0.0', split_flag='.'):
    return list(map(lambda x: int(x), version.split(split_flag)))

# 返回 1>2 hign 1<2 low 1=2 eq
def version_cmp(versoin1,version2):
    format_version_1=format_version(versoin1)
    format_version_2=format_version(version2)
    if len(format_version_1)!=len(format_version_2):
        raise Exception('version len error')

    for num in range(len(format_version_1)):
        if format_version_1[num]>format_version_2[num]:
            return 'high'
        elif format_version_1[num]<format_version_2[num]:
            return 'low'
    return 'eq'

# 程序启动目录
def get_runtime_path():
    return os.path.abspath('.')

def get_date(time_strap=None, date_formate="%Y-%m-%d %H:%M:%S", ):
    return time.strftime(date_formate, time.localtime(time_strap))

#写入list[[k1,v1],[k2,v2]] 创建或者修改
def config_set_items(conf_file=None,section=None,options=None):
    config = configparser.ConfigParser()
    config.read(conf_file)
    if config.has_section(section) is False:
        config.add_section(section)
    for key_value in options:
        config.set(section,key_value[0],key_value[1])
    fd = open(conf_file, 'w')
    config.write(fd)
def get_keys_form_dicts(dicts=None,value=None):
    keys = []
    for key,values in dicts.items():
        if value in values:
            keys.append(key)
    return keys

# 如果 section=None  则返回所有section
# 如果 option=None 且item_name=None 则返回所有option
# 如果 option=None 且item_name!=None 则返回所有option下的item
# 如果 option!=None item_name!=None 则返回一个item 否则返回所有item
# print(base.config_get_items(args.c, None, None,None))
# print(base.config_get_items(args.c,'HOSTS',None,None))
# print(base.config_get_items(args.c, 'HOSTS', None, 'IP'))
# print(base.config_get_items(args.c, 'HOSTS', 'ark2', 'IP'))
# 如果文件不存在 section！=None  会报错 =None不报错
def config_get_items(conf_file=None, section=None,option=None, item_name=None):
    config = configparser.ConfigParser()
    config.read(conf_file)
    if section is None:
        return config.sections()
    elif section not in config.sections():
        logger.debug('section not in %s' % (conf_file))
        raise Exception('config file error')

    if option is None:
        #返回所有option key
        if item_name is None:
            return config.options(section)
        #返回option key-value
        else:
            items = {}
            options = config.options(section)
            for option in options:
                hostinfos = eval(config[section][option])
                if item_name is None:
                    items[option] = hostinfos
                else:
                    items[option] = hostinfos[item_name]
            return items
    else:
        if option not in config.options(section):
            logger.debug('option:%s not in %s' % (option, conf_file))
            raise Exception('config file error')
        #返回整option #
        if item_name is None:
            try:
                option_value = eval(config[section][option])
            except:
                return config[section][option]
            else:
                if isinstance(option_value, dict) or isinstance(option_value, list):
                    return option_value
                else:
                    return config[section][option]
        # 返回整option 中的一个item
        else:
            return eval(config[section][option])[item_name]
#获取系统环境变量
def get_user():
    return os.environ.get('USER')
def get_home():
    return os.environ.get('HOME')
def get_hostname():
    return os.environ.get('HOSTNAME')

# # print(client.client.request('auth',url))
# expect_sends=[[]]
def su_do(user=None,expect_sends=None,sudo=False,echo=False,timeout=30):
    if sudo is True:
        sudo = 'sudo '
    else:
        sudo = ''
    ex = pexpect.spawn('%ssu - %s' % (sudo,user), encoding='utf-8',timeout=timeout)
    if echo is True:
        ex.logfile = sys.stdout
    if expect_sends is not None:
        for expect_send in expect_sends:
            ex.expect(expect_send[0])
            ex.sendline(expect_send[1])
    ex.sendline('')
    ex.expect(CMD_END)
    ex.sendline('exit')
    ex.expect(pexpect.EOF)
    ex.close()

#expect login
CMD_END='\$|\#'
def login_passwd(user=None,host=None,passwd=None,expect_sends=None,port=22,debug=False):
    try:
        port=int(port)
        ex = pexpect.spawn('ssh %s@%s -p %d' % (user, host, port), encoding='utf-8')
        # ex.logfile = sys.stdout
        if debug is True:
            ex.logfile=sys.stdout
        response=ex.expect(['yes/no', 'password',CMD_END], timeout=8)
        #print('response%d'%response)
        if response == 0:
            logger.debug('save known_hosts')
            ex.sendline('yes')
            logger.debug('passwd')
            ex.expect('password')
            ex.sendline(passwd)
        elif response == 1:
            logger.debug('passwd')
            ex.sendline(passwd)
        elif response == 2:
            logger.debug('no need passwd')
            ex.sendline('')
        if expect_sends is not None:
            for expect_send in expect_sends:
                ex.expect(expect_send[0])
                ex.sendline(expect_send[1])
            read_string=''
            for i in range(10):
                read_string+=ex.read_nonblocking(1)

        ex.sendline('')
        ex.expect(CMD_END)
        ex.sendline('exit')
        ex.expect(pexpect.EOF)
        ex.close()
    except Exception as e:
        logger.debug(e)
        return 'Exception'
    else:
        return read_string


def creat_user(user, host, passwd,new_user,new_user_passwd,sudo_permission=False,port=22):
    port = int(port)
    cmd_tmp=[[CMD_END, 'sudo useradd %s' % new_user],
             [CMD_END, 'sudo passwd %s' % new_user],
             ['New password:', '%s' % new_user_passwd],
             ['Retype new password:', '%s' % new_user_passwd]]
             #['新的 密码：', '%s' % new_user_passwd],
             #['重新输入新的 密码：', '%s' % new_user_passwd]]
    if sudo_permission is True:
        cmd_tmp.append([CMD_END, 'sudo su -c "echo %s  ALL=\(ALL\)    NOPASSWD: ALL > /etc/sudoers.d/sudo_%s"' % (new_user,new_user)])
    login_passwd(user, host, passwd,cmd_tmp ,port)

def delete_user(user, host, passwd,new_user,sudo_permission=False,port=22):
    port = int(port)
    cmd_tmp = [[CMD_END, 'sudo userdel %s' % new_user],
               [CMD_END, 'sudo rm -rf /home/%s' % new_user]]
    if sudo_permission is True:
        cmd_tmp.append([CMD_END, 'sudo rm -f /etc/sudoers.d/sudo_%s' % new_user])
    login_passwd(user, host, passwd, cmd_tmp, port)

def login_passwd_gen_key(user=None,host=None,passwd=None,overwrite=False,port=22):
    port = int(port)
    ex = pexpect.spawn('ssh %s@%s -p %d' % (user, host, port), encoding='utf-8')
    #ex.logfile = sys.stdout
    response = ex.expect(['yes/no', 'password', CMD_END], timeout=8)
    if response == 0:
        logger.debug('save known_hosts')
        ex.sendline('yes')
        logger.debug('passwd')
        ex.expect('password')
        ex.sendline(passwd)
    elif response == 1:
        logger.debug('passwd')
        ex.sendline(passwd)
    elif response == 2:
        logger.debug('no passwd')
        ex.sendline('')
        pass
    if ex.expect([CMD_END])==0:
        ex.sendline('ssh-keygen -m pem -t rsa')
    if ex.expect(['ssh/id_rsa'])==0:
        ex.sendline('')
    # 如果key已经存在 退出或者覆盖
    response=ex.expect(['y/n', 'no passphrase'], timeout=8)
    if response==0:
        if overwrite is False:
            ex.sendline('n')
            ex.expect(CMD_END)
            ex.sendline('exit')
            ex.expect(pexpect.EOF)
            ex.close()
            return 0
        else:
            ex.sendline('y')
            ex.expect('no passphrase')
            ex.sendline('')
    elif response==1:
        ex.sendline('')
    ex.expect('again')
    ex.sendline('')
    ex.expect(CMD_END)
    ex.sendline('exit')
    ex.expect(pexpect.EOF)
    ex.close()
    return 0
def save_known_hosts(user=None,host=None,passwd=None,expect_sends=None,port=22,debug=False):
    port = int(port)
    try:
        port = int(port)
        ex = pexpect.spawn('ssh %s@%s -p %d' % (user, host, port), encoding='utf-8')
        # ex.logfile = sys.stdout
        if debug is True:
            ex.logfile = sys.stdout
        response = ex.expect(['yes/no',CMD_END], timeout=8)
        # print('response%d'%response)
        if response == 0:
            logger.debug('save known_hosts')
            ex.sendline('yes')
        elif response == 1:
            logger.debug('no need passwd')
            ex.sendline('')
        if expect_sends is not None:
            for expect_send in expect_sends:
                ex.expect(expect_send[0])
                ex.sendline(expect_send[1])
            read_string = ''
            for i in range(10):
                read_string += ex.read_nonblocking(1)
        ex.sendline('')
        ex.expect(CMD_END)
        ex.sendline('exit')
        ex.expect(pexpect.EOF)
        ex.close()
    except Exception as e:
        logger.debug(e)
        return 'Exception'
    else:
        return read_string


speed = 1000000
start_time = 0
delay_time = 8192 / speed
old_time = 0
blocks_num_div = 1
blocks_num = 1

down_file_name=None
def _down_progress(a, b, c):
    '''回调函数
    @a:已经下载的数据块
    @b:数据块的大小
    @c:远程文件的大小
    '''
    global old_time
    global blocks_num
    global blocks_num_div
    global down_file_name
    new_time = time.time()
    if old_time == 0:
        old_time = new_time
        return 0
    if blocks_num == blocks_num_div:
        d_time = new_time - old_time
        speed=b*blocks_num_div/d_time/1000000
        if blocks_num_div == 100:
            pass
        elif blocks_num_div==1:
            blocks_num_div=2
        elif blocks_num_div==2:
            blocks_num_div=5
        elif blocks_num_div==5:
            blocks_num_div=10
        elif blocks_num_div==10:
            blocks_num_div=100
        if d_time < 0.001:
            blocks_num_div = 1000

        per = 50.0 * a * b / c
        per=round(per)
        if per<1:
            if c <= b * 10:
                per=2
            else:
                per=1
        if per > 50 or c<=b*10:
            per = 50
        #print( end='', flush=True)
        print('\r' *int(per),'0|',end='', flush=True)
        print(Fore.LIGHTGREEN_EX+'#' * (int(per)+1)+Style.RESET_ALL,end='', flush=True)
        print(' '*(50-int(per)-1)+'|%d%% speed:%.2fM/s    %.2fM :  '%(per*2,speed,c/1000000)+down_file_name+' '*4, end='', flush=True)
        #print('%.2f%%' % per, 'Speed:%.2fM' % (8192 * 1000 / d_time / 1000000))

        blocks_num = 1
        old_time = new_time
    else:
        blocks_num += 1


# 下载文件 格式如下 http 或 https 开头   filename 需要指定否则会下载成临时文件（位置不清楚？）
# base.download('http://localhost:3389/ark_centos7_4.1.17.tar.gz','ark.tar.gz')

def download(url=None, filename=None, wget=False, username=None, password=None):
    global down_file_name
    down_file_name = filename
    logger.debug('Download %s to %s....' % (url, filename))
    if wget is True:
        pass
    else:
        if username is not None:
            password_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
            password_mgr.add_password(None, url, user=username, passwd=password)
            auth_handler = urllib.request.HTTPBasicAuthHandler(password_mgr)
            opener = urllib.request.build_opener(auth_handler)
            urllib.request.install_opener(opener)
        urllib.request.urlretrieve(url=url, filename=filename,reporthook=_down_progress)# 进度显示 reporthook=down_progress  调用太频繁 还需要优化一下
        print('')


#如果使用paramiko sftp 则必须填写文件名 只填写路径会报错  SCP方式必须做好互信之后可用则没有问题 -r可递归复制目录
def run_copy(host=None,local_file=None,remote_file=None,local2remote=True,user=None,passwd=None,private_key=None,port=22,scp=True,sudo=False):
    if scp is True:
        if sudo is True:
            sudo ='sudo '
        else:
            sudo = ''
        if local2remote is True:
            response = run_cmd('%sscp -P %s -r %s %s:%s'%(sudo,port,local_file,host,remote_file))
        else:
            response = run_cmd('%sscp -p %s -r %s:%s %s'% (sudo,port,host, remote_file, local_file))
        return response
    else:
        try:
            port=int(port)
            if user is None:
                user = get_user()
            tran = paramiko.Transport((host, port))
            if passwd is None:
                if private_key is not None:
                    private_key = paramiko.RSAKey.from_private_key_file(private_key)
                else:
                    private_key = paramiko.RSAKey.from_private_key_file(get_home()+'/.ssh/id_rsa')
                tran.connect(username=user, pkey=private_key)
            else:
                tran.connect(username=user,password=passwd)
            sftp=paramiko.SFTPClient.from_transport(tran)
            if local2remote is True:
                sftp.put(local_file,remote_file)
            else:
                sftp.get(remote_file,local_file)
            tran.close()
        except Exception as e:
            logger.debug(e)
            raise e


def run_cmd(cmd='',host=None,port=22, user=None, passwd=None, private_key=None, realtime=False):
    # host localhost不可用
    # user 默认为当前用户
    if host is None:
        p = subprocess.Popen(
                cmd,
                shell=True,
                universal_newlines=True,
                stderr=subprocess.PIPE,
                stdout=subprocess.PIPE,
                bufsize=1024*1024
        )
        try:
            # realtime模式下当输出数据很多的时候 貌似有点异常 无法继续运行 所以cmd &> /tmp/xxx.log 重定向到日志中比较妥当
            if realtime is True:
                rc = None
                stdout = ''
                stderr = ''
                while True:
                    output = p.stdout.readline()
                    if output == '' and p.poll() is not None:
                        break
                    if output:
                        stdout+=output
                        print(output.strip())

                    output = p.stderr.readline()
                    if output == '' and p.poll() is not None:
                        break
                    if output:
                        stderr += output
                        print(output.strip())

                # while subprocess.Popen.poll(p) == None:
                #     r = p.stdout.readline().strip()
                #     if r:
                #         stdout += r
                #         print(r)
                #     r = p.stderr.readline().strip()
                #     if r:
                #         stderr += r
                #         print(r)
                # print(p.stdout.readline().strip())
                # print(p.stderr.readline().strip())

                rc = p.poll()
            else:
                (stdout, stderr) = p.communicate()
                rc = p.returncode
        except subprocess.TimeoutExpired:
            p.kill()
            (stdout, stderr) = p.communicate()
        finally:
            logger.debug('cmd:%s rc:%s,stdout:%s,stderr:%s'%(cmd,rc,stdout,stderr))
        return {'rc': rc, 'stdout': stdout, 'stderr': stderr}
    else:
        sshclient=paramiko.client.SSHClient()
        sshclient.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        sshclient.load_system_host_keys()
        if passwd is None:
            if private_key is None:
                private_key = paramiko.RSAKey.from_private_key_file(get_home()+'/.ssh/id_rsa')
            else:
                private_key = paramiko.RSAKey.from_private_key_file(private_key)
            sshclient.connect(host, port, user, pkey=private_key)
        else:
            sshclient.connect(host, port, user,passwd)
        stdin, stdout, stderr = sshclient.exec_command(cmd)
        rc = stdout.channel.recv_exit_status()
        stdout_string = ''
        for out in stdout.readlines():
            stdout_string += out
        stderr_string = ''
        for out in stderr.readlines():
            stderr_string += out
        logger.debug('cmd:%s stdout:%s stderr:%s' % (cmd,stdout_string,stderr_string))
        return {'rc': rc, 'stdout': stdout_string, 'stderr': stderr_string}


def Urlopen(url=None,data=None):
    url = url
    #如果data 有值字典则转换成字节流 则是Post请求 否则则是get请求
    if data is not None:
        data=bytes(urllib.parse.urlencode(data),encoding='utf8')
    with urllib.request.urlopen(url,data) as response:
        data = response.read()
        return data.decode('utf-8')


def post(url, data, body=True):
    if body:
        data = json.dumps(data).encode('utf-8')
    else:
        data = urllib.parse.urlencode(data).encode('utf-8')
    req = urllib.request.Request(url, data=data, method='POST')
    response = urllib.request.urlopen(req)
    return response.read().decode('utf-8')


def check_os(system_release):
    if system_release.find('CentOS') >= 0:
        os_name = 'centos'
        system_release_list = re.findall('\D+(\d+).(\d+).(\d+)', system_release)[0]
        os_major = system_release_list[0]
        os_minor = system_release_list[1]
        os_patch = system_release_list[2]
        return os_name, os_major, os_minor, os_patch

    if system_release.find('openEuler') >= 0:
        distribution_version = re.findall('(\S+)\D+(\d+.\d+)', system_release)[0]
        os_distribution = distribution_version[0]
        os_version = distribution_version[1]
        return os_distribution, os_version

    if system_release.find('Kylin') >= 0:
        os_name = 'kylin'
        if system_release.find('V10') >= 0:
            os_major = 'V10'
        else:
            os_major = 'unknown'
        if system_release.find('Terel') >= 0:
            os_minor = 'Terel'
        elif system_release.find('Sword') >= 0:
            os_minor = 'Sword'
        elif system_release.find('Lance') >= 0:
            os_minor = 'Lance'
        else:
            os_minor = 'unknown'
        os_patch = ''
        return os_name, os_major, os_minor, os_patch
    else:
        return 'unknown', 'unknown', 'unknown', 'unknown'



if __name__ == '__main__':
  pass



