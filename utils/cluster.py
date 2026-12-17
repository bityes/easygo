from utils import base
import logging
import threading
from colorama import Fore, Back, Style
logger = logging.getLogger('argo_logger')  #记录器

def get_ssh_port():
    response = base.run_cmd("netstat -antp | grep sshd | grep 0.0.0.0 | awk '{print $4}'| awk -F: '{print $2}'")
    if response['stderr'] is '':
        return response['stdout']
    else:
        return None


def cluster_cmd_(cluster_hosts=None,port=22,cmd=None,name='',silence=False,err_flag=None,out_flag=None):
    result = {}

    def run_cmd(host=None):
        logger.debug('%s : %s ' % (host, name))
        response = base.run_cmd('%s' % cmd, host, port)
        if response.get(host) is None:
            result[host] = {}
        # 标准输出关键词判断成功与否
        if out_flag is not None:
            # 成功关键词 成功
            if response['stdout'].find(out_flag) >= 0:
                result[host]['flag'] = False
                logger.debug(host + ' : %s succeed' % (name))
            else:
                result[host]['flag'] = True
                logger.debug(host + ' : %s %s' % (name, response['stderr']))
        # 标准错误输出判断成功与否
        else:
            # 错误关键词 错误
            if err_flag is not None:
                if response['stderr'].find(err_flag) >= 0:
                    result[host]['flag'] = True
                    logger.debug(host + ' : %s %s' % (name, response['stderr']))
                else:
                    result[host]['flag'] = False
                    logger.debug(host + ' : %s succeed' % (name))
            # 默认有标准错误测认为失败
            else:
                if response['stderr'] is not '':
                    result[host]['flag'] = True
                    logger.debug(host + ' : %s %s'%(name,response['stderr']))
                else:
                    result[host]['flag'] = False
                    logger.debug(host + ' : %s succeed'%(name))

        result[host]['stdout'] = response['stdout']
        result[host]['stderr'] = response['stderr']
    threads = []
    for host in cluster_hosts:
        threads.append(threading.Thread(target=run_cmd, args=(host,)))
    base.start_threads(threads)
    base.join_threads(threads)
    if silence is False:
        for host in cluster_hosts:
            if result[host]['flag'] is True:
                logger.info(base.align_end('%s : %s : ' % (host,name)) + base.FAILED)
                exit(1)
            else:
                logger.info(base.align_end('%s : %s : ' % (host,name)) + base.SUCCEEED)
    return result


def cluster_cmd(cluster_hosts=None,port=22,cmd=None,name='',silence=False,err_flag=None,out_flag=None):
    result = {}
    def run_cmd(host=None):
        logger.debug('%s : %s ' % (host, name))
        response = base.run_cmd('%s' % cmd, host, port)
        if response.get(host) is None:
            result[host] = {}
        # 标准输出关键词判断成功与否
        if out_flag is not None:
            # 成功关键词 成功
            if response['stdout'].find(out_flag) >= 0:
                result[host]['flag'] = False
                logger.debug(host + ' : %s succeed' % (name))
            else:
                result[host]['flag'] = True
                logger.debug(host + ' : %s %s' % (name, response['stderr']))
        # 标准错误输出判断成功与否
        elif err_flag is not None:
            # 错误关键词 错误
            if response['stderr'].find(err_flag) >= 0:
                result[host]['flag'] = True
                logger.debug(host + ' : %s %s' % (name, response['stderr']))
            else:
                result[host]['flag'] = False
                logger.debug(host + ' : %s succeed' % (name))
            # 返回状态码不为0 失败
        else:
            if response['rc'] != 0:
                result[host]['flag'] = True
                logger.debug(host + ' : %s %s' % (name, response['stderr']))
            else:
                result[host]['flag'] = False
                logger.debug(host + ' : %s succeed'%( name))

        result[host]['stdout'] = response['stdout']
        result[host]['stderr'] = response['stderr']
    threads = []
    for host in cluster_hosts:
        threads.append(threading.Thread(target=run_cmd, args=(host,)))
    base.start_threads(threads)
    base.join_threads(threads)
    if silence is False:
        for host in cluster_hosts:
            if result[host]['flag'] is True:
                logger.info(base.align_end('%s : %s : ' % (host,name)) + base.FAILED)
                exit(1)
            else:
                logger.info(base.align_end('%s : %s : ' % (host,name)) + base.SUCCEEED)
    return result


# 集群并发删除文件
def delete_package(cluster_hosts=None, port=22, target=None,silence=False):
    cmd = 'rm -r %s' % (target)
    return cluster_cmd(cluster_hosts, port, cmd, 'delete %s' % (target),silence)

# 集群并发解压到指定路径
def extract_package(cluster_hosts=None, port=22, source=None, target=None):
    cmd = 'tar -xzmf %s -C %s' % (source, target)
    return cluster_cmd(cluster_hosts, port, cmd, 'extract %s to %s' % (source, target))


# 多线程分发文件到集群 可以在任意一台机器上执行
def distribute_package(cluster_hosts=None, port=22, source=None, target=None, silence=False, sudo=False):
    result = {}
    
    def copy_package(host=None):
        logger.debug('%s : distribute %s to %s' % (host, source, target))
        response = base.run_copy(host, source, target, scp=True, port=port, sudo=sudo)

        if result.get(host) is None:
            result[host] = {}

        if response['rc'] != 0:
            result[host]['flag'] = True
            logger.error(host + ' : ' + Fore.LIGHTRED_EX + response['stderr'] + Style.RESET_ALL)
        else:
            result[host]['flag'] = False

    threads = []
    for host in cluster_hosts:
        threads.append(threading.Thread(target=copy_package, args=(host,)))
    base.start_threads(threads)
    base.join_threads(threads)

    for host in cluster_hosts:
        if result[host]['flag'] is True:
            logger.info(base.align_end('%s : distribute %s to %s : ' % (host, source, target)) + base.FAILED)
            exit(1)
        else:
            if silence is False:
                logger.info(base.align_end('%s : distribute %s to %s : ' % (host, source, target)) + base.SUCCEEED)
    return result



